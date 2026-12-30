# Last edited: 2026-12-30  (Excel numbers without decimal point / .000 for whole numbers (user); 2026-12-16: submit / cancel refresh the site's Material tab - consumed, wastage, recover per item; 2026-12-15: approval mail attached after Submit approves the reco; 2026-12-11: lines fill on the new form before save; Save -> Submit, then Send to Airtel)
# Copyright (c) 2026, huda and contributors
"""UG Material Reco — Airtel's "Material Reco with Contractor" for one job, made by the system.

2026-11-21: Refresh from System fills it from the stock records of the site (outward challans received,
returns, Cable Laid readings and Site Consumption, damage at the site, wastage norm of each material);
the Excel and PDF come out in Airtel's layout; "Send to Airtel" mails it from the ERP (with the ATC
certificate) as MATERIAL RECO CONFIRMATION REQUESTED; an "Approved" reply on that mail thread marks it
Approved by itself, the mail thread is printed to PDF and the site's Reconciliation becomes Approved —
which the invoice's document pack then picks up.
2026-11-28: receipts / transfers and "Consumption as per Oracle" come from Airtel's material dump for the site's
locator when it is imported (else from our own stock records); the ATC certificate's civil / optical length is a
check line; the sheet has the client's sections B (book value), F / G / H, Old Inv, carry forward and sign-off; and
Airtel's MRS (L-1 & L-2) format can be made as a second Excel."""

import io
import json
import re

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, escape_html, flt, format_date, format_datetime, getdate, now_datetime, today

COLUMNS = ["Normal DUCT", "96 Fiber", "48 Fiber", "24 Fiber", "ADSS 48F", "96FMS", "48FMS", "24FMS", "J/C-96F", "J/C-48F",
           "J/C-24F", "End Plug", "Simple Plug", "Push Fit Coupler"]


def vendor_name():
	"""2026-11-28: our name as Airtel knows the contractor (UG Settings), else the ERPNext company's print name."""
	from underground.parties import company_details
	from underground.utils import get_setting

	return get_setting("airtel_vendor_name") or company_details().print_name


def customer_name(upper=False):
	"""2026-11-28: the customer (Airtel) name from ERPNext (UG Settings → Airtel Customer)."""
	from underground.parties import customer_details

	name = customer_details().name or ""
	return name.upper() if upper else name


class UGMaterialReco(Document):
	def validate(self):
		if self.is_new() and not self.lines:
			self.fill_from_system()
		# 2026-11-21: an approval mail received outside the ERP and attached here approves the reco
		if self.approval_mail and self.status in ("Draft", "Sent to Airtel"):
			self.status = "Approved"
			self.approved_on = self.approved_on or today()
		if self.has_value_changed("status"):
			check_sent_on(self)  # 2026-12-04: only when it turns Approved, old recos are left alone
		# 2026-11-21: totals of each line as in Airtel's sheet
		for row in self.lines:
			meta = frappe.db.get_value("UG Material Item", row.item, ["reco_column", "uom"], as_dict=True) or {}
			row.reco_column = meta.get("reco_column") or row.item
			row.uom = meta.get("uom")
			row.balance = flt(flt(row.received) - flt(row.transferred), 3)
			row.total_consumption = flt(flt(row.consumed_open) + flt(row.consumed_hdd) + flt(row.wastage_norm)
			                            + flt(row.extra_wastage) + flt(row.mapa), 3)
			row.recover = flt(row.balance - row.total_consumption - flt(row.old_inv_qty), 3)  # 2026-11-28: less Old Inv
		self.warn_shortage()

	def before_submit(self):
		# 2026-12-11: user's ask - Save, then Submit (the lines are locked); Send to Airtel after Submit
		if not self.lines:
			frappe.throw(_("No material lines: pick the site and refresh from the system first."))

	def on_submit(self):  # 2026-12-16: the site's Material tab takes this reco's consumed / wastage / recover
		from underground.erp_stock import refresh_site as refresh_material

		refresh_material(self.ug_site)

	def on_cancel(self):  # 2026-12-16: back to the previous reco / the stock figures
		from underground.erp_stock import refresh_site as refresh_material

		refresh_material(self.ug_site)

	def on_update_after_submit(self):
		# 2026-12-15: test run - the approval mail attached after Submit left the reco in Draft; it approves it now
		# (Sent On still needed), as it does before Submit
		if self.approval_mail and self.status in ("Draft", "Sent to Airtel"):
			approve(frappe.get_doc(self.doctype, self.name))
		else:
			self.on_update()  # 2026-12-15: the site follows a change made after Submit too

	def warn_shortage(self):
		"""2026-12-04: test run 3 - a line used more than reached the site (negative "recover") and nothing said so."""
		short = [_("{0}: {1} {2} more used than received").format(row.item, flt(-row.recover, 3), row.uom or "")
		         for row in self.lines if flt(row.recover) < 0]
		if short:
			frappe.msgprint("<br>".join(short) + "<br>" + _("Book the missing receipt / transfer to the site, or check the "
			                                               "consumption, before sending to Airtel."),
			                indicator="orange", title=_("Material Short at Site"))

	def on_update(self):
		# 2026-11-21: the site's Reconciliation follows the reco
		status = {"Sent to Airtel": "Submitted", "Approved": "Approved", "Rejected": "Rework"}.get(self.status)
		if status:
			values = {"reconciliation_status": status}
			# 2026-12-04: and its MRS mail / approval dates (the test run left them blank on the site)
			if self.get("sent_on"):
				values["mrs_mail_sent_date"] = getdate(self.sent_on)
			if self.status == "Approved":
				values["mrs_approval_date"] = getdate(self.approved_on or today())
			frappe.db.set_value("UG Site", self.ug_site, values)

	def fill_from_system(self):
		"""2026-11-21: receipts by source, returns, consumption and wastage from the site's stock records."""
		from underground.inventory import movements

		site = self.ug_site
		items = {r.name: r for r in frappe.get_all("UG Material Item", fields=["name", "uom", "item_group", "reco_column",
		                                                                       "wastage_norm_percent"])}
		default_norm = flt(frappe.db.get_single_value("UG Settings", "wastage_percent"))
		to_m = lambda item, q: q * 1000 if ((items.get(item) or {}).get("uom") or "").lower() in ("km", "kms") else q
		sources = {"receipts": {}, "transfers": {}}
		received, transferred, consumed, damaged = {}, {}, {}, {}
		received_airtel, received_other, transferred_other, returned_airtel, oracle = {}, {}, {}, {}, {}

		# 2026-11-23: receipts and returns read from the movements (the app's own records or ERPNext Stock alike):
		# a dispatch into the site is a receipt from the warehouse it left, a return is a transfer to where it went
		from underground.erp_stock import warehouse_info

		vlcs = {}

		def vlc_of(warehouse):
			if warehouse not in vlcs:
				vlcs[warehouse] = warehouse_info(warehouse)[0]
			return vlcs[warehouse]

		def put(kind, key, item, qty):
			bucket = sources[kind].setdefault(key, {})
			bucket[item] = bucket.get(item, 0) + qty

		for r in movements():
			if r.ug_site != site or r.warehouse:
				continue
			if r.kind in ("Dispatched", "Transfer") and r.qty_in:
				qty = to_m(r.item, r.qty_in)
				received[r.item] = received.get(r.item, 0) + qty
				vlc = vlc_of(r.other_warehouse)
				split = received_other if vlc else received_airtel  # 2026-11-28: by source, for the MRS
				split[r.item] = split.get(r.item, 0) + qty
				put("receipts", f"Material Received from Own Other Links :- {vlc}" if vlc
				    else "Received Directly from Duraline/AIRTEL Stores :-", r.item, qty)
			elif r.kind in ("Returned", "Transfer") and r.qty_out:
				qty = to_m(r.item, r.qty_out)
				transferred[r.item] = transferred.get(r.item, 0) + qty
				vlc = vlc_of(r.other_warehouse)
				split = transferred_other if vlc else returned_airtel  # 2026-11-28
				split[r.item] = split.get(r.item, 0) + qty
				put("transfers", f"Material Transferred to Own Other Links :- {vlc}" if vlc
				    else "Material Transferred to Duraline/AIRTEL Stores :-", r.item, qty)
			elif r.kind == "Consumed":
				consumed[r.item] = consumed.get(r.item, 0) + to_m(r.item, r.qty_out - r.qty_in)
			elif r.kind == "Damaged":
				damaged[r.item] = damaged.get(r.item, 0) + to_m(r.item, r.qty_out)

		# 2026-11-28: Airtel's dump for the site's locator, when imported, is what Airtel booked: receipts and
		# transfers from it, and its CWIP-CL issues as the consumption as per Oracle
		dump = dump_movements(self.locator or frappe.db.get_value("UG Site", site, "vlc_code"))
		self.from_dump = 1 if dump else 0
		if dump:
			sources = {"receipts": {}, "transfers": {}}
			received, transferred = {}, {}
			received_airtel, received_other, transferred_other, returned_airtel = {}, {}, {}, {}
			for d in dump:
				if not d.item:
					continue
				add = lambda bucket, q, d=d: bucket.__setitem__(d.item, bucket.get(d.item, 0) + q)  # noqa: E731
				if d.movement == "Receipt from Airtel":
					add(received, d.qty_in), add(received_airtel, d.qty_in)
					put("receipts", f"Received Directly from Duraline/AIRTEL Stores :- {d.locator}", d.item, d.qty_in)
				elif d.movement == "Transfer In (other locator)":
					add(received, d.qty_in), add(received_other, d.qty_in)
					put("receipts", f"Material Received from Own Other Links :- {d.to_locator or ''}".strip(), d.item, d.qty_in)
				elif d.movement == "Transfer Out (other locator)":
					add(transferred, d.qty_out), add(transferred_other, d.qty_out)
					put("transfers", f"Material Transferred to Own Other Links :- {d.to_locator or ''}".strip(), d.item, d.qty_out)
				elif d.movement == "Return to Airtel Store":
					add(transferred, d.qty_out), add(returned_airtel, d.qty_out)
					put("transfers", "Material Transferred to Duraline/AIRTEL Stores :-", d.item, d.qty_out)
				elif d.movement == "Consumption (CWIP-CL)":
					add(oracle, d.qty_out - d.qty_in)
		self.fill_atc()
		self.consumption_from_atc(items, received, transferred, consumed)

		self.set("lines", [])
		for item in sorted(set(received) | set(consumed) | set(transferred) | set(oracle), key=lambda i: COLUMNS.index(
				(items.get(i) or {}).get("reco_column")) if (items.get(i) or {}).get("reco_column") in COLUMNS else 99):
			used = flt(consumed.get(item), 3)
			norm = flt((items.get(item) or {}).get("wastage_norm_percent")) or (
				default_norm if (items.get(item) or {}).get("item_group") in ("Cable", "Duct") else 0)
			self.append("lines", {
				"item": item, "received": flt(received.get(item), 3), "transferred": flt(transferred.get(item), 3),
				"consumed_open": used if self.execution_method == "Open Trench" else 0,
				"consumed_hdd": used if self.execution_method != "Open Trench" else 0,
				# 2026-11-28: 3 decimals like the client's reco (12.135), was rounded to 12
				"wastage_norm": flt(used * norm / 100, 3), "extra_wastage": flt(damaged.get(item), 3),
				# 2026-11-28: receipts / transfers by source and the dump's consumption
				"received_airtel": flt(received_airtel.get(item), 3), "received_other": flt(received_other.get(item), 3),
				"transferred_other": flt(transferred_other.get(item), 3), "returned_airtel": flt(returned_airtel.get(item), 3),
				"oracle_consumption": flt(oracle.get(item), 3),
			})
		self.sources_json = json.dumps(sources)
		self.validate_lines_only()

	def consumption_from_atc(self, items, received, transferred, consumed):
		"""2026-12-04: test run on live - DPRs showed 880 m laid but the reco said 0 used and the whole stock "to
		recover", because no consumption was booked. When a Duct / Cable item has no consumption booked, the ATC
		length is taken as used: civil length for Duct, optical length for Cable, shared over that group's items in
		order, each up to what is left at the site. Booked consumption always wins."""
		lengths = {"Duct": flt(self.atc_civil_length), "Cable": flt(self.atc_optical_length)}
		for group, length in lengths.items():
			group_items = [i for i in sorted(received) if (items.get(i) or {}).get("item_group") == group]
			if not length or not group_items or any(flt(consumed.get(i)) for i in group_items):
				continue
			for n, item in enumerate(group_items):
				take = min(length, max(0, flt(received.get(item)) - flt(transferred.get(item))))
				# 2026-12-04: test run 3 - ATC said 885 m of cable, only 649 m reached the site: capping at 649 hid the
				# 236 m gap. The last item of the group takes whatever ATC length is left, so the gap shows as a
				# negative "recover" (more used than received) and is warned about on save.
				if n == len(group_items) - 1:
					take = length
				if take <= 0:
					continue
				consumed[item] = flt(take, 3)
				length -= take
				if length <= 0:
					break

	def validate_lines_only(self):
		for row in self.lines:
			row.balance = flt(flt(row.received) - flt(row.transferred), 3)
			row.total_consumption = flt(flt(row.consumed_open) + flt(row.consumed_hdd) + flt(row.wastage_norm)
			                            + flt(row.extra_wastage) + flt(row.mapa), 3)
			row.recover = flt(row.balance - row.total_consumption - flt(row.old_inv_qty), 3)  # 2026-11-28

	def fill_atc(self):
		"""2026-11-28: civil / optical length and AT dates from the site's latest ATC certificate, and the PO no."""
		cert = frappe.db.get_value("UG Billing Certificate", {"ug_site": self.ug_site}, ["civil_length", "optical_length",
		                           "at_clearance_date", "certificate_date"], as_dict=True, order_by="certificate_date desc")
		site = frappe.db.get_value("UG Site", self.ug_site, ["po_number", "atc_date", "final_civil_length",
		                                                    "final_optical_length"], as_dict=True) or {}
		at_date = (cert or {}).get("at_clearance_date") or (cert or {}).get("certificate_date") or site.get("atc_date")
		self.atc_civil_length = flt((cert or {}).get("civil_length")) or flt(site.get("final_civil_length"))
		self.atc_optical_length = flt((cert or {}).get("optical_length")) or flt(site.get("final_optical_length"))
		self.civil_at_date = self.civil_at_date or at_date
		self.optical_at_date = self.optical_at_date or at_date
		self.po_number = self.po_number or site.get("po_number")


def dump_movements(locator):
	"""2026-11-28: Airtel dump rows of one locator: movement, item, qty in / out in our unit, the other locator."""
	from underground.challan import locator_key

	key = locator_key(locator) if locator else None
	if not key or not frappe.db.exists("DocType", "UG Airtel Material Txn"):
		return []
	rows = frappe.get_all("UG Airtel Material Txn", filters={"locator_key": key},
	                      fields=["movement", "item", "locator", "to_locator", "receipt_converted", "issue_converted",
	                              "receipt_qty", "issue_qty"], order_by="txn_date asc")
	for r in rows:
		r.qty_in = flt(r.receipt_converted) or flt(r.receipt_qty)
		r.qty_out = flt(r.issue_converted) or flt(r.issue_qty)
	return rows


# ------------------------------------------------------------ the sheet in Airtel's layout
def matrix(doc):
	"""2026-11-21: (columns, rows) of Airtel's sheet; each row is (no, label, {column: value}, style)."""
	used = [c for c in COLUMNS if any((l.reco_column or "") == c for l in doc.lines)]
	extra = [l.reco_column for l in doc.lines if l.reco_column not in COLUMNS]
	cols = used + [c for c in dict.fromkeys(extra)]
	by_col = lambda field: {l.reco_column: flt(l.get(field)) for l in doc.lines}
	item_col = {l.item: l.reco_column for l in doc.lines}
	src = json.loads(doc.sources_json or "{}")

	def per_source(section):
		return [(label, {item_col.get(i, i): q for i, q in vals.items()}) for label, vals in (src.get(section) or {}).items()]

	rows = [("A.", "Receipt Details as Confirmed by Contractor :", {}, "head")]
	receipts = per_source("receipts") or [("Received Directly from Duraline/AIRTEL Stores :-", by_col("received"))]
	for n, (label, vals) in enumerate(receipts, 1):
		rows.append((str(n), label, vals, ""))
	rows.append(("", "Total Receipt :", by_col("received"), "total"))
	# 2026-11-28: B. book value (as recorded in Airtel's books; typed on the lines)
	rows.append(("B.", "Record as per Book Value :", {}, "head"))
	rows.append(("1", "Received Directly from Duraline/AIRTEL Stores :-", by_col("book_value"), ""))
	rows.append(("", "Total  :", by_col("book_value"), "total"))
	rows.append(("C.", "Material Transferred Receipt Details :", {}, "head"))
	for n, (label, vals) in enumerate(per_source("transfers") or [("Material Transferred to Duraline/AIRTEL Stores :-", {})], 1):
		rows.append((str(n), label, vals, ""))
	rows.append(("", "Total :", by_col("transferred"), "total"))
	rows.append(("D.", "Balance (A - C)", by_col("balance"), "total"))
	rows.append(("E.", "CONSUMPTION :", {}, "head"))
	rows.append(("1", "Material Consumed at this Link as per Reco (Open Trench {Duct Consumption only})", by_col("consumed_open"), "green"))
	rows.append(("2", "Material Consumed at this Link as per Reco (HDD {Duct Consumption only})", by_col("consumed_hdd"), "green"))
	rows.append(("*", "Wastage as per Norms", by_col("wastage_norm"), ""))
	rows.append(("*", "Indulation/Extra Wastage Qty as per Actual", by_col("extra_wastage"), ""))
	rows.append(("*", "Already Consumed in MAPA", by_col("mapa"), ""))
	rows.append(("E.", "Total - Actual Consumption (1+2)", by_col("total_consumption"), "yellow"))
	# 2026-11-28: F / G / H and Oracle (E - F + G + H), or the dump's CWIP-CL consumption when the dump is in
	rows.append(("F.", "Material Capitliazed at Other Location - Value to be Transferred to this Link :-", by_col("cap_other_location"), ""))
	rows.append(("G.", "Material Capitalized on Provision Basis :", by_col("cap_provision"), ""))
	rows.append(("H.", "Material to be Value Transfer / Decapitalized (Excess Received Back)", by_col("value_transfer"), ""))
	oracle = {l.reco_column: flt(l.oracle_consumption) if doc.get("from_dump") else
	          flt(l.total_consumption) - flt(l.cap_other_location) + flt(l.cap_provision) + flt(l.value_transfer) for l in doc.lines}
	rows.append(("I.", "Consumption on this Link As per Oracle (E-F+G+H)", oracle, ""))
	rows.append(("E.", "Total Quantity Consumed Including Wastage", by_col("total_consumption"), ""))
	rows.append(("", f"Old Inv No. : {doc.get('old_inv_no') or ''}".strip(), by_col("old_inv_qty"), ""))
	atc = atc_check(doc)
	if atc:
		rows.append(("*", "Length as per ATC Certificate (civil on duct, optical on fibre)", atc, ""))
	rows.append(("F.", "Balance (D - E) Material Recover From Contractor Account", by_col("recover"), "red"))
	return cols, rows


def atc_check(doc):
	"""2026-11-28: ATC civil length under the duct columns and optical length under the fibre columns."""
	if not (flt(doc.get("atc_civil_length")) or flt(doc.get("atc_optical_length"))):
		return {}
	groups = dict(frappe.get_all("UG Material Item", filters={"name": ["in", [l.item for l in doc.lines] or [""]]},
	                             fields=["name", "item_group"], as_list=True))
	out = {}
	for l in doc.lines:
		g = groups.get(l.item)
		if g == "Duct" and flt(doc.atc_civil_length):
			out[l.reco_column] = flt(doc.atc_civil_length)
		elif g == "Cable" and flt(doc.atc_optical_length):
			out[l.reco_column] = flt(doc.atc_optical_length)
	return out


def signatories():
	"""2026-11-28: the two sign-off names / titles at the foot of the reco (UG Settings)."""
	get = lambda f: frappe.db.get_single_value("UG Settings", f) if frappe.get_meta("UG Settings").has_field(f) else None  # noqa: E731
	return [(get("ug_reco_signatory_1") or "", get("ug_reco_signatory_1_title") or ""),
	        (get("ug_reco_signatory_2") or "", get("ug_reco_signatory_2_title") or "")]


def header_cells(doc):
	return [
		("Name Of The Contractor :-", vendor_name()), ("Reconciliation Submission Date :-", format_date(doc.reco_date, "dd-MMM-yy")),
		("Type of OSP Locator Code :-", doc.osp_type or ""), ("CN & Job ID :-", doc.job_id or ""),
		("Part Reco :-", "Yes" if doc.part_reco else ""), ("Route :-", doc.route or ""), ("Node ID :-", doc.node_id or ""),
		("Node Name / Link :-", doc.node_name or ""), ("Locator :-", doc.locator or ""), ("State :-", doc.state or ""),
		("Bill No. :-", doc.bill_no or "Yet to Raise Bill"), ("Bill Date :-", format_date(doc.bill_date) if doc.bill_date else ""),
	]


def xl_format(v):
	"""2026-12-30: user - "remove the decimal points with numbers, 000 comes": a whole number shows as 918 (not 918. or
	918.000); a fraction keeps up to 3 places; a formula cell shows as Excel works it out."""
	if isinstance(v, str):
		return "General"  # 2026-12-30: formula - General shows 918 / 918.5, never a trailing point
	return "#,##0" if flt(v) == int(flt(v)) else "#,##0.###"


def fmt(v):
	return "-" if not flt(v) else f"{flt(v):,.3f}".rstrip("0").rstrip(".")


def reco_html(doc):
	cols, rows = matrix(doc)
	colour = {"head": "", "total": "font-weight:bold;color:#c00000", "green": "background:#d9ead3", "yellow": "background:#ffff00;font-weight:bold",
	          "red": "font-weight:bold;color:#c00000"}
	head = "".join(f"<td><b>{escape_html(a)}</b> {escape_html(b)}</td>" for a, b in header_cells(doc))
	body = "".join(
		f"<tr style='{colour.get(style, '')}'><td>{escape_html(no)}</td><td>{escape_html(label)}</td>"
		+ "".join(f"<td style='text-align:right'>{'' if style == 'head' else fmt(vals.get(c))}</td>" for c in cols) + "</tr>"
		for no, label, vals, style in rows)
	return (
		"<table style='border-collapse:collapse;width:100%;font-family:Calibri,Arial;font-size:9pt' border='1' cellpadding='3'>"
		f"<tr><td colspan='{len(cols) + 2}' style='text-align:center;background:#d9d9d9'><b>{escape_html(customer_name())}</b><br>"
		"<b>Material Reco.with Contractor</b></td></tr>"
		f"<tr><td colspan='{len(cols) + 2}'><table style='width:100%;font-size:8.5pt'><tr>{head}</tr></table></td></tr>"
		"<tr style='background:#d9d9d9'><th>Sr. No.</th><th>Description</th>"
		+ "".join(f"<th>{escape_html(c)}</th>" for c in cols) + f"</tr>{body}{foot_html(doc, cols)}</table>"
	)


def foot_html(doc, cols):
	"""2026-11-28: sign-off names and the carry-forward line (locator with the balance to recover)."""
	(n1, t1), (n2, t2) = signatories()
	span = len(cols) + 2
	recover = {l.reco_column: flt(l.recover) for l in doc.lines}
	return (
		f"<tr><td colspan='{span}' style='padding-top:28px'><table style='width:100%;font-size:9pt'><tr>"
		f"<td><b>{escape_html(n1)}</b><br>{escape_html(t1)}</td><td style='text-align:right'><b>{escape_html(n2)}</b><br>{escape_html(t2)}</td>"
		"</tr></table></td></tr>"
		f"<tr><td></td><td>carry forward fm: &gt;&gt;&gt; {escape_html(doc.get('carry_forward_from') or 'NIL - mtl recd for this site itself')}</td>"
		+ "".join("<td></td>" for c in cols) + "</tr>"
		f"<tr><td>{escape_html(doc.node_id or '')}</td><td>{escape_html(doc.locator or '')}</td>"
		+ "".join(f"<td style='text-align:right'>{fmt(recover.get(c))}</td>" for c in cols) + "</tr>"
	)


def reco_xlsx(doc):
	"""2026-11-21: the reco sheet as Excel, laid out like Airtel's."""
	from openpyxl import Workbook
	from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

	cols, rows = matrix(doc)
	wb = Workbook()
	ws = wb.active
	ws.title = "Material Reco"
	thin = Side(style="thin", color="000000")
	box = Border(left=thin, right=thin, top=thin, bottom=thin)
	last = len(cols) + 2
	ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=last)
	ws.cell(1, 1, customer_name()).font = Font(bold=True, size=12)  # 2026-11-28: from ERPNext
	ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=last)
	ws.cell(2, 1, "Material Reco.with Contractor").font = Font(bold=True)
	for r in (1, 2):
		ws.cell(r, 1).alignment = Alignment(horizontal="center")
		ws.cell(r, 1).fill = PatternFill("solid", fgColor="D9D9D9")
	# 2026-11-21: header block, three "label value" cells a row, each over a third of the sheet
	cells = header_cells(doc)
	spans = [(1, 2), (3, max(3, last // 2)), (max(3, last // 2) + 1, last)]
	for i, (label, value) in enumerate(cells):
		row = 3 + i // 3
		start, end = spans[i % 3]
		if end > start:
			ws.merge_cells(start_row=row, start_column=start, end_row=row, end_column=end)
		cell = ws.cell(row, start, f"{label} {value}")
		cell.font = Font(bold=True, size=9)
		cell.alignment = Alignment(wrap_text=True, vertical="center")
		ws.row_dimensions[row].height = 24
	r = 8
	for c, text in enumerate(["Sr. No.", "Description"] + cols, 1):
		cell = ws.cell(r, c, text)
		cell.font = Font(bold=True)
		cell.fill = PatternFill("solid", fgColor="D9D9D9")
		cell.alignment = Alignment(horizontal="center", wrap_text=True)
		cell.border = box
	fills = {"green": "D9EAD3", "yellow": "FFFF00"}
	for no, label, vals, style in rows:
		r += 1
		ws.cell(r, 1, no)
		ws.cell(r, 2, label).alignment = Alignment(wrap_text=True)
		for c, col in enumerate(cols, 3):
			if style != "head":
				ws.cell(r, c, flt(vals.get(col)) or None).number_format = xl_format(flt(vals.get(col)))  # 2026-12-30
		for c in range(1, last + 1):
			cell = ws.cell(r, c)
			cell.border = box
			if style in fills:
				cell.fill = PatternFill("solid", fgColor=fills[style])
			if style in ("total", "red", "yellow", "head"):
				cell.font = Font(bold=True, color="C00000" if style in ("total", "red") else "000000")
	# 2026-11-28: sign-off names, then the carry-forward line with the locator's balance
	(n1, t1), (n2, t2) = signatories()
	r += 2
	ws.cell(r, 1, n1).font = Font(bold=True)
	ws.cell(r + 1, 1, t1)
	ws.cell(r, max(3, last - 3), n2).font = Font(bold=True)
	ws.cell(r + 1, max(3, last - 3), t2)
	r += 3
	ws.cell(r, 2, "carry forward fm: >>>")
	ws.cell(r, 3, doc.get("carry_forward_from") or "NIL - mtl recd for this site itself")
	r += 1
	ws.cell(r, 1, doc.node_id or "")
	ws.cell(r, 2, doc.locator or "")
	for c, col in enumerate(cols, 3):
		value = flt({l.reco_column: l.recover for l in doc.lines}.get(col))  # 2026-12-30: carry-forward balance
		ws.cell(r, c, value or None).number_format = xl_format(value)  # 2026-12-30: no .000 / trailing point
	ws.column_dimensions["A"].width = 7
	ws.column_dimensions["B"].width = 48
	for c in range(3, last + 1):
		ws.column_dimensions[ws.cell(8, c).column_letter].width = 11
	ws.page_setup.orientation = "landscape"
	from openpyxl.worksheet.properties import PageSetupProperties

	ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
	ws.page_setup.fitToWidth = 1
	ws.page_setup.fitToHeight = 0
	out = io.BytesIO()
	wb.save(out)
	return out.getvalue()


def html_pdf(html, landscape=True):
	"""2026-11-21: HTML to PDF with WeasyPrint (on the server), else Frappe's PDF."""
	page = "A4 landscape" if landscape else "A4"
	doc = f"<html><head><meta charset='utf-8'><style>@page {{ size: {page}; margin: 10mm; }} body {{ font-family: Calibri, Arial; font-size: 9.5pt; }}</style></head><body>{html}</body></html>"
	try:
		from weasyprint import HTML

		return HTML(string=doc).write_pdf()
	except Exception:
		from frappe.utils.pdf import get_pdf

		return get_pdf(doc, {"orientation": "Landscape" if landscape else "Portrait"})


def save_attachment(doc, field, filename, content):
	from frappe.utils.file_manager import save_file

	old = doc.get(field)
	if old:
		for name in frappe.get_all("File", filters={"file_url": old, "attached_to_name": doc.name}, pluck="name"):
			frappe.delete_doc("File", name, ignore_permissions=True)
	f = save_file(filename, content, doc.doctype, doc.name, is_private=1)
	doc.db_set(field, f.file_url)
	return f


@frappe.whitelist()
def preview_from_system(ug_site, execution_method=None):
	"""2026-12-11: user's ask - the material lines are filled on the new form as soon as the site is picked (before
	Save), from the same stock records as on save."""
	frappe.has_permission("UG Material Reco", "create", throw=True)
	frappe.has_permission("UG Site", "read", ug_site, throw=True)
	doc = frappe.new_doc("UG Material Reco")
	doc.ug_site = ug_site
	doc.execution_method = execution_method or doc.execution_method
	doc.fill_from_system()
	keep = ("item", "received", "transferred", "consumed_open", "consumed_hdd", "wastage_norm", "extra_wastage",
	        "received_airtel", "received_other", "transferred_other", "returned_airtel", "oracle_consumption",
	        "balance", "total_consumption", "recover")
	return {
		"lines": [{f: row.get(f) for f in keep} for row in doc.lines],
		**{f: doc.get(f) for f in ("sources_json", "from_dump", "atc_civil_length", "atc_optical_length", "civil_at_date",
		                           "optical_at_date", "po_number")},
	}


@frappe.whitelist()
def refresh_from_system(name):
	doc = frappe.get_doc("UG Material Reco", name)
	doc.check_permission("write")
	if doc.status == "Approved":
		frappe.throw(_("An approved reco is not refreshed."))
	if doc.docstatus != 0:  # 2026-12-11: submitted lines are locked (Cancel and Amend to change them)
		frappe.throw(_("A submitted reco is not refreshed: Cancel and Amend it first."))
	doc.fill_from_system()
	doc.save()
	return make_files(name)


# ------------------------------------------------------------ Airtel MRS (L-1 & L-2) format
def mrs_xlsx(doc):
	"""2026-11-28: Airtel's "MATERIAL RECONCILATION FORMAT (L-1 & L-2)" for the job, from the reco lines."""
	from openpyxl import Workbook
	from openpyxl.styles import Alignment, Border, Font, Side

	get = lambda f: frappe.db.get_single_value("UG Settings", f) if frappe.get_meta("UG Settings").has_field(f) else None  # noqa: E731
	wb = Workbook()
	ws = wb.active
	ws.title = "MRS"
	thin = Side(style="thin", color="000000")
	box = Border(left=thin, right=thin, top=thin, bottom=thin)
	bold = Font(bold=True)
	# 2026-11-28: customer name from ERPNext, its division from UG Settings
	from underground.utils import get_setting

	for r, text in ((2, customer_name(upper=True)), (3, get_setting("reco_customer_division") or ""), (4, "MATERIAL RECONCILATION FORMAT (L-1 & L- 2 WEF 20.05.2012)")):
		ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=17)
		ws.cell(r, 2, text).font = bold
		ws.cell(r, 2).alignment = Alignment(horizontal="center")
	ws.cell(5, 2, "RECONCILATION (PART)" if doc.part_reco else "RECONCILATION (FINAL)").font = bold
	ws.cell(6, 11, "BILL DETAILS : (PART STRETCH BILL / FINAL ROUTE BILL), (/) WHICH EVER IS APPLICABLE")
	date = lambda d: format_date(d, "dd-MM-yyyy") if d else ""  # noqa: E731
	left = [(7, f"Name of Contractor : {vendor_name()}"), (8, f"Name of Contact Person : {get('ug_reco_contact_person') or ''}"),
	        (9, f"Contact Phone : {get('ug_reco_contact_phone') or ''}"), (12, "Oracle Locator Name : "), (13, "PO NO : ")]
	for r, text in left:
		ws.cell(r, 2, text)
	ws.cell(12, 4, doc.locator or "")
	ws.cell(13, 3, doc.get("po_number") or "")
	right = [(8, "BILL NO & DATE :", " ".join(filter(None, [doc.bill_no, date(doc.bill_date)]))), (9, "ROUTE :", doc.route or ""),
	         (10, "LINK : ", doc.node_id or ""), (11, "CIVIL AT DATE :", date(doc.get("civil_at_date"))),
	         (12, "ROUTE IN KMS AS PER MB : ", f"{flt(doc.get('atc_civil_length')):g} MTRS" if flt(doc.get("atc_civil_length")) else ""),
	         (13, "* OPTICAL AT DATE : ", date(doc.get("optical_at_date"))),
	         (14, "* OPTICAL LENGTH : ", f"{flt(doc.get('atc_optical_length')):g} MTRS" if flt(doc.get("atc_optical_length")) else "")]
	for r, label, value in right:
		ws.cell(r, 11, label)
		ws.cell(r, 12, value)
	ws.merge_cells("E16:G16")
	ws.merge_cells("H16:J16")
	ws.cell(16, 5, "MATERIAL RECEIVED").font = bold
	ws.cell(16, 8, "MATERIAL TRASNFER").font = bold
	head = ["SR.NO", "ITEM DESCRIPTION", "UOM", "Received (Warehouse / Supplier) QTY", "Received (From Other Contractors) QTY",
	        "Total Receipt (A+B)", "Transfer to Other Contractor QTY", f"Return Back to {customer_name()} QTY",
	        "Total Returned Transferred (D+E)", "Total Consumed QTY as per MB / OTDR", "Extra Wastage QTY as per Actual",
	        "Wastage QTY as per Norms", "Savings if Any (Norms - Actual)", "Final Wastage Allowed", "Balance Stock QTY (C-F-G-K)",
	        "Remarks"]
	for c, text in enumerate(head, 2):
		cell = ws.cell(17, c, text)
		cell.font = bold
		cell.alignment = Alignment(wrap_text=True, horizontal="center", vertical="center")
		cell.border = box
	for c, text in enumerate("ABCDEFGHIJKLM", 5):
		ws.cell(18, c, text).alignment = Alignment(horizontal="center")
		ws.cell(18, c).border = box
	ws.row_dimensions[17].height = 58
	names = dict(frappe.get_all("UG Material Item", filters={"name": ["in", [l.item for l in doc.lines] or [""]]},
	                            fields=["name", "item_name"], as_list=True))
	r = 18
	for n, l in enumerate(doc.lines, 1):
		r += 1
		used = flt(l.consumed_open) + flt(l.consumed_hdd) + flt(l.mapa)
		norm, actual = flt(l.wastage_norm), flt(l.extra_wastage)
		allowed = min(actual, norm) if actual else norm
		values = [n, names.get(l.item) or l.item, (l.uom or "").upper(), flt(l.received_airtel) or (flt(l.received) - flt(l.received_other)),
		          flt(l.received_other), f"=E{r}+F{r}", flt(l.transferred_other), flt(l.returned_airtel), f"=H{r}+I{r}",
		          flt(used, 3), actual, norm, flt(norm - allowed, 3), flt(allowed, 3), f"=G{r}-J{r}-K{r}-O{r}", ""]
		for c, v in enumerate(values, 2):
			cell = ws.cell(r, c, v if v != 0 else None)
			cell.border = box
			if c >= 5:
				cell.number_format = xl_format(v)  # 2026-12-30: no .000 / trailing point
	r += 2
	notes = ["Note :", "", "1) Please attach Signed Copy of OTDR reading Comprising Optical Length",
	         "2) Invoice wise detail of material received & transferred to be attached."]
	for text in notes:
		ws.cell(r, 2, text)
		r += 1
	r += 1
	for c, label in ((2, "Prepared By : "), (8, "Recommended By : "), (14, "Approved By : ")):
		ws.cell(r, c, label).font = bold
		ws.cell(r + 1, c, "Name : ")
		ws.cell(r + 2, c, "Signature : ")
	ws.cell(r + 3, 2, "(Contractor Authorised Signatory)")
	ws.cell(r + 5, 8, "(SITE ENGINEER)")
	ws.cell(r + 5, 14, "(REGIONAL PROJECT HEAD)")
	ws.cell(r + 6, 2, "Stamp")
	for col, width in {"B": 7, "C": 26, "D": 7}.items():
		ws.column_dimensions[col].width = width
	for c in range(5, 18):
		ws.column_dimensions[ws.cell(17, c).column_letter].width = 13
	ws.page_setup.orientation = "landscape"
	out = io.BytesIO()
	wb.save(out)
	return out.getvalue()


@frappe.whitelist()
def make_mrs(name):
	"""2026-11-28: Airtel MRS (L-1 & L-2) Excel of the reco, attached to it."""
	doc = frappe.get_doc("UG Material Reco", name)
	doc.check_permission("read")
	f = save_attachment(doc, "mrs_excel", f"MRS L1-L2 - Job {doc.job_id or doc.ug_site}.xlsx", mrs_xlsx(doc))
	return f.file_url


@frappe.whitelist()
def make_files(name):
	"""2026-11-21: Excel and PDF of the reco sheet, attached to it."""
	doc = frappe.get_doc("UG Material Reco", name)
	doc.check_permission("read")
	base = f"Material Reco - Job {doc.job_id or doc.ug_site}"
	xl = save_attachment(doc, "reco_excel", f"{base}.xlsx", reco_xlsx(doc))
	pdf = save_attachment(doc, "reco_pdf", f"{base}.pdf", html_pdf(reco_html(doc)))
	return {"excel": xl.file_url, "pdf": pdf.file_url}


def mail_subject(doc):
	return f"MATERIAL RECO CONFIRMATION REQUESTED - Job ID : {doc.job_id or doc.ug_site}; Route : {doc.route or doc.node_name or ''} Route - {format_date(doc.reco_date, 'ddMMMyy')}"


def mail_body(doc):
	return (
		"<p>Dear Ma'am / Sir,</p>"
		f"<p>Please find Reco for {escape_html(doc.route or doc.node_name or '')} Route ( <b>Job ID {escape_html(doc.job_id or '')}</b> ) - along with ATC Certificate</p>"
		"<table border='1' cellpadding='4' style='border-collapse:collapse;font-size:10pt'><tr style='background:#bfbfbf'>"
		"<th>Vendor Name</th><th>Locator</th><th>JOB ID</th></tr>"
		f"<tr><td>{escape_html(vendor_name())}</td><td>{escape_html(doc.locator or '')}</td><td>{escape_html(doc.job_id or '')}</td></tr></table>"
		"<p>Request you to please make necessary entries in your database and approve the quantity for consumption booking</p>"
		+ reco_html(doc) + f"<p>Warm Regards -<br><b>For {escape_html(vendor_name())}</b><br>{escape_html(frappe.utils.get_fullname())}</p>"
	)


@frappe.whitelist()
def mail_defaults(name):
	doc = frappe.get_doc("UG Material Reco", name)
	site = frappe.db.get_value("UG Site", doc.ug_site, ["airtel_spoc", "pm_user"], as_dict=True) or {}
	to = frappe.db.get_value("Airtel SPOC", site.get("airtel_spoc"), "email") if site.get("airtel_spoc") else ""
	cc = [frappe.db.get_value("User", u, "email") for u in [site.get("pm_user"), frappe.session.user] if u]
	return {"to": to or "", "cc": ", ".join(filter(None, dict.fromkeys(cc))), "subject": mail_subject(doc)}


@frappe.whitelist()
def send_to_airtel(name, to, cc=None):
	"""2026-11-21: the reco mailed from the ERP, with the sheet and the ATC certificate; replies come back on this thread."""
	from frappe.core.doctype.communication.email import make

	doc = frappe.get_doc("UG Material Reco", name)
	doc.check_permission("write")
	if doc.docstatus != 1:  # 2026-12-11: Save -> Submit -> Send to Airtel
		frappe.throw(_("Submit the reco before sending it to Airtel."))
	if not doc.reco_excel:
		make_files(name)
		doc.reload()
	attachments = [frappe.db.get_value("File", {"file_url": doc.reco_excel, "attached_to_name": doc.name}, "name")]
	cert = frappe.db.get_value("UG Billing Certificate", {"ug_site": doc.ug_site, "certificate_type": "ATC"}, "attachment",
	                           order_by="certificate_date desc")
	if cert:
		attachments.append(frappe.db.get_value("File", {"file_url": cert}, "name"))
	make(doctype=doc.doctype, name=doc.name, subject=mail_subject(doc), content=mail_body(doc), recipients=to, cc=cc,
	     send_email=True, attachments=[a for a in attachments if a])
	doc.db_set({"status": "Sent to Airtel", "sent_to": ", ".join(filter(None, [to, cc])), "sent_on": now_datetime()})
	doc.on_update()
	return "Sent to Airtel"


@frappe.whitelist()
def mark_approved(name, approved_by=None, approved_on=None):
	doc = frappe.get_doc("UG Material Reco", name)
	doc.check_permission("write")
	approve(doc, approved_by, approved_on)
	return doc.status


def check_sent_on(doc, approving=False):
	"""2026-12-04: test run 3 - a reco mailed outside the ERP was approved and the site's MRS mail date stayed blank.
	Approving needs the Sent On date (filled by itself when it is sent from here).
	2026-12-04 (test run 4): Mark Approved checks before the status changes, so it passes approving=True."""
	if (approving or doc.status == "Approved") and not doc.sent_on:
		frappe.throw(_("Enter Sent On (the date the reco was mailed to Airtel) before approving."))


def approve(doc, approved_by=None, approved_on=None):
	check_sent_on(doc, approving=True)  # 2026-12-04
	doc.db_set({"status": "Approved", "approved_by_airtel": approved_by or doc.approved_by_airtel,
	            "approved_on": approved_on or doc.approved_on or today()})
	doc.reload()
	doc.on_update()
	save_attachment(doc, "approval_pdf", f"Material Reco Approval - Job {doc.job_id or doc.ug_site}.pdf",
	                html_pdf(thread_html(doc)))


def thread_html(doc):
	"""2026-11-21: the approval mail thread (latest first, as Outlook prints it) with the reco sheet."""
	mails = frappe.get_all("Communication", filters={"reference_doctype": doc.doctype, "reference_name": doc.name,
	                                                  "communication_type": "Communication"},
	                       fields=["sender", "recipients", "cc", "subject", "content", "communication_date", "sent_or_received"],
	                       order_by="communication_date desc")
	parts = []
	if not any(m.sent_or_received == "Received" for m in mails):
		parts.append(f"<p><b>Approved.</b> ({escape_html(doc.approved_by_airtel or 'Airtel')}, {format_date(doc.approved_on)})</p><hr>")
	for m in mails:
		parts.append(
			"<table style='font-size:9.5pt'>"
			f"<tr><td><b>From:</b></td><td>{escape_html(m.sender or '')}</td></tr>"
			f"<tr><td><b>Sent:</b></td><td>{format_datetime(m.communication_date)}</td></tr>"
			f"<tr><td><b>To:</b></td><td>{escape_html(m.recipients or '')}</td></tr>"
			+ (f"<tr><td><b>Cc:</b></td><td>{escape_html(m.cc)}</td></tr>" if m.cc else "")
			+ f"<tr><td><b>Subject:</b></td><td>{escape_html(m.subject or '')}</td></tr></table>"
			f"<div style='margin:8px 0 14px'>{m.content or ''}</div><hr>")
	if not mails:
		parts.append(reco_html(doc))
	return "".join(parts)


def on_communication(comm, method=None):
	"""2026-11-21: Airtel's reply on the reco thread: "Approved" marks the reco approved by itself."""
	if comm.reference_doctype != "UG Material Reco" or comm.sent_or_received != "Received":
		return
	text = re.sub(r"<[^>]+>", " ", comm.content or "")
	first = text.strip().split("From:")[0]
	if re.search(r"\bapproved\b", first, re.I) and not re.search(r"\bnot\s+approved\b", first, re.I):
		doc = frappe.get_doc("UG Material Reco", comm.reference_name)
		if doc.status != "Approved":
			sender = (comm.sender_full_name or comm.sender or "").strip()
			approve(doc, sender, getdate(comm.communication_date or today()))
