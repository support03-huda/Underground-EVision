# Last edited: 2026-12-30  (SLD / Chainage fields removed - see 2026-12-30 comments; survey card shows the survey photos taken far from the KMZ - the PM sees them before approving; 2026-12-24: vendor assignment needs no acceptance - not counted; 2026-12-21: Rejected tab only for Can Reassign Rejected roles; one Approve click finishes every level the same user may approve - ROW money COO + CFO, survey PM + COO; UG Settings switch to keep one level per click; 2026-12-17: sites to order material from Airtel once the Job ID comes; 2026-12-16: Vendor Work Orders to send / approve; punch points to verify for the PM / FF1 team (UG Settings -> Verify Punch Point); Material Requests: the material team approves / rejects (not submitted by the PM); surveys: PM step on own sites, then the COO; ROW money in Pending Approvals and the Approval Inbox; 2026-12-10: Approval Inbox: Rejected section - assignments rejected by the COO / PM with the reason; PM not sent to the COO as a To Do)
# Copyright (c) 2026, huda and contributors
"""2026-12-03: "Pending for my approval" on the Underground home page (Custom HTML Block "UG Pending Approvals").

One line per kind of work waiting for the logged-in user, with how many and a link to the list (already filtered).
Each line is shown only to the roles that act on it (UG Settings -> Who Can Do What, or the same role checks the
buttons use), and counts go through frappe.get_list, so a PM counts only the PM's own sites."""

import frappe
from frappe import _

from frappe.utils import cint, flt

from underground.utils import can
from underground.underground.doctype.ug_site import ug_site as ug_site_mod  # 2026-12-16: survey approval steps (PM, then COO)


def count(doctype, filters):
	if not frappe.has_permission(doctype, "read"):
		return 0
	return len(frappe.get_list(doctype, filters=filters, pluck="name", limit_page_length=500))


def my_site_filter(field):
	"""Records of the sites where this user is the assigned person (PM / supervisor), for the people who see all."""
	return [["UG Site", field, "=", frappe.session.user]]


@frappe.whitelist()
def get_pending():
	user = frappe.session.user
	roles = set(frappe.get_roles(user))
	admin = user == "Administrator" or bool({"System Manager", "UG Admin"} & roles)
	rows = []

	def add(label, doctype, filters, route_filters=None, n=None):
		n = count(doctype, filters) if n is None else n
		if n:
			rows.append({"label": label, "doctype": doctype, "count": n, "filters": route_filters or filters})

	from underground.underground.doctype.ug_site.ug_site import COO_ROLE, DEPLOY_APPROVERS

	# sites given to me, waiting for my Accept (the Assignments board below)
	own = 0
	for field, status in (("pm_user", "pm_approval_status"), ("supervisor_user", "sup_approval_status")):  # 2026-12-24: vendor removed - no approval
		own += frappe.db.count("UG Site", {field: user, status: "Pending"})
	if own:
		rows.append({"label": _("Sites assigned to you - accept or reject"), "count": own,
		             "board": "Pending"})
	if {COO_ROLE} & roles or admin:
		# 2026-12-04: approved / rejected on the Assignments board below (its "Waiting for COO" card)
		n = count("UG Site", [["pm_approval_status", "=", "With COO"]])
		if n:
			rows.append({"label": _("Project Managers waiting for COO approval"), "count": n,
			             "board": "With COO"})
	if DEPLOY_APPROVERS & roles:
		add(_("Deployment plans waiting for the COO"), "UG Site", [["deployment_plan_status", "=", "Pending COO"]])
	# 2026-12-16: surveys - the site's PM first (own sites), then the COO
	if ug_site_mod.is_site_pm():  # 2026-12-16: PMs only - others may not see the survey fields
		add(_("Surveys to approve (PM)"), "UG Site", [["survey_status", "=", "Done"], ["survey_approval_status", "=", ug_site_mod.SURVEY_PM_STEP],
		                                              ["pm_user", "=", frappe.session.user]])
	if can("roles_survey_approve"):
		add(_("Surveys to approve (COO)"), "UG Site", [["survey_status", "=", "Done"], ["survey_approval_status", "=", ug_site_mod.SURVEY_COO_STEP]])
	if can("roles_dpr_approve"):
		add(_("Daily Progress to approve"), "UG Daily Progress", [["approval_status", "=", "Pending"]])
	if {"UG Execution Team", "UG Project Manager"} & roles:
		add(_("Daily Progress sent back for correction"), "UG Daily Progress",
		    [["approval_status", "in", ["Needs Correction", "Rejected"]], ["owner", "=", user]])
	if {"UG Project Manager", "UG Execution Team"} & roles or admin:
		if frappe.db.exists("DocType", "Material Request") and frappe.get_meta("Material Request").has_field("ug_site"):
			sites = frappe.get_list("UG Site", pluck="name", limit_page_length=0)
			if sites:
				# 2026-12-16: the requester sends it; the material team approves it (underground.material_approval)
				add(_("Material Requests to send for approval"), "Material Request",
				    [["docstatus", "=", 0], ["ug_site", "in", sites], ["ug_approval_status", "not in", ["Pending Approval", "Approved", "PM Review"]]],
				    [["docstatus", "=", 0]])  # 2026-12-30: not those with the PM
	if "UG Project Manager" in roles or admin:  # 2026-12-30: survey person's requests the PM checks first
		pm_sites = frappe.get_all("UG Site", filters={} if admin else {"pm_user": user}, pluck="name")
		if pm_sites and frappe.db.exists("DocType", "Material Request") and frappe.get_meta("Material Request").has_field("ug_approval_status"):
			add(_("Material Requests to check (PM)"), "Material Request",
			    [["docstatus", "=", 0], ["ug_site", "in", pm_sites], ["ug_approval_status", "=", "PM Review"]], [["docstatus", "=", 0]])
	if can("roles_material_request_approve") and frappe.db.exists("DocType", "Material Request") \
			and frappe.get_meta("Material Request").has_field("ug_approval_status"):  # 2026-12-16
		add(_("Material Requests to approve"), "Material Request",
		    [["docstatus", "=", 0], ["ug_approval_status", "=", "Pending Approval"]], [["docstatus", "=", 0]])
	if can("roles_punch_point_verify"):  # 2026-12-16: PM / FF1 team (UG Settings -> Verify Punch Point)
		add(_("Punch points to verify"), "UG Punch Point", [["status", "=", "Closed"], ["verification_status", "=", "Pending Verification"]])
	# 2026-12-16: Vendor Work Orders - the PM sends them, the COO approves them (UG Settings -> Who Can Do What)
	if can("roles_vendor_wo_create"):
		add(_("Vendor Work Orders to send for approval"), "UG Vendor Work Order", [["docstatus", "=", 0], ["status", "in", ["Draft", "Rejected"]]])
	if can("roles_vendor_wo_approve"):
		add(_("Vendor Work Orders to approve"), "UG Vendor Work Order", [["docstatus", "=", 0], ["status", "=", "Pending COO"]])
	# 2026-12-17: client - sites with a Job ID whose material is not yet ordered (booked) from Airtel
	if can("roles_airtel_material_order"):
		add(_("Sites to order material from Airtel"), "UG Site", [["job_id", "is", "set"], ["airtel_booking_status", "!=", "Booked"]])
	# 2026-12-03: same lists as the mobile app's home (mobile.pm_pending) - surveys given to me, vendor rates to send
	if "UG Survey Team" in roles:
		add(_("Surveys assigned to you, not done yet"), "UG Site",
		    [["survey_assigned_to", "=", user], ["survey_status", "!=", "Done"]])
	if can("roles_vendor_rate_send"):
		add(_("Vendor rates to send for approval"), "UG Vendor Commercial", [["approval_status", "in", ["Draft", "Rejected"]]])
	if can("roles_vendor_rate_approve"):
		add(_("Vendor rates to approve"), "UG Vendor Commercial", [["approval_status", "=", "Pending Approval"]])
		add(_("Vendor payment requests to approve"), "UG Vendor Payment", [["docstatus", "=", 0]])
	if can("roles_vendor_payment"):
		add(_("Vendor payments to pay"), "UG Vendor Payment", [["docstatus", "=", 1], ["payment_status", "=", "Unpaid"]])
	if can("roles_invoice_approver"):
		add(_("Invoices to approve"), "UG Invoice", [["docstatus", "=", 0]])
	if can("roles_invoice_create"):
		add(_("Invoices returned for correction"), "UG Invoice", [["docstatus", "=", 0], ["return_reason", "is", "set"]])
	# 2026-12-15: ROW money - COO / CFO decisions, Accounts release, ROW Manager's records sent back
	from underground import row_money

	for doctype, label in ((row_money.BUDGET, _("ROW budgets")), (row_money.REQUEST, _("ROW payment requests")),
	                       (row_money.EXTENSION, _("ROW budget extensions"))):
		if can(row_money.COO):
			add(_("{0} waiting for COO approval").format(label), doctype, [["status", "=", "Pending COO"]])
		if can(row_money.CFO):
			add(_("{0} waiting for CFO approval").format(label), doctype, [["status", "=", "Pending CFO"]])
		if can(row_money.MANAGER):
			add(_("{0} sent back for correction").format(label), doctype, [["status", "=", "Needs Correction"]])
	if can(row_money.ACCOUNTS):
		add(_("ROW payments to release"), row_money.REQUEST, [["status", "=", "Approved"], ["payment_status", "=", "Unpaid"]])
	return rows



# ------------------------------------------------------------------------------------------------ Approval Inbox
# 2026-12-04: user's mockup - one inbox for everything waiting for the user's decision: counts on top (pending,
# approved / rejected today, overdue), filters, the list with Approve / Reject on each row, a detail pane (fields,
# attachments, timeline, comment) and "Approve selected". Every button runs the same server step as the form's
# own button (same role checks); each decision is written to UG Approval Log.

INBOX_KINDS = {
	"coo_pm": (_("PM Allocation"), "purple"),
	"assignment": (_("Assignment"), "purple"),
	"deployment": (_("Deployment Plan"), "blue"),
	"survey": (_("Survey"), "blue"),
	"dpr": (_("Daily Progress"), "cyan"),
	"punch_point": (_("Punch Point"), "red"),
	"vendor_rate": (_("Vendor Rate"), "green"),
	"vendor_payment": (_("Vendor Payment"), "green"),
	"invoice": (_("Invoice"), "pink"),
	"material": (_("Material Request"), "orange"),
	"row_money": (_("ROW Money"), "yellow"),  # 2026-12-15: ROW budget / payment request / budget extension
	"task": (_("To Do"), "gray"),
	"rejected": (_("Rejected"), "red"),  # 2026-12-10
}


def _full_name(user):
	from frappe.utils import get_fullname

	return get_fullname(user) if user and frappe.db.exists("User", user) else (user or "")


def _money(v):
	return frappe.utils.fmt_money(flt(v), currency="INR", precision=0) if flt(v) else ""


def _item(kind, doctype, name, title, since, person="", subtitle="", amount="", fields=None, actions=None, sub=None,
          can_open=True, tag=None):
	from frappe.utils import get_datetime, now_datetime

	label, tone = INBOX_KINDS[kind]
	since_dt = get_datetime(since) if since else None
	hours = max(0, (now_datetime() - since_dt).total_seconds() / 3600) if since_dt else 0
	return {
		"key": f"{kind}|{doctype}|{name}|{sub or ''}",
		"kind": kind, "tag": tag or label, "tone": tone, "doctype": doctype, "name": name, "sub": sub,
		"title": title or name, "subtitle": subtitle or "", "person": person or "", "amount": amount or "",
		"since": str(since_dt) if since_dt else None, "age_hours": round(hours, 1),
		"fields": [[k, v] for k, v in (fields or []) if v not in (None, "", 0)],
		"actions": actions or [], "can_open": can_open,
	}


def inbox_items():
	from underground.underground.doctype.ug_site.ug_site import ASSIGNMENTS, COO_ROLE, DEPLOY_APPROVERS
	from underground.vendor_billing import FINANCE_KEY, PM_KEY

	user = frappe.session.user
	roles = set(frappe.get_roles(user))
	admin = user == "Administrator" or bool({"System Manager", "UG Admin"} & roles)
	items = []
	site_fields = ["name", "node_id", "node_name", "zone", "work_type", "po_number", "po_amount", "kmz_route_length"]

	def site_info(s):
		return [(_("Site"), s.name), (_("PO"), s.po_number), (_("Work Type"), s.work_type), (_("Area"), s.zone),
		        (_("KMZ Route"), f"{flt(s.kmz_route_length):.0f} m" if s.kmz_route_length else None)]

	if COO_ROLE in roles or admin:
		for s in frappe.get_list("UG Site", filters={"pm_approval_status": "With COO"},
		                         fields=site_fields + ["project_manager", "pm_request_date", "modified_by"]):
			items.append(_item("coo_pm", "UG Site", s.name, s.node_id, s.pm_request_date, s.project_manager,
			                   s.node_name, _money(s.po_amount), [(_("Project Manager"), s.project_manager), *site_info(s)],
			                   ["approve", "reject"], sub="Project Manager"))
	# sites given to me, waiting for my acceptance (hidden from me until then, so read without permission)
	for kind, a in ASSIGNMENTS.items():
		p = a["prefix"]
		for s in frappe.get_all("UG Site", filters={a["user_field"]: user, f"{p}_approval_status": "Pending"},
		                        fields=site_fields + [f"{p}_request_date"]):
			items.append(_item("assignment", "UG Site", s.name, s.node_id, s.get(f"{p}_request_date"), "",
			                   _("Assigned to you as {0}").format(_(kind)), _money(s.po_amount), site_info(s),
			                   ["approve", "reject"], sub=kind, can_open=False))
	if DEPLOY_APPROVERS & roles:
		for s in frappe.get_list("UG Site", filters={"deployment_plan_status": "Pending COO"},
		                         fields=site_fields + ["project_manager", "modified"]):
			items.append(_item("deployment", "UG Site", s.name, s.node_id, s.modified, s.project_manager, s.node_name,
			                   "", site_info(s), ["approve", "reject"]))
	# 2026-12-16: the surveys whose turn is this user's (PM step on own sites, COO step)
	for s in ug_site_mod.surveys_waiting(site_fields + ["survey_done_by", "survey_actual_date", "survey_length",
	                                                    "site_feasibility", "survey_photo_check"]):
		# 2026-12-26: user - far survey photos "should be in the pending approval dashboard": shown on the survey card
		far = [p.strip() for p in (s.survey_photo_check or "").split("·") if "🔴" in p]
		far += [f"{_('Photo')} {r.idx}: {r.location_flag}" for r in frappe.get_all("UG Photo", filters={
			"parenttype": "UG Site", "parent": s.name, "parentfield": "survey_photos", "location_flag": ["like", "🔴%"]},
			fields=["idx", "location_flag"], order_by="idx asc")]
		items.append(_item("survey", "UG Site", s.name, s.node_id, s.survey_actual_date, _full_name(s.survey_done_by),
		                   " · ".join(filter(None, [s.node_name, _("🔴 Photos far from the KMZ") if far else None])),
		                   f"{flt(s.survey_length):.0f} m" if s.survey_length else "",
		                   [(_("Feasibility"), s.site_feasibility), (_("Survey Length"),
		                    f"{flt(s.survey_length):.0f} m" if s.survey_length else None),
		                    (_("Photos Far From KMZ"), ", ".join(far) or None), *site_info(s)],
		                   ["approve", "reject"]))
	if can("roles_dpr_approve"):
		for d in frappe.get_list("UG Daily Progress", filters={"approval_status": "Pending"},
		                         fields=["name", "node_id", "node_name", "ug_site", "progress_date", "td_km", "cable_blowing_km",
		                                 "section_chainage", "chambers", "owner", "creation", "vendor"]):
			items.append(_item("dpr", "UG Daily Progress", d.name, d.name, d.creation, _full_name(d.owner),
			                   " · ".join(filter(None, [d.node_id, frappe.format(d.progress_date, {"fieldtype": "Date"})])),
			                   f"{flt(d.td_km):g} km", [(_("Site"), d.ug_site), (_("Date"), frappe.format(d.progress_date, {"fieldtype": "Date"})),
			                   (_("T&D"), f"{flt(d.td_km):g} km"), (_("Cable Blowing"), f"{flt(d.cable_blowing_km):g} km"),
			                   (_("Chambers"), d.chambers), (_("Vendor"), d.vendor)],  # 2026-12-30: Chainage removed (user)
			                   ["approve", "reject", "send_back"]))
	if can("roles_punch_point_verify"):  # 2026-12-16: PM / FF1 team (UG Settings)
		for d in frappe.get_list("UG Punch Point", filters={"status": "Closed", "verification_status": "Pending Verification"},
		                         fields=["name", "node_id", "ug_site", "issue_description", "action_taken", "pp_category",
		                                 "responsible_party", "nc_resolved_date", "modified", "modified_by"]):
			items.append(_item("punch_point", "UG Punch Point", d.name, d.name, d.nc_resolved_date or d.modified,
			                   _full_name(d.modified_by), d.node_id, "", [(_("Site"), d.ug_site), (_("Category"), d.pp_category),
			                   (_("Issue"), d.issue_description), (_("Action Taken"), d.action_taken),
			                   (_("Responsible"), d.responsible_party)], ["approve", "send_back"]))
	if can(FINANCE_KEY):
		for d in frappe.get_list("UG Vendor Commercial", filters={"approval_status": "Pending Approval"},
		                         fields=["name", "site", "job_id", "node_name", "vendor", "vendor_rate", "total_length",
		                                 "projected_cost", "sent_by", "sent_on", "po_rate"]):
			items.append(_item("vendor_rate", "UG Vendor Commercial", d.name, d.job_id or d.name, d.sent_on,
			                   _full_name(d.sent_by), d.vendor, f"{_money(d.vendor_rate)}/m",
			                   [(_("Site"), d.site), (_("Vendor"), d.vendor), (_("Vendor Rate"), f"{_money(d.vendor_rate)}/m"),
			                    (_("PO Rate"), f"{_money(d.po_rate)}/m" if d.po_rate else None),
			                    (_("Length"), f"{flt(d.total_length):.0f} m" if d.total_length else None),
			                    (_("Projected Cost"), _money(d.projected_cost))], ["approve", "reject"]))
		for d in frappe.get_list("UG Vendor Payment", filters={"docstatus": 0},
		                         fields=["name", "site", "job_id", "vendor", "slab", "amount", "request_date", "owner",
		                                 "creation", "remarks", "can_request"]):
			items.append(_item("vendor_payment", "UG Vendor Payment", d.name, d.name, d.creation, _full_name(d.owner),
			                   d.vendor, _money(d.amount), [(_("Site"), d.site), (_("Job ID"), d.job_id), (_("Vendor"), d.vendor),
			                   (_("Slab"), d.slab), (_("Amount"), _money(d.amount)), (_("Can Request"), _money(d.can_request)),
			                   (_("Remarks"), d.remarks)], ["approve"]))
	if can("roles_invoice_approver"):
		for d in frappe.get_list("UG Invoice", filters={"docstatus": 0, "return_reason": ["is", "not set"]},
		                         fields=["name", "ug_site", "node_id", "bill_type", "grand_total", "taxable_amount", "owner",
		                                 "creation", "po_number"]):
			items.append(_item("invoice", "UG Invoice", d.name, d.name, d.creation, _full_name(d.owner),
			                   " · ".join(filter(None, [d.node_id, d.bill_type])), _money(d.grand_total),
			                   [(_("Site"), d.ug_site), (_("Bill"), d.bill_type), (_("PO"), d.po_number),
			                    (_("Taxable"), _money(d.taxable_amount)), (_("Grand Total"), _money(d.grand_total))],
			                   ["approve", "send_back"]))
	# 2026-12-16: user's rule - the material team approves a site's Material Request (Approve / Reject here); the
	# requester's own drafts / rejected ones are tasks (open, then Send for Approval)
	from underground import material_approval

	mr_work = material_approval.app_work()
	for d in mr_work["approve"] + mr_work["send"]:
		mine = d.ug_approval_status != material_approval.PENDING
		items.append(_item("material", "Material Request", d.name, d.name, d.get("creation") or d.transaction_date,
		                   _full_name(d.ug_sent_by or d.owner), d.node_id or d.ug_site, "",
		                   [(_("Site"), d.ug_site), (_("Status"), _(d.ug_approval_status or material_approval.DRAFT)),
		                    (_("From Store"), d.set_from_warehouse),
		                    (_("Items"), ", ".join(f"{r.item_code} {flt(r.qty):g} {r.uom or ''}".strip() for r in d.lines)),
		                    (_("Rejection Reason"), d.ug_approval_remarks),
		                    (_("Required By"), frappe.format(d.schedule_date, {"fieldtype": "Date"}))],
		                   [] if mine else ["approve", "reject"]))

	# 2026-12-15: ROW money waiting for this user's COO / CFO decision
	from underground import row_money

	for status, key in (("Pending COO", row_money.COO), ("Pending CFO", row_money.CFO)):
		if not can(key):
			continue
		for doctype in row_money.DOCTYPES:
			amount_field = {row_money.BUDGET: "projected_cost", row_money.REQUEST: "amount",
			                row_money.EXTENSION: "additional_budget"}[doctype]
			for d in frappe.get_list(doctype, filters={"status": status},
			                         fields=["name", "ug_site", "node_id", "sent_by", "sent_on", amount_field]):
				items.append(_item("row_money", doctype, d.name, d.node_id or d.name, d.sent_on, _full_name(d.sent_by),
				                   _(doctype), _money(d.get(amount_field)), [(_("Site"), d.ug_site), (_("Status"), _(status))],
				                   ["approve", "reject", "send_back"]))

	# things to do (no approval: open and finish them)
	def task(label, doctype, filters, title_field, since_field):
		for d in frappe.get_list(doctype, filters=filters, fields=["name", title_field, since_field], limit_page_length=100):
			items.append(_item("task", doctype, d.name, d.get(title_field) or d.name, d.get(since_field), "", label))

	if {"UG Execution Team", "UG Project Manager"} & roles:
		task(_("Daily Progress sent back for correction"), "UG Daily Progress",
		     [["approval_status", "in", ["Needs Correction", "Rejected"]], ["owner", "=", user]], "node_id", "approved_on")
	if "UG Survey Team" in roles:
		task(_("Survey assigned to you"), "UG Site", [["survey_assigned_to", "=", user], ["survey_status", "!=", "Done"]],
		     "node_id", "modified")
	if can(PM_KEY):
		task(_("Vendor rate to send for approval"), "UG Vendor Commercial", [["approval_status", "in", ["Draft", "Rejected"]]],
		     "job_id", "modified")
	if can("roles_vendor_payment"):
		task(_("Vendor payment to pay"), "UG Vendor Payment", [["docstatus", "=", 1], ["payment_status", "=", "Unpaid"]],
		     "job_id", "modified")
	if can("roles_invoice_create"):
		task(_("Invoice returned for correction"), "UG Invoice", [["docstatus", "=", 0], ["return_reason", "is", "set"]],
		     "node_id", "modified")
	if can(row_money.ACCOUNTS):  # 2026-12-15
		task(_("ROW payment to release"), row_money.REQUEST, [["status", "=", "Approved"], ["payment_status", "=", "Unpaid"]],
		     "node_id", "cfo_on")
	if can(row_money.MANAGER):  # 2026-12-15
		for doctype in row_money.DOCTYPES:
			task(_("{0} sent back for correction").format(_(doctype)), doctype, [["status", "=", "Needs Correction"]],
			     "node_id", "modified")
	if can_reassign():  # 2026-12-10: PM saved with "Save only" - still to send to the COO
		task(_("Project Manager not sent for COO approval"), "UG Site", [["pm_approval_status", "=", "Not Sent"]],
		     "node_id", "pm_request_date")
	items.sort(key=lambda i: (i["kind"] == "task", -i["age_hours"]))
	return items


def can_reassign():
	"""2026-12-10: who picks another person / asks again on a rejected assignment (as get_assignments: sees all sites and
	may edit them - MIS, Admin...)."""
	# 2026-12-21: user - the Rejected tab only for UG Settings -> Can Reassign Rejected (MIS, COO; Admin always), not for
	# every role that sees all sites (Accounts, Billing, Material, Management saw it)
	return can("roles_reassign") and frappe.has_permission("UG Site", "write")


def rejected_items():
	"""2026-12-10: user's ask - a Rejected section in the Approval Inbox: every PM / Supervisor assignment rejected by the
	COO or by the person, with the reason, who rejected it and when, and Ask Again / Assign Another. It leaves the list
	once asked again or another person is picked."""
	from underground.underground.doctype.ug_site.ug_site import ASSIGNMENTS, COO_FIRST

	if not can_reassign():
		return []
	kinds = {k: a for k, a in ASSIGNMENTS.items() if k != "Vendor"}  # the vendor approves nothing
	fields = ["name", "node_id", "node_name", "zone", "work_type", "po_number", "kmz_route_length"]
	or_filters = []
	for a in kinds.values():
		p = a["prefix"]
		fields += [a["field"], f"{p}_approval_status", f"{p}_approved_on", f"{p}_approval_remarks"]
		or_filters.append([f"{p}_approval_status", "in", ["Rejected", "Rejected by COO"]])
	sites = frappe.get_list("UG Site", fields=fields, or_filters=or_filters, limit_page_length=200, order_by="modified desc")
	if not sites:
		return []
	# who rejected and when: the latest Rejected decision of each site and step (UG Approval Log)
	last = {}
	for log in frappe.get_all("UG Approval Log", filters={"reference_doctype": "UG Site", "action": "Rejected",
	                                                      "reference_name": ["in", [s.name for s in sites]]},
	                          fields=["reference_name", "kind", "user", "creation"], order_by="creation desc"):
		last.setdefault((log.reference_name, log.kind), log)
	out = []
	for s in sites:
		for kind, a in kinds.items():
			p = a["prefix"]
			status = s.get(f"{p}_approval_status")
			if status not in ("Rejected", "Rejected by COO"):
				continue
			by_coo = status == "Rejected by COO"
			log = last.get((s.name, _("PM Allocation") if by_coo else _("{0} Assignment").format(_(kind))))
			by = _full_name(log.user) if log else ""
			short = _("PM") if kind == "Project Manager" else _(kind)
			reason = s.get(f"{p}_approval_remarks") or ""
			item = _item("rejected", "UG Site", s.name, s.node_id, log.creation if log else s.get(f"{p}_approved_on"),
			             s.get(a["field"]), s.node_name, "",
			             [(_("Reason"), reason), (_("Rejected By"), " · ".join(filter(None, [_("COO") if by_coo else _(kind), by]))),
			              (_(kind), s.get(a["field"])), (_("Site"), s.name), (_("PO"), s.po_number),
			              (_("Work Type"), s.work_type), (_("Area"), s.zone)],
			             sub=kind, tag=_("Rejected by COO") if by_coo else _("Rejected by {0}").format(short))
			item.update({"key": f"rejected|UG Site|{s.name}|{kind}", "reason": reason, "rejected_by": by,
			             "assign_field": a["field"], "fix": ["ask_again", "assign_other"]})
			out.append(item)
	out.sort(key=lambda i: i["age_hours"])
	return out


@frappe.whitelist()
def get_inbox():
	from frappe.utils import today

	from underground.utils import get_setting

	items = inbox_items()
	overdue_hours = cint(get_setting("approval_overdue_days")) * 24
	logs = frappe.get_all("UG Approval Log", filters={"user": frappe.session.user, "creation": [">=", today()]},
	                      fields=["action"])
	for i in items:
		i["overdue"] = bool(overdue_hours and i["actions"] and i["age_hours"] > overdue_hours)
	return {
		"items": items,
		"rejected": rejected_items(),  # 2026-12-10
		"show_rejected": can_reassign(),
		"stats": {
			"pending": sum(1 for i in items if i["actions"]),
			"approved_today": sum(1 for log in logs if log.action == "Approved"),
			"rejected_today": sum(1 for log in logs if log.action in ("Rejected", "Sent Back")),
			"overdue": sum(1 for i in items if i["overdue"]),
			"tasks": sum(1 for i in items if not i["actions"]),
		},
		"overdue_days": cint(get_setting("approval_overdue_days")),
	}


def _run(kind, doctype, name, action, remarks, sub):
	"""The same server step as the document's own button."""
	from underground.underground.doctype.ug_daily_progress import ug_daily_progress as dpr
	from underground.underground.doctype.ug_punch_point.ug_punch_point import verify_punch_point
	from underground.underground.doctype.ug_site import ug_site
	from underground import vendor_billing

	ok = action == "approve"
	if action != "approve" and not remarks:
		frappe.throw(_("Write the reason in the comment box first."))
	took_remarks = True
	if kind == "coo_pm":
		ug_site.coo_decide_assignment(name, sub or "Project Manager", 1 if ok else 0, remarks)
	elif kind == "assignment":
		ug_site.respond_assignment(name, sub, 1 if ok else 0, remarks)
	elif kind == "deployment":
		ug_site.decide_deployment_plan(name, 1 if ok else 0, remarks)
	elif kind == "survey":
		ug_site.approve_survey(name) if ok else ug_site.reject_survey(name, remarks)
		took_remarks = not ok
	elif kind == "dpr":
		if ok:
			dpr.approve(name)
			took_remarks = False
		elif action == "send_back":
			dpr.needs_correction(name, remarks)
		else:
			dpr.reject(name, remarks)
	elif kind == "punch_point":
		verify_punch_point(name, 1 if ok else 0, remarks)
	elif kind == "vendor_rate":
		vendor_billing.approve_rate(name) if ok else vendor_billing.reject_rate(name, remarks)
		took_remarks = not ok
	elif kind == "row_money":  # 2026-12-15: same step as the form's buttons (logs itself)
		from underground import row_money

		row_money.decide(doctype, name, {"approve": "Approved", "reject": "Rejected", "send_back": "Needs Correction"}[action],
		                 remarks)
	elif kind == "material":  # 2026-12-16: same step as the form's Approve / Reject (logs itself)
		from underground import material_approval

		material_approval.approve(name) if ok else material_approval.reject(name, remarks)
		took_remarks = True
	elif kind in ("vendor_payment", "invoice") and ok:  # 2026-12-16: material moved above
		frappe.get_doc(doctype, name).submit()
		took_remarks = False
	elif kind == "invoice" and action == "send_back":
		doc = frappe.get_doc(doctype, name)
		if not frappe.has_permission(doctype, "write", doc) or not can("roles_invoice_approver"):
			frappe.throw(_("Only the Billing Approver returns an invoice."), frappe.PermissionError)
		doc.db_set("return_reason", remarks)
		from underground.vendor_billing import notify

		notify([doc.owner], _("Invoice {0} returned for correction: {1}").format(doc.name, remarks)[:140], doc)
	else:
		frappe.throw(_("This action is not available here."))
	if remarks and not took_remarks:
		frappe.get_doc(doctype, name).add_comment("Comment", remarks)
	# 2026-12-04: the assignment / survey / DPR / punch point / rate / plan steps log themselves (also from the mobile
	# app and the forms); the rest is logged here
	if kind in ("vendor_payment", "invoice"):  # 2026-12-16: material logs itself (material_approval)
		log_decision(doctype, name, {"approve": "Approved", "reject": "Rejected", "send_back": "Sent Back"}[action],
		             INBOX_KINDS[kind][0], remarks)


def log_decision(doctype, name, action, kind, remarks=None):
	"""2026-12-04: one UG Approval Log line (Approved / Rejected / Sent Back) - the Approval Inbox's "today" counts and
	timeline. Called by every approval step, wherever it is taken (desk, mobile app, inbox)."""
	if not frappe.db.table_exists("UG Approval Log"):
		return
	frappe.get_doc({"doctype": "UG Approval Log", "user": frappe.session.user, "action": action, "kind": kind,
	                "reference_doctype": doctype, "reference_name": name, "remarks": remarks or None}
	               ).insert(ignore_permissions=True)


@frappe.whitelist(methods=["POST"])
def inbox_act(kind, doctype, name, action, remarks=None, sub=None):
	if kind not in INBOX_KINDS or action not in ("approve", "reject", "send_back"):
		frappe.throw(_("This action is not available here."))
	_run(kind, doctype, name, action, (remarks or "").strip(), sub or None)
	if action == "approve":
		_finish_levels(kind, doctype, name, sub or None)  # 2026-12-21: the next level too, when it is the same user's
	return "ok"


def _finish_levels(kind, doctype, name, sub):
	"""2026-12-21: user - "why do I have to press Approve twice?" - a ROW budget / payment / extension (COO then CFO) or a
	survey (PM then COO) came back to the same user for its next level (Admin holds every role). After an approval, the
	same item is approved again while it is still waiting for this user, one level each time. UG Settings -> Approve
	Each Level Separately keeps the old way (one level per click)."""
	from underground.utils import get_setting

	if cint(get_setting("approve_each_level_separately")):
		return
	key = f"{kind}|{doctype}|{name}|{sub or ''}"  # 2026-12-21: same key as _item - only this item, not other steps of the doc
	for _level in INBOX_KINDS:  # 2026-12-21: loop guard - never more rounds than there are kinds of approval
		waiting = next((i for i in inbox_items() if i["key"] == key and "approve" in i["actions"]), None)
		if not waiting:
			return
		frappe.db.savepoint("ug_next_level")
		try:
			_run(kind, doctype, name, "approve", "", sub)
		except Exception:
			frappe.db.rollback(save_point="ug_next_level")  # 2026-12-21: the earlier level stays approved
			frappe.local.message_log = []
			return


@frappe.whitelist(methods=["POST"])
def inbox_approve_many(items):
	"""Approve selected: each one on its own (one failing does not stop the others)."""
	done, failed = 0, []
	for i in frappe.parse_json(items) or []:
		frappe.db.savepoint("ug_inbox")
		try:
			if i.get("kind") not in INBOX_KINDS:
				frappe.throw(_("This action is not available here."))
			_run(i["kind"], i["doctype"], i["name"], "approve", "", i.get("sub"))
			_finish_levels(i["kind"], i["doctype"], i["name"], i.get("sub"))  # 2026-12-21: every level of this user
			done += 1
		except Exception as e:
			frappe.db.rollback(save_point="ug_inbox")
			msg = frappe.utils.strip_html(str(e)) or _("Could not approve")
			failed.append({"name": i.get("title") or i.get("name"), "error": msg[:200]})
		frappe.local.message_log = []
	return {"done": done, "failed": failed}


@frappe.whitelist()
def inbox_detail(doctype, name):
	"""Attachments and timeline (created, comments, decisions) of one inbox item."""
	from underground.underground.doctype.ug_site.ug_site import ASSIGNMENTS

	user = frappe.session.user
	own = doctype == "UG Site" and user in (frappe.db.get_value("UG Site", name, [a["user_field"] for a in ASSIGNMENTS.values()]) or ())
	if not (own or frappe.has_permission(doctype, "read", name)):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	owner, creation = frappe.db.get_value(doctype, name, ["owner", "creation"])
	timeline = [{"when": str(creation), "text": _("{0} created it").format(_full_name(owner))}]
	for c in frappe.get_all("Comment", filters={"reference_doctype": doctype, "reference_name": name,
	                                            "comment_type": ["in", ["Comment", "Info"]]},
	                        fields=["content", "comment_email", "owner", "creation"], order_by="creation desc", limit=8):
		timeline.append({"when": str(c.creation), "text": f"{_full_name(c.owner)}: {frappe.utils.strip_html(c.content or '')[:200]}"})
	for log in frappe.get_all("UG Approval Log", filters={"reference_doctype": doctype, "reference_name": name},
	                          fields=["user", "action", "remarks", "creation"], order_by="creation desc", limit=8):
		text = _("{0}: {1}").format(_full_name(log.user), _(log.action))
		timeline.append({"when": str(log.creation), "text": text + (f" - {log.remarks}" if log.remarks else "")})
	timeline.sort(key=lambda t: t["when"], reverse=True)
	files = frappe.get_all("File", filters={"attached_to_doctype": doctype, "attached_to_name": name, "is_folder": 0},
	                       fields=["file_name", "file_url"], order_by="creation desc", limit=6)
	return {"timeline": timeline[:10], "files": files}
