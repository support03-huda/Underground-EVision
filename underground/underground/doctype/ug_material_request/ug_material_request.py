# Last edited: 2026-12-30  (ducts typed on a site with no item code row also used; 2026-12-29: auto request from the site's Route Spec: duct = length x ducts, the spec's cable item, chambers)
# Copyright (c) 2026, huda and contributors
"""UG Material Request — material a site needs, asked for by its Project Manager once they have
approved the site. Draft → Requested (Material Team told) → Ordered (a Material Order carries it)
→ Dispatched (material dispatched to the site); the Material Team can reject it with a reason.
Not before the survey (stage 4 onwards), and what the site already holds is taken off: To Send =
needed − at site (sent − used) − already requested.

Automation: once a site is Feasible (and its PM has approved it) a Draft request is made from the
PO lengths (+ the extra % in UG Settings) — duct for the civil length, cable for the optical length —
and again for the difference when a revised PO makes them longer. When the PM sends a request, the
warehouse stock is checked: what the stock can cover is ready to dispatch, and a Draft Material
Order is made for the shortfall for the Material Team to send to Airtel."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.query_builder.functions import Sum
from frappe.utils import cint, flt, get_url_to_form, today

from underground.utils import get_role_users, get_setting

EDITABLE = ("Draft", "Rejected")


class UGMaterialRequest(Document):
	def validate(self):
		site = frappe.db.get_value(
			"UG Site", self.ug_site,
			["project_manager", "pm_user", "pm_approval_status", "is_mobilization", "site_feasibility", "final_ug_status"],
			as_dict=True,
		)
		if site.is_mobilization:
			frappe.throw(_("{0} is a Mobilization (MO) site; it has no material.").format(self.ug_site))
		# Material is for sites going to execution, asked for by the site's own Project Manager.
		if site.site_feasibility == "Not Feasible" or site.final_ug_status == "Truncated":
			frappe.throw(_("Site {0} is not going to execution ({1}); it needs no material.").format(
				self.ug_site, _(site.final_ug_status if site.final_ug_status == "Truncated" else "Not Feasible")))
		if self.is_new() and site.pm_user and frappe.session.user != site.pm_user and not self.flags.auto \
				and not {"UG Admin", "System Manager"} & set(frappe.get_roles()):
			frappe.throw(_("Material for site {0} is requested by its Project Manager {1}.").format(
				self.ug_site, site.project_manager), frappe.PermissionError)
		if site.project_manager and site.pm_approval_status not in ("In Progress", "Closed"):
			frappe.throw(
				_("Project Manager {0} has not approved site {1} yet; material is requested after the approval.").format(
					site.project_manager, self.ug_site),
				title=_("Site Not Approved"),
			)
		if self.is_new():
			self.status = "Draft"
		if self.status in EDITABLE:
			check_stage(self.ug_site)
			self.set_site_balance()

	def set_site_balance(self):
		"""Material already at the site (sent − used) and already asked for on other open requests
		is taken off what is needed: 1 km sent, 700 m used, 300 m at site, 500 m asked → 200 m to send."""
		balance = site_balance(self.ug_site, exclude=None if self.is_new() else self.name)
		capped = []
		for row in self.items:
			b = balance.get(row.item) or {}
			row.sent_qty = flt(b.get("sent"), 3)
			row.used_qty = flt(b.get("used"), 3)
			row.at_site_qty = flt(b.get("at_site"), 3)
			row.pending_qty = flt(b.get("pending"), 3)
			row.net_qty = flt(max(flt(row.qty) - max(row.at_site_qty, 0) - row.pending_qty, 0), 3)
			if row.net_qty < flt(row.qty):
				capped.append(_("{0}: asked {1}, at site {2}, already requested {3} → to send {4} {5}").format(
					frappe.bold(row.item), flt(row.qty, 3), row.at_site_qty, row.pending_qty, frappe.bold(row.net_qty),
					row.uom or ""))
		if capped and not self.flags.ignore_balance_message:
			frappe.msgprint("<br>".join(capped), title=_("Reduced by material already at the site"), indicator="orange")
		if self.items and not any(flt(row.net_qty) for row in self.items):
			frappe.throw(_("The site already has the material asked for; nothing is left to send."),
			             title=_("Nothing to Send"))


# Stages before which a site cannot ask for material (still at KMZ / survey).
EARLY_STAGES = ("1 - PO Receipt", "2 - KMZ and Team", "3 - Survey and Feasibility")


def check_stage(site):
	stage = frappe.db.get_value("UG Site", site, "current_stage")
	if stage in EARLY_STAGES:
		frappe.throw(
			_("Site {0} is still at stage {1}. Material can be requested once the survey is done and the site is Feasible.").format(
				site, frappe.bold(stage)),
			title=_("Too Early for Material"),
		)


@frappe.whitelist()
def site_balance(site, exclude=None):
	"""Per item for a site: sent (dispatched − returned), used (consumed + damaged at site), at_site
	(sent − used) and pending (To Send on other open requests of the site, less what has already been
	dispatched against them - that is counted in at_site)."""
	from underground.inventory import movements

	if not frappe.has_permission("UG Site", "read", site):
		frappe.throw(_("Not permitted to read site {0}.").format(site), frappe.PermissionError)
	out = {}
	for r in movements():
		if r.ug_site != site or r.warehouse:
			continue
		row = out.setdefault(r.item, {"sent": 0, "used": 0, "at_site": 0, "pending": 0})
		if r.kind == "Dispatched":
			row["sent"] += r.qty_in - r.qty_out
		elif r.kind == "Returned":
			row["sent"] -= r.qty_out
		else:
			row["used"] += r.qty_out - r.qty_in
		row["at_site"] += r.qty_in - r.qty_out
	request = frappe.qb.DocType("UG Material Request")
	item = frappe.qb.DocType("UG Material Request Item")
	query = (
		frappe.qb.from_(item).join(request).on(request.name == item.parent)
		.select(request.name, item.item, Sum(item.net_qty))
		.where((request.ug_site == site) & (request.status.isin(["Requested", "Ordered"]))
		       & (item.parenttype == "UG Material Request"))
		.groupby(request.name, item.item)
	)
	if exclude:
		query = query.where(request.name != exclude)
	open_rows = query.run()
	sent_against = dispatched_against({name for name, _i, _q in open_rows})
	for name, item_name, net in open_rows:
		row = out.setdefault(item_name, {"sent": 0, "used": 0, "at_site": 0, "pending": 0})
		row["pending"] += max(flt(net) - flt(sent_against.get((name, item_name))), 0)
	return {k: {f: flt(v, 3) for f, v in row.items()} for k, row in out.items()}


def dispatched_against(requests):
	"""{(request, item): qty dispatched} from dispatched Material Dispatch rows linked to the requests."""
	requests = [r for r in requests if r]
	if not requests:
		return {}
	rows = frappe.db.sql(
		"""select i.material_request, i.item, sum(i.qty)
		from `tabUG Material Dispatch Item` i join `tabUG Material Dispatch` d on d.name = i.parent
		where i.parenttype = 'UG Material Dispatch' and d.dispatched = 1 and i.material_request in %(requests)s
		group by i.material_request, i.item""",
		{"requests": requests},
	)
	return {(r, i): flt(q) for r, i, q in rows}


@frappe.whitelist()
def get_default_items(site):
	"""Starting rows from the site's PO: duct for the civil length, cable for the optical length."""
	from underground.inventory import KM_UOMS

	lengths = frappe.db.get_value("UG Site", site, ["po_civil_length", "po_optical_length"], as_dict=True) or {}
	rows = []
	for group, length in (("Duct", lengths.get("po_civil_length")), ("Cable", lengths.get("po_optical_length"))):
		item = frappe.db.get_value("UG Material Item", {"item_group": group}, "name", order_by="creation asc")
		if item and flt(length):
			uom = frappe.db.get_value("UG Material Item", item, "uom")
			# PO lengths are in metres
			qty = flt(length) / 1000 if (uom or "").strip().lower() in KM_UOMS else flt(length)
			rows.append({"item": item, "qty": flt(qty, 3), "uom": uom})
	return rows


@frappe.whitelist()
def send_request(name):
	"""Send the request to the Material Team."""
	doc = frappe.get_doc("UG Material Request", name)
	doc.check_permission("write")
	if doc.status not in EDITABLE:
		frappe.throw(_("This request is already {0}.").format(_(doc.status)))
	doc.update({"status": "Requested", "requested_by": frappe.session.user, "requested_on": today(),
	            "rejection_reason": None})
	doc.save()
	label = doc.node_id or doc.ug_site
	items = ", ".join(f"{row.item} {flt(row.net_qty or row.qty):g} {row.uom or ''}".strip() for row in doc.items)
	result = check_stock_and_order(doc)
	notify(doc, get_role_users("UG Material", "UG MIS"),
	       _("Material requested for site {0}").format(label),
	       _("{0} requested material for site {1}: {2}.").format(frappe.utils.get_fullname(), label, items)
	       + "<br>" + (result or "").replace("\n", "<br>"))
	return doc.status


@frappe.whitelist()
def reject_request(name, reason):
	"""The Material Team sends the request back with a reason."""
	if not {"UG Material", "UG Admin", "System Manager"} & set(frappe.get_roles()):
		frappe.throw(_("Only the Material Team can reject a material request."), frappe.PermissionError)
	reason = (reason or "").strip()
	if not reason:
		frappe.throw(_("Give the reason for rejecting."))
	doc = frappe.get_doc("UG Material Request", name)
	if doc.status != "Requested":
		frappe.throw(_("Only a Requested material request can be rejected."))
	doc.db_set({"status": "Rejected", "rejection_reason": reason})
	label = doc.node_id or doc.ug_site
	notify(doc, [doc.requested_by, doc.pm_user], _("Material request for site {0} rejected").format(label),
	       _("Reason: {0}").format(frappe.utils.escape_html(reason)))
	return doc.status


def notify(doc, users, subject, note):
	message = f'<p>{note}</p><p><a href="{get_url_to_form(doc.doctype, doc.name)}">{_("Open the request")}</a></p>'
	send_emails = cint(get_setting("send_emails"))
	for user in set(filter(None, users)) - {frappe.session.user}:
		frappe.get_doc(
			{
				"doctype": "Notification Log",
				"for_user": user,
				"type": "Alert",
				"document_type": doc.doctype,
				"document_name": doc.name,
				"subject": subject[:140],
				"email_content": message,
			}
		).insert(ignore_permissions=True)
		email = frappe.db.get_value("User", user, "email")
		if send_emails and email:
			frappe.sendmail(recipients=[email], subject=subject[:140], message=message,
			                reference_doctype=doc.doctype, reference_name=doc.name)


def update_from_orders(requests):
	"""Ordered quantity and status of the requests named on Material Order lines (draft orders not yet
	sent to Airtel do not count)."""
	order_item = frappe.qb.DocType("UG Material Order Item")
	order = frappe.qb.DocType("UG Material Order")
	for name in set(filter(None, requests)):
		if not frappe.db.exists("UG Material Request", name):
			continue
		rows = (
			frappe.qb.from_(order_item)
			.join(order).on(order.name == order_item.parent)
			.select(order_item.item, Sum(order_item.ordered_qty), order_item.parent)
			.where((order_item.material_request == name) & (order_item.parenttype == "UG Material Order")
			       & (order.auto_draft == 0))
			.groupby(order_item.item, order_item.parent)
			.orderby(order_item.parent)
			.run()
		)
		ordered, last_order = {}, None
		for item, qty, order in rows:
			ordered[item] = ordered.get(item, 0) + flt(qty)
			last_order = order
		doc = frappe.get_doc("UG Material Request", name)
		for row in doc.items:
			row.ordered_qty = ordered.get(row.item, 0)
			row.db_update()
		status = doc.status
		if ordered and status in ("Requested", "Ordered"):
			status = "Ordered"
		elif not ordered and status == "Ordered":
			status = "Requested"
		doc.db_set({"status": status, "material_order": last_order})


def update_dispatch_status(requests):
	"""A request is Dispatched once every row's To Send has gone out on dispatches linked to it;
	otherwise it goes back to Ordered (if ordered) or Requested."""
	requests = [r for r in set(filter(None, requests)) if frappe.db.exists("UG Material Request", r)]
	sent = dispatched_against(requests)
	for name in requests:
		doc = frappe.get_doc("UG Material Request", name)
		if doc.status in ("Draft", "Rejected"):
			continue
		rows = [r for r in doc.items if flt(r.net_qty) > 0]
		done = bool(rows) and all(flt(sent.get((name, r.item))) >= flt(r.net_qty) - 0.0005 for r in rows)
		if done:
			status = "Dispatched"
		elif doc.status == "Dispatched" or doc.status not in ("Requested", "Ordered"):
			status = "Ordered" if any(flt(r.ordered_qty) for r in doc.items) else "Requested"
		else:
			status = doc.status
		if status != doc.status:
			doc.db_set("status", status)


def open_request_for(site, item):
	"""The oldest open request of a site that asks for this item (to link a dispatch row to it)."""
	request = frappe.qb.DocType("UG Material Request")
	row = frappe.qb.DocType("UG Material Request Item")
	found = (
		frappe.qb.from_(row).join(request).on(request.name == row.parent)
		.select(request.name)
		.where((request.ug_site == site) & (row.item == item) & (row.parenttype == "UG Material Request")
		       & (request.status.isin(["Requested", "Ordered"])) & (row.net_qty > 0))
		.orderby(request.creation)
		.limit(1)
		.run()
	)
	return found[0][0] if found else None


# ------------------------------------------------------------ automation
def setting(field, default):
	value = frappe.db.get_single_value("UG Settings", field)
	return default if value is None else value


def to_item_units(metres, uom):
	from underground.inventory import KM_UOMS

	return metres / 1000 if (uom or "").strip().lower() in KM_UOMS else metres


def to_metres(qty, uom):
	from underground.inventory import KM_UOMS

	return qty * 1000 if (uom or "").strip().lower() in KM_UOMS else qty


def spec_needs(site, s, extra):
	"""2026-12-29: user - material request from the Route Spec (UG Settings -> Route Specs, by PO item code). Metres /
	numbers the site needs per item group: Duct = PO civil length x No of Ducts (no spec found: 1 duct; Aerial: 0),
	Cable = PO optical length, both + extra %; chambers = the site's No of Chambers of UG Settings -> Chamber Item
	(not set: no chamber line). Also the item to use per group: the spec's Cable Type when a cable item has that name."""
	spec = frappe.db.get_value("UG Site", site, ["spec_item_code", "spec_ducts", "spec_cable_type", "spec_chambers"],
	                           as_dict=True) or frappe._dict()
	more = 1 + flt(extra) / 100
	ducts = cint(spec.spec_ducts) if spec.spec_item_code or cint(spec.spec_ducts) else 1  # 2026-12-30: + typed ducts; nothing - 1 as before
	need = {"Duct": flt(s.po_civil_length) * ducts * more, "Cable": flt(s.po_optical_length) * more}
	prefer = {}
	cable = (spec.spec_cable_type or "").strip()
	if cable and frappe.db.exists("UG Material Item", {"name": cable, "item_group": "Cable"}):
		prefer["Cable"] = cable  # 2026-12-29: e.g. 96F
	chamber = get_setting("chamber_item")
	group = chamber and frappe.db.get_value("UG Material Item", chamber, "item_group")
	if group and group not in need and cint(spec.spec_chambers):
		need[group] = cint(spec.spec_chambers)  # 2026-12-29: Nos, no extra %
		prefer[group] = chamber
	return need, prefer


def auto_material_request(site):
	"""A Draft request for what the PO lengths (+ extra %) still need beyond what was already asked
	for on the site's requests. An open Draft made by the system is updated instead of a new one."""
	from underground.erp_stock import erp_auto_material_request, stock_enabled

	# 2026-11-23: on ERPNext Stock the request is an ERPNext Material Request
	if stock_enabled():
		return erp_auto_material_request(site)
	if not cint(setting("auto_material_request", 1)):
		return None
	s = frappe.db.get_value("UG Site", site, ["current_stage", "final_ug_status", "is_mobilization", "site_feasibility",
	                                          "po_civil_length", "po_optical_length", "project_manager",
	                                          "pm_approval_status", "pm_user"], as_dict=True)
	if (not s or s.is_mobilization or s.final_ug_status != "Active" or s.site_feasibility != "Feasible"
			or s.current_stage in EARLY_STAGES):
		return None
	if s.project_manager and s.pm_approval_status not in ("In Progress", "Closed"):
		return None
	extra = flt(setting("material_extra_percent", 2))
	need, prefer = spec_needs(site, s, extra)  # 2026-12-29: duct x ducts, the spec's cable, chambers
	rows = frappe.db.sql(
		"""select r.name, r.status, r.auto_created, i.item, i.qty, m.item_group, m.uom
		from `tabUG Material Request Item` i join `tabUG Material Request` r on r.name = i.parent
		left join `tabUG Material Item` m on m.name = i.item
		where i.parenttype = 'UG Material Request' and r.ug_site = %s and r.status != 'Rejected'
		order by r.creation""",
		site, as_dict=True,
	)
	draft = next((r.name for r in rows if r.auto_created and r.status == "Draft"), None)
	asked, used_item = {}, {}
	for r in rows:
		if r.item_group in need:
			used_item.setdefault(r.item_group, r.item)
			if r.name != draft:
				asked[r.item_group] = asked.get(r.item_group, 0) + to_metres(flt(r.qty), r.uom)
	lines = []
	for group, metres in need.items():
		short = metres - asked.get(group, 0)
		if short < 1:
			continue
		item = used_item.get(group) or prefer.get(group) or frappe.db.get_value(  # 2026-12-29: + the spec's item
			"UG Material Item", {"item_group": group}, "name", order_by="creation asc")
		if not item:
			continue
		uom = frappe.db.get_value("UG Material Item", item, "uom")
		lines.append({"item": item, "qty": flt(to_item_units(short, uom), 3), "uom": uom})
	if not lines:
		return None
	note = _("Made by the system from the PO lengths and Route Spec (+{0}% extra).").format(f"{extra:g}")  # 2026-12-29
	try:
		if draft:
			doc = frappe.get_doc("UG Material Request", draft)
			doc.set("items", [])
			for line in lines:
				doc.append("items", line)
		else:
			doc = frappe.get_doc({"doctype": "UG Material Request", "ug_site": site, "request_date": today(),
			                      "auto_created": 1, "remarks": note, "items": lines})
		doc.flags.auto = True
		doc.flags.ignore_balance_message = True
		doc.flags.ignore_permissions = True
		doc.save()
	except frappe.ValidationError:
		frappe.clear_messages()
		return None
	if not draft and s.pm_user:
		notify(doc, [s.pm_user], _("Material request ready for site {0}").format(doc.node_id or site),
		       _("A Draft Material Request was made from the PO lengths: {0}. Check it and send it to the Material Team.").format(
			       ", ".join(f"{l['item']} {l['qty']:g} {l['uom'] or ''}".strip() for l in lines)))
	return doc.name


def warehouse_stock():
	"""{item: qty in all warehouses}"""
	from underground.inventory import movements

	stock = {}
	for r in movements():
		if r.warehouse:
			stock[r.item] = stock.get(r.item, 0) + r.qty_in - r.qty_out
	return stock


def check_stock_and_order(doc):
	"""What the warehouses can cover is ready to dispatch; a Draft Material Order is made for the
	rest. Stock already promised to other open requests (not yet dispatched) is kept aside."""
	stock = warehouse_stock()
	others = frappe.db.sql(
		"""select r.name, i.item, sum(i.net_qty) from `tabUG Material Request Item` i
		join `tabUG Material Request` r on r.name = i.parent
		where i.parenttype = 'UG Material Request' and r.status = 'Requested' and r.name != %s
		group by r.name, i.item""",
		doc.name,
	)
	sent = dispatched_against({r[0] for r in others} | {doc.name})
	for name, item, net in others:
		stock[item] = stock.get(item, 0) - max(flt(net) - flt(sent.get((name, item))), 0)
	lines, notes = [], []
	for row in doc.items:
		need = max(flt(row.net_qty) - flt(sent.get((doc.name, row.item))), 0)
		if not need:
			continue
		available = max(flt(stock.get(row.item)), 0)
		cover = min(need, available)
		stock[row.item] = available - cover
		short = flt(need - cover, 3)
		unit = row.uom or ""
		if short > 0:
			lines.append({"ug_site": doc.ug_site, "item": row.item, "cable_type": row.cable_type, "duct_colour": row.duct_colour,
			              "ordered_qty": short, "uom": row.uom, "material_request": doc.name})
			notes.append(_("{0}: need {1} {2}, in stock {3} {2} → order {4} {2}").format(
				row.item, f"{need:g}", unit, f"{cover:g}", f"{short:g}"))
		else:
			notes.append(_("{0}: {1} {2} in stock → ready to dispatch").format(row.item, f"{need:g}", unit))
	if lines:
		zone = frappe.db.get_value("UG Site", doc.ug_site, "zone")
		warehouse = frappe.db.get_value("UG Warehouse", {"zone": zone}, "name") if zone else None
		try:
			order = frappe.get_doc({"doctype": "UG Material Order", "auto_draft": 1, "order_email_date": None,
			                        "warehouse": warehouse, "items": lines})
			order.flags.ignore_permissions = True
			order.insert()
			notes.append(_("Draft Material Order {0} made for the shortfall: send it to Airtel.").format(order.name))
		except frappe.ValidationError as e:
			frappe.clear_messages()
			notes.append(_("Material Order not made: {0}").format(frappe.utils.strip_html(str(e))))
	text = "\n".join(notes)
	doc.db_set("stock_check", text)
	return text


@frappe.whitelist()
def make_outward(name):
	"""A new Outward (Challan) with what is still to send on this request."""
	doc = frappe.get_doc("UG Material Request", name)
	doc.check_permission("read")
	sent = dispatched_against({name})
	rows = [{"ug_site": doc.ug_site, "item": r.item, "uom": r.uom, "material_request": name,
	         "qty": flt(max(flt(r.net_qty) - flt(sent.get((name, r.item))), 0), 3)} for r in doc.items]
	return {"ug_site": doc.ug_site, "items": [r for r in rows if r["qty"] > 0]}
