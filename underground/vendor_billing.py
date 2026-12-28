# Last edited: 2026-12-28  (check_request whitelisted - the Vendor Payment form calls it ("not whitelisted" error); 2026-12-26: slab colours from UG Settings; 2026-12-24: vendor rate length = PO length, the Length Extension (LA) PO length when there is one - not the survey length; 2026-12-19: slab_to_request_first - slabs requested in order, Mobilisation first, none skipped; approve_rate: not by the one who sent the rate; main_po_line read straight from the table - not masked for vendors; 2026-12-12: ROW cost from the ROW rate only - ROW Application removed)
# Copyright (c) 2026, huda and contributors
"""Vendor billing (2026-11-25): the vendor cost of a site (Vendor Rate x Total Length) is paid in slabs,
each a percent of the whole cost (percents in UG Settings):

    Mobilisation 20%  |  Execution 55% = T&D + Chamber 80% + Cable Blowing 10% + OTDR & Termination 10%
    Route Offer (FF1) 15%  |  ATC (MRS) + vendor material reco 10%

The PM keeps one UG Vendor Commercial per site and raises UG Vendor Payment requests against it.
2026-11-25: the Site Commercial is made by itself (Draft) once the site has its execution vendor; the PM
decides the vendor rate and sends it to Finance; once Finance approves, that rate is locked and used for
every slab. Payment requests have no approval: the system stops a request that is more than the slab
allows today (slab not reached yet, or already taken)."""

import frappe
from frappe import _
from frappe.utils import flt

from underground.utils import can, check_not_own_entry  # 2026-12-19: + approval safety

# 2026-11-25: (slab, UG Settings field, default percent). Execution sub-slabs are a percent of Execution.
TOP = [("Mobilisation", "vb_mobilisation", 20), ("Execution", "vb_execution", 55),
       ("Route Offer (FF1)", "vb_route_offer", 15), ("ATC (MRS)", "vb_atc", 10)]
EXECUTION = [("T&D + Chamber", "vb_td", 80), ("Cable Blowing", "vb_blowing", 10), ("OTDR & Termination", "vb_otdr", 10)]
SLABS = ["Mobilisation", "T&D + Chamber", "Cable Blowing", "OTDR & Termination", "Route Offer (FF1)", "ATC (MRS)"]
# 2026-12-26: user - each payment part in its own colour (the Execution parts share one): the UG Settings colour field
SLAB_COLOUR_FIELDS = {"Mobilisation": "slab_colour_mobilisation", "Execution": "final_amount_colour",
                      "Route Offer (FF1)": "slab_colour_route_offer", "ATC (MRS)": "slab_colour_atc"}


def slab_colours():
	"""2026-12-26: {slab: colour} for every slab row - an Execution part takes the Execution colour."""
	from underground.utils import get_setting

	top = {name: get_setting(field) for name, field in SLAB_COLOUR_FIELDS.items()}
	return {**{name: top.get(name) for name, field, default in TOP if name != "Execution"},
	        **{name: top.get("Execution") for name, field, default in EXECUTION}}


def stored(field):
	"""2026-11-25: the raw UG Settings value, None when never saved."""
	row = frappe.db.sql("select value from `tabSingles` where doctype='UG Settings' and field=%s", field)
	return row[0][0] if row else None


def setting(field, default):
	"""2026-11-25: a percent from UG Settings; the default until a value is stored there."""
	value = stored(field)
	return default if value in (None, "") else flt(value)


def setup_defaults():
	"""2026-11-25 (after_migrate): store the default slab percents once, so UG Settings shows them."""
	for _name, field, default in TOP + EXECUTION:
		if stored(field) in (None, ""):
			frappe.db.set_single_value("UG Settings", field, default)


def slab_percents():
	"""2026-11-25: {slab: percent of the whole vendor cost}, e.g. T&D + Chamber = 55% x 80% = 44%."""
	top = {name: setting(field, default) for name, field, default in TOP}
	out = {"Mobilisation": top["Mobilisation"]}
	for name, field, default in EXECUTION:
		out[name] = top["Execution"] * setting(field, default) / 100
	out["Route Offer (FF1)"] = top["Route Offer (FF1)"]
	out["ATC (MRS)"] = top["ATC (MRS)"]
	return out


def done_ratio(done_km, scope_km):
	if scope_km <= 0:
		return 0
	return max(0, min(flt(done_km) / scope_km, 1))


def eligibility(site, slab, amount, total_length, vendor):
	"""2026-11-25: (amount the vendor can get today for this slab, why). T&D and Cable Blowing open in step
	with the progress (Daily Progress); the rest open fully once their stage is reached."""
	scope_km = flt(site.get("td_scope_km")) or flt(total_length) / 1000
	# 2026-12-04: test run 2 - the work ended at 880 m against a PO scope of 900 m, so T&D / Blowing stayed at 98%
	# for good. Once the final civil length is entered, that is the scope.
	if flt(site.get("final_civil_length")):
		scope_km = flt(site.get("final_civil_length")) / 1000
	if slab == "Mobilisation":
		return (amount, "Open") if vendor else (0, "Vendor not set")
	if slab == "T&D + Chamber":
		r = done_ratio(site.get("td_cumulative_km"), scope_km)
		return amount * r, f"T&D done {flt(site.get('td_cumulative_km'), 3)} of {flt(scope_km, 3)} km ({r * 100:.0f}%)"
	if slab == "Cable Blowing":
		r = done_ratio(site.get("cable_blowing_cumulative_km"), scope_km)
		return amount * r, f"Blowing done {flt(site.get('cable_blowing_cumulative_km'), 3)} of {flt(scope_km, 3)} km ({r * 100:.0f}%)"
	if slab == "OTDR & Termination":
		ok = site.get("otdr_status") in ("Test Done", "Passed")
		return (amount, "OTDR " + site.get("otdr_status")) if ok else (0, "OTDR not done yet")
	if slab == "Route Offer (FF1)":
		ok = site.get("ff1_submission_status") in ("Submitted", "Accepted") or site.get("route_offered_date")
		return (amount, "FF1 / Route offered") if ok else (0, "FF1 not submitted yet")
	if slab == "ATC (MRS)":
		missing = []
		if site.get("atc_status") != "Approved":
			missing.append("ATC not approved")
		if site.get("reconciliation_status") != "Approved":
			missing.append("Material reco not approved")
		return (0, ", ".join(missing)) if missing else (amount, "ATC + Material reco done")
	return 0, ""


SITE_FIELDS = ["name", "job_id", "node_name", "work_type", "zone", "district", "project_manager", "pm_user",
               "execution_vendor", "po_number", "po_amount", "survey_length", "recommended_length",
               "po_civil_length", "le_length_m",  # 2026-12-24: the vendor rate's length (PO / LA PO)
               "td_scope_km", "td_cumulative_km",
               "cable_blowing_cumulative_km", "otdr_status", "ff1_submission_status", "route_offered_date",
               "atc_status", "reconciliation_status", "final_civil_length"]


def site_data(site):
	return frappe.db.get_value("UG Site", site, SITE_FIELDS, as_dict=True) or frappe._dict()


def main_po_line(site):
	"""2026-11-25: the biggest live PO line of the site, for PO Unit / Qty / Rate."""
	# 2026-12-19: straight from the table - get_all masks PO rate / amount for a vendor (UG Site money masking), and a
	# payment request raised by the vendor would then store a PO rate of 0 on the Site Commercial
	line = frappe.qb.DocType("UG PO Line")
	rows = (frappe.qb.from_(line).select(line.uom, line.qty, line.rate, line.amount)
	        .where((line.parent == site) & (line.parenttype == "UG Site") & (line.superseded == 0))
	        .orderby(line.amount, order=frappe.qb.desc).limit(1).run(as_dict=True))
	return rows[0] if rows else frappe._dict()


def requested(commercial, exclude=None):
	"""2026-11-25: {slab: {requested, paid}} from submitted payment requests."""
	filters = {"commercial": commercial, "docstatus": 1}
	if exclude:
		filters["name"] = ["!=", exclude]
	out = {}
	for r in frappe.get_all("UG Vendor Payment", filters=filters, fields=["slab", "amount", "payment_status"]):
		d = out.setdefault(r.slab, {"requested": 0, "paid": 0})
		d["requested"] += flt(r.amount)
		if r.payment_status == "Paid":
			d["paid"] += flt(r.amount)
	return out


def po_length(site):
	"""2026-12-24: the length the vendor is paid on - the LA PO length when one is attached, else the PO civil length."""
	return flt(site.get("le_length_m")) or flt(site.get("po_civil_length"))


def fill_commercial(doc, exclude_payment=None):
	"""2026-11-25: refresh a UG Vendor Commercial from its site and its payment requests (called on validate)."""
	s = site_data(doc.site)
	for f in ("job_id", "node_name", "work_type", "zone", "district", "project_manager", "pm_user", "po_number"):
		doc.set(f, s.get(f))
	if not doc.vendor:
		doc.vendor = s.execution_vendor
	line = main_po_line(doc.site)
	doc.po_unit, doc.po_qty, doc.po_rate = line.get("uom"), flt(line.get("qty")), flt(line.get("rate"))
	doc.po_amount = flt(s.po_amount)
	# 2026-12-24: user - "use PO length, LA PO length if there": the field survey_length (label PO Length) holds the
	# Length Extension PO length, else the PO civil length; always from the site, so a later LA PO updates it
	doc.survey_length = po_length(s)
	doc.total_length = flt(doc.survey_length) + flt(doc.extn_length)  # 2026-12-24: + any Extn Length typed by hand
	# 2026-11-25: once Finance approves, the approved rate is the rate
	rate = flt(doc.approved_rate) if doc.approval_status == "Approved" else flt(doc.vendor_rate)
	doc.projected_cost = rate * flt(doc.total_length)

	# ROW: rate x length (2026-12-12: the site's ROW cost came from ROW Applications - removed)
	doc.row_cost = flt(doc.row_rate) * flt(doc.total_length)
	doc.row_paid = 0
	doc.row_balance = flt(doc.row_cost) - flt(doc.row_paid)

	percents = slab_percents()
	# 2026-11-28: shown as the rule says it - top slabs as % of the total cost, the Execution parts as % of Execution
	top = {name: setting(field, default) for name, field, default in TOP}
	part = {name: setting(field, default) for name, field, default in EXECUTION}
	execution_amount = flt(doc.projected_cost) * top["Execution"] / 100
	money = lambda v: frappe.format_value(v, {"fieldtype": "Currency", "options": "INR"})
	taken = requested(doc.name, exclude_payment) if not doc.is_new() else {}
	doc.set("slabs", [])
	for slab in SLABS:
		amount = flt(doc.projected_cost) * percents[slab] / 100
		eligible, why = eligibility(s, slab, amount, doc.total_length, doc.vendor)
		t = taken.get(slab, {})
		if slab in part:
			shown, basis = part[slab], _("of Execution {0} ({1}%)").format(money(execution_amount), f"{top['Execution']:g}")
		else:
			shown, basis = top[slab], _("of Total Cost")
		doc.append("slabs", {
			"slab": slab, "percent": shown, "basis": basis, "amount": amount, "eligible": eligible,
			"requested": flt(t.get("requested")), "paid": flt(t.get("paid")),
			"can_request": max(flt(eligible) - flt(t.get("requested")), 0), "condition": why,
		})
	doc.mobilisation_amount = flt(doc.slabs[0].amount)
	doc.payable_after_mobilisation = flt(doc.projected_cost) - doc.mobilisation_amount
	doc.execution_eligible = sum(flt(r.eligible) for r in doc.slabs if r.slab in [e[0] for e in EXECUTION])
	doc.route_offer_eligible = flt(doc.slabs[4].eligible)
	doc.atc_eligible = flt(doc.slabs[5].eligible)
	doc.total_requested = sum(flt(r.requested) for r in doc.slabs)
	doc.total_paid = sum(flt(r.paid) for r in doc.slabs)
	doc.balance_amount = flt(doc.projected_cost) - doc.total_paid
	doc.can_request_now = sum(flt(r.can_request) for r in doc.slabs)

	doc.ff1_status = s.ff1_submission_status
	doc.civil_length = flt(s.final_civil_length)
	doc.billing_amount = flt(s.po_amount)
	doc.pnl = flt(doc.billing_amount) - flt(doc.projected_cost) - flt(doc.row_cost)


def refresh_commercial(name, exclude_payment=None):
	"""2026-11-25: re-save the commercial after a payment request changes."""
	if not name or not frappe.db.exists("UG Vendor Commercial", name):
		return
	doc = frappe.get_doc("UG Vendor Commercial", name)
	doc.flags.exclude_payment = exclude_payment
	doc.flags.ignore_permissions = True
	doc.save()


@frappe.whitelist()
def slab_to_request_first(commercial, slab, exclude=None):
	"""2026-12-19: user - "first the mobilisation payment is requested; we can't jump to other slabs - it is slab wise". The
	earliest slab (SLABS order) before this one that has no submitted request yet, else None. Slabs whose percent is 0 in
	UG Settings are not counted (nothing to request)."""
	if slab not in SLABS:
		return None
	percents = slab_percents()
	taken = requested(commercial, exclude=exclude)  # 2026-12-19: submitted requests of this site's commercial
	for earlier in SLABS[:SLABS.index(slab)]:
		if flt(percents.get(earlier)) and not flt(taken.get(earlier, {}).get("requested")):
			return earlier  # 2026-12-19: this one must be requested first
	return None


@frappe.whitelist()  # 2026-12-28: called by the Vendor Payment form (load_check) - was refused as "not whitelisted"
def check_request(commercial, slab, amount=0, payment=None):
	"""2026-11-25: what a payment request may take today: {amount, eligible, requested, can_request, condition}."""
	doc = frappe.get_doc("UG Vendor Commercial", commercial)
	doc.check_permission("read")
	fill_commercial(doc, exclude_payment=payment)
	row = next((r for r in doc.slabs if r.slab == slab), None)
	if not row:
		return {}
	return {"amount": row.amount, "eligible": row.eligible, "requested": row.requested,
	        "paid": row.paid, "can_request": row.can_request, "condition": row.condition}


# ---------------------------------------------------------------- rate approval by Finance (2026-11-25)

# 2026-11-28: roles from UG Settings -> Who Can Do What (underground.utils.roles_for)
FINANCE_KEY, PM_KEY = "roles_vendor_rate_approve", "roles_vendor_rate_send"


def has_role(roles):
	return frappe.session.user == "Administrator" or bool(roles & set(frappe.get_roles()))


def notify(users, subject, doc):
	"""2026-11-25: bell notification (and email, by the user's notification settings) for each user."""
	for user in {u for u in users if u and u not in ("Administrator", "Guest")}:
		frappe.get_doc({"doctype": "Notification Log", "for_user": user, "type": "Alert",
		                "document_type": doc.doctype, "document_name": doc.name, "subject": subject,
		                "from_user": frappe.session.user}).insert(ignore_permissions=True)


def finance_users():
	from underground.utils import roles_for

	roles = list(roles_for(FINANCE_KEY) - {"System Manager"})
	return frappe.get_all("Has Role", filters={"role": ["in", roles], "parenttype": "User"}, pluck="parent", distinct=True)


def ensure_commercial(doc, method=None):
	"""2026-11-25 (UG Site on_update): the site's details go to its PM as a Draft Site Commercial as soon as
	the site has an execution vendor; the PM only decides the rate."""
	if not doc.get("execution_vendor") or frappe.db.exists("UG Vendor Commercial", {"site": doc.name}):
		return
	c = frappe.get_doc({"doctype": "UG Vendor Commercial", "site": doc.name, "vendor": doc.execution_vendor})
	c.flags.ignore_permissions = True
	c.flags.ignore_mandatory = True
	c.insert()
	notify([doc.get("pm_user")], _("Site {0} ({1}): decide the vendor rate and send it to Finance").format(
		doc.name, doc.get("job_id") or doc.get("node_name") or ""), c)


def set_status(doc, status, **values):
	doc.flags.status_change = True
	doc.flags.ignore_permissions = True
	doc.approval_status = status
	doc.update(values)
	doc.save()


@frappe.whitelist()
def send_for_approval(name):
	doc = frappe.get_doc("UG Vendor Commercial", name)
	if not can(PM_KEY):
		frappe.throw(_("Only the Project Manager sends the rate for approval."), frappe.PermissionError)
	doc.check_permission("write")
	if doc.approval_status not in ("Draft", "Rejected"):
		frappe.throw(_("Already {0}.").format(doc.approval_status))
	if flt(doc.vendor_rate) <= 0 or not doc.vendor:
		frappe.throw(_("Enter the Vendor and the Vendor Rate first."))
	set_status(doc, "Pending Approval", sent_by=frappe.session.user, sent_on=frappe.utils.now_datetime(),
	           approved_by=None, approved_on=None, rejection_reason=None)
	notify(finance_users(), _("Vendor rate {0}/m for {1} ({2}) waits for your approval").format(
		frappe.format_value(doc.vendor_rate, {"fieldtype": "Currency", "options": "INR"}), doc.site, doc.job_id or ""), doc)
	return doc.approval_status


@frappe.whitelist()
def approve_rate(name):
	if not can(FINANCE_KEY):
		frappe.throw(_("Only Finance approves the vendor rate."), frappe.PermissionError)
	doc = frappe.get_doc("UG Vendor Commercial", name)
	if doc.approval_status != "Pending Approval":
		frappe.throw(_("Nothing to approve."))
	check_not_own_entry([doc.sent_by], _("vendor rate"))  # 2026-12-19: the sender does not approve their own rate
	set_status(doc, "Approved", approved_rate=doc.vendor_rate, approved_by=frappe.session.user,
	           approved_on=frappe.utils.now_datetime())
	from underground.approvals import log_decision  # 2026-12-04: Approval Inbox counts / timeline

	log_decision(doc.doctype, doc.name, "Approved", _("Vendor Rate"))
	notify([doc.pm_user, doc.sent_by], _("Vendor rate for {0} approved: payment requests are open").format(doc.site), doc)
	return doc.approval_status


@frappe.whitelist()
def reject_rate(name, reason=None):
	if not can(FINANCE_KEY):
		frappe.throw(_("Only Finance rejects the vendor rate."), frappe.PermissionError)
	if not (reason or "").strip():
		frappe.throw(_("Give the reason for rejecting."))
	doc = frappe.get_doc("UG Vendor Commercial", name)
	if doc.approval_status != "Pending Approval":
		frappe.throw(_("Nothing to reject."))
	set_status(doc, "Rejected", approved_by=frappe.session.user, approved_on=frappe.utils.now_datetime(),
	           rejection_reason=reason)
	from underground.approvals import log_decision  # 2026-12-04: Approval Inbox counts / timeline

	log_decision(doc.doctype, doc.name, "Rejected", _("Vendor Rate"), reason)
	notify([doc.pm_user, doc.sent_by], _("Vendor rate for {0} rejected: {1}").format(doc.site, reason), doc)
	return doc.approval_status


@frappe.whitelist()
def revise_rate(name):
	"""2026-11-25: an approved rate changes only through a new approval (back to Draft)."""
	doc = frappe.get_doc("UG Vendor Commercial", name)
	if not (can(PM_KEY) or can(FINANCE_KEY)):
		frappe.throw(_("Not permitted."), frappe.PermissionError)
	doc.check_permission("write")
	if doc.approval_status != "Approved":
		frappe.throw(_("Only an approved rate can be revised."))
	set_status(doc, "Draft")
	return doc.approval_status


def check_status_change(doc):
	"""2026-11-25 (validate): status only through the buttons; rate fields locked while sent / approved."""
	before = doc.get_doc_before_save()
	if not before or doc.flags.status_change:
		return
	if doc.approval_status != before.approval_status:
		frappe.throw(_("Use the Send for Approval / Approve / Reject buttons."))
	if doc.approval_status in ("Pending Approval", "Approved"):
		for f in ("vendor_rate", "extn_length", "row_rate", "vendor"):  # 2026-12-24: PO length left out - it follows the site's PO / LA PO
			changed = (doc.get(f) or "") != (before.get(f) or "") if f == "vendor" else flt(doc.get(f)) != flt(before.get(f))
			if changed:
				frappe.throw(_("{0} is locked while the rate is {1}. Use Revise Rate.").format(
					doc.meta.get_label(f), doc.approval_status))


# ---------------------------------------------------------------- Cost Projection (report + client Excel)

# 2026-11-25: the client's "templets for cost projection details.xlsx" columns, in the same order.
EXCEL_HEAD = ["Sr. No.", "PO No", "Unit", "Qty ", "Rate", "PO Amount", "Work Type", "Area", "Location", "JOB ID",
              "PO Length", "Extn Length", "Total Length",  # 2026-12-24: was Survey Length - now the PO / LA PO length "Vendor Rate", "Projection for completion", "ROW Rate",
              "ROW Cost", "Paid Amount", "Balance ROW Amount", "Payable Amount From Projection Cost",
              "Mobilisation 20%", " Eligibility 55% Slab (Execution)", " Eligibility 15% Slab (Route Offer)",
              " Eligibility 10% Slab (ATC & MRS)", "Paid Amount", "Balance Amount", "FF1 Capturing Status",
              "Civil Length", "100% Billing Amount", "P&L"]


def projection_rows(filters=None):
	filters = frappe._dict(filters or {})
	cond = {}
	for f in ("project_manager", "vendor", "zone", "site"):
		if filters.get(f):
			cond[f] = filters[f]
	names = frappe.get_list("UG Vendor Commercial", filters=cond, pluck="name", order_by="creation asc")
	rows = []
	for name in names:
		d = frappe.get_doc("UG Vendor Commercial", name)
		fill_commercial(d)  # 2026-11-25: today's eligibility, not the last saved one
		rows.append(frappe._dict(
			name=d.name, site=d.site, po_number=d.po_number, po_unit=d.po_unit, po_qty=d.po_qty, po_rate=d.po_rate,
			po_amount=d.po_amount, work_type=d.work_type, zone=d.zone, district=d.district, job_id=d.job_id,
			vendor=d.vendor, project_manager=d.project_manager, approval_status=d.approval_status,
			survey_length=d.survey_length, extn_length=d.extn_length, total_length=d.total_length,
			vendor_rate=d.vendor_rate, projected_cost=d.projected_cost, row_rate=d.row_rate, row_cost=d.row_cost,
			row_paid=d.row_paid, row_balance=d.row_balance, payable_after_mobilisation=d.payable_after_mobilisation,
			mobilisation_amount=d.mobilisation_amount, execution_eligible=d.execution_eligible,
			route_offer_eligible=d.route_offer_eligible, atc_eligible=d.atc_eligible, total_paid=d.total_paid,
			balance_amount=d.balance_amount, ff1_status=d.ff1_status, civil_length=d.civil_length,
			billing_amount=d.billing_amount, pnl=d.pnl, can_request_now=d.can_request_now,
		))
	return rows


@frappe.whitelist()
def download_projection(filters=None):
	"""2026-11-25: Cost Projection in the client's sheet layout (row 1 headings, Execution split noted under it)."""
	import io
	import json

	from openpyxl import Workbook
	from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
	from openpyxl.utils import get_column_letter

	if isinstance(filters, str):
		filters = json.loads(filters or "{}")
	rows = projection_rows(filters)
	pct = {name: setting(field, default) for name, field, default in TOP}
	sub = {name: setting(field, default) for name, field, default in EXECUTION}
	head = list(EXCEL_HEAD)
	head[20] = f"Mobilisation {pct['Mobilisation']:g}%"
	head[21] = f" Eligibility {pct['Execution']:g}% Slab (Execution)"
	head[22] = f" Eligibility {pct['Route Offer (FF1)']:g}% Slab (Route Offer)"
	head[23] = f" Eligibility {pct['ATC (MRS)']:g}% Slab (ATC & MRS)"

	wb = Workbook()
	ws = wb.active
	ws.title = "Sheet1"
	thin = Side(style="thin", color="808080")
	box = Border(left=thin, right=thin, top=thin, bottom=thin)
	fill = PatternFill("solid", fgColor="D9E2F3")
	for c, label in enumerate(head, 1):
		cell = ws.cell(1, c, label)
		cell.font = Font(bold=True)
		cell.fill = fill
		cell.border = box
		cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
		ws.column_dimensions[get_column_letter(c)].width = max(10, min(len(label.strip()) + 2, 22))
	ws.row_dimensions[1].height = 45
	# the Execution split under its heading, as in the client sheet (V2:V4)
	notes = [f"{sub['T&D + Chamber']:g}% - T&D & Chamber Installation", f"{sub['Cable Blowing']:g}% - Cable Blowing",
	         f"{sub['OTDR & Termination']:g}% - OTDR & Termination"]
	for i, note in enumerate(notes, 2):
		ws.cell(i, 22, note).font = Font(italic=True, size=9)
	start = 5
	numbers = set(range(4, 7)) | set(range(11, 27)) | {28, 29, 30}
	for i, r in enumerate(rows, 1):
		values = [i, r.po_number, r.po_unit, r.po_qty, r.po_rate, r.po_amount, r.work_type, r.zone, r.district,
		          r.job_id, r.survey_length, r.extn_length, r.total_length, r.vendor_rate, r.projected_cost,
		          r.row_rate, r.row_cost, r.row_paid, r.row_balance, r.payable_after_mobilisation,
		          r.mobilisation_amount, r.execution_eligible, r.route_offer_eligible, r.atc_eligible, r.total_paid,
		          r.balance_amount, r.ff1_status, r.civil_length, r.billing_amount, r.pnl]
		for c, v in enumerate(values, 1):
			cell = ws.cell(start + i - 1, c, v)
			cell.border = box
			if c in numbers:
				cell.number_format = "#,##0.00"
		if flt(r.pnl) < 0:
			ws.cell(start + i - 1, 30).font = Font(bold=True, color="C00000")
	ws.freeze_panes = "B2"
	out = io.BytesIO()
	wb.save(out)
	frappe.response.filename = "Cost Projection.xlsx"
	frappe.response.filecontent = out.getvalue()
	frappe.response.type = "binary"
