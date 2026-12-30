# Last edited: 2026-12-30  (survey person -> PM -> material team: a request sent by anyone but the site's PM goes to the PM first, who may change it and sends it on or back; 2026-12-16: new: Material Request approval by the material team - Send for Approval -> Approve / Reject)
# Copyright (c) 2026, huda and contributors
"""2026-12-16: user's rule - a site's Material Request goes to the material team for approval, not to the COO.

The PM (or whoever makes the request) saves it, then presses "Send for Approval": it is locked and the material team
gets a bell. The material team approves it (the request is submitted, and the Outward / Inward follow) or rejects it
with a reason (the requester corrects it and sends it again). Who approves is UG Settings -> Who Can Do What ->
Approve Material Request; the statuses are on the request (custom fields, CUSTOM_FIELDS below).

2026-12-30: user - "the survey person requests material and it goes to the PM; the PM changes it if needed, then it goes
to the material person". Sent by anyone but the site's PM: PM Review - the site's PM (UG Site -> PM User) may change it,
then Send to Material Team (Pending Approval) or Send Back (Rejected, with the reason). Sent by the PM: straight to
the material team, as before."""

import frappe
from frappe import _
from frappe.utils import now_datetime

from underground.utils import can, get_role_users, is_super, roles_for  # 2026-12-30: + is_super - Admin may act for the PM

APPROVE_KEY = "roles_material_request_approve"  # 2026-12-16: UG Settings -> Who Can Do What list
DRAFT, PENDING, APPROVED, REJECTED = "Draft", "Pending Approval", "Approved", "Rejected"  # 2026-12-16: the steps
PM_REVIEW = "PM Review"  # 2026-12-30: sent by the survey person / team - the site's PM checks it first
SENDABLE = (None, "", DRAFT, REJECTED)  # 2026-12-16: the requester may change and send it in these
# 2026-12-16: the approval fields on ERPNext's Material Request (made by the patch material_request_approval)
CUSTOM_FIELDS = {
	"Material Request": [
		{"fieldname": "ug_approval_status", "fieldtype": "Select", "label": "Approval Status", "read_only": 1,
		 "options": "\n".join(["", DRAFT, PM_REVIEW, PENDING, APPROVED, REJECTED]), "default": DRAFT, "allow_on_submit": 1,  # 2026-12-30: + PM Review
		 "in_list_view": 1, "in_standard_filter": 1, "no_copy": 1, "insert_after": "ug_auto_created"},
		{"fieldname": "ug_sent_by", "fieldtype": "Link", "options": "User", "label": "Sent for Approval By",
		 "read_only": 1, "no_copy": 1, "insert_after": "ug_approval_status"},
		{"fieldname": "ug_pm_checked_by", "fieldtype": "Link", "options": "User", "label": "Checked by PM",  # 2026-12-30
		 "read_only": 1, "no_copy": 1, "insert_after": "ug_sent_by"},
		{"fieldname": "ug_approved_by", "fieldtype": "Link", "options": "User", "label": "Approved / Rejected By",
		 "read_only": 1, "no_copy": 1, "allow_on_submit": 1, "insert_after": "ug_pm_checked_by"},  # 2026-12-30: after Checked by PM
		{"fieldname": "ug_approved_on", "fieldtype": "Datetime", "label": "Approved / Rejected On", "read_only": 1,
		 "no_copy": 1, "allow_on_submit": 1, "insert_after": "ug_approved_by"},
		{"fieldname": "ug_approval_remarks", "fieldtype": "Small Text", "label": "Rejection Reason", "read_only": 1,
		 "no_copy": 1, "insert_after": "ug_approved_on", "depends_on": "eval:doc.ug_approval_status=='Rejected'"},
	]
}


def applies(doc):
	"""2026-12-16: only site requests on ERPNext Stock go through this approval."""
	from underground.erp_stock import stock_enabled

	return bool(doc.get("ug_site") and stock_enabled() and frappe.get_meta(doc.doctype).has_field("ug_approval_status"))


def approvers():
	"""2026-12-16: enabled users of UG Settings -> Approve Material Request (for the bell)."""
	return get_role_users(*roles_for(APPROVE_KEY))


def site_pm(doc):
	"""2026-12-30: the user of the request's site PM (UG Site -> PM User); None when the site has no PM."""
	return frappe.db.get_value("UG Site", doc.get("ug_site"), "pm_user") if doc.get("ug_site") else None


def is_site_pm(doc, user=None):
	"""2026-12-30: the site's PM - or Admin (UG Settings -> Can Approve / Reject Every Step) acting for the PM."""
	user = user or frappe.session.user
	return user == site_pm(doc) or is_super(user)


def validate(doc, method=None):
	"""2026-12-16 (Material Request validate): a request waiting for approval cannot be changed; a new or copied one
	starts as Draft."""
	if not applies(doc) or doc.flags.ug_mr_step:
		return
	if doc.is_new():
		doc.ug_approval_status = DRAFT
		return
	before = doc.get_doc_before_save()
	if before and before.get("ug_approval_status") == PENDING and doc.docstatus == 0:
		frappe.throw(_("Material Request {0} is waiting for approval - it cannot be changed now.").format(doc.name),
		             title=_("Waiting for Approval"))
	if before and before.get("ug_approval_status") == PM_REVIEW and doc.docstatus == 0 and not is_site_pm(doc):
		frappe.throw(_("Material Request {0} is with the site's PM - only the PM can change it now.").format(doc.name),
		             title=_("With the PM"))  # 2026-12-30: the PM may change it


def before_submit(doc, method=None):
	"""2026-12-16 (Material Request before_submit): submitted only by its approval (Approve button)."""
	if applies(doc) and not doc.flags.ug_mr_step:
		frappe.throw(_("Use Send for Approval - the material team approves the request."), title=_("Approval Needed"))


def on_submit_alert(doc):
	"""2026-12-16: the requester is told the request is approved."""
	from underground.alerts import notify, site_label

	notify([doc.get("ug_sent_by") or doc.owner], _("Material Request {0} for {1} approved").format(
		doc.name, site_label(doc.ug_site)), doc)


@frappe.whitelist(methods=["POST"])
def send(name):
	"""2026-12-16: the requester sends a saved Draft / Rejected request to the material team."""
	doc = frappe.get_doc("Material Request", name)
	doc.check_permission("write")
	if doc.docstatus != 0 or doc.get("ug_approval_status") not in SENDABLE:
		frappe.throw(_("{0} is already {1}.").format(doc.name, _(doc.get("ug_approval_status") or doc.status)))
	if not doc.items:
		frappe.throw(_("Add the items first."))
	pm = site_pm(doc)
	to_pm = bool(pm) and frappe.session.user != pm  # 2026-12-30: survey person / team - the PM checks it first
	doc.ug_approval_status, doc.ug_sent_by = (PM_REVIEW if to_pm else PENDING), frappe.session.user
	doc.ug_pm_checked_by = None if to_pm else (frappe.session.user if pm else None)  # 2026-12-30: the PM sent it himself
	doc.ug_approved_by = doc.ug_approved_on = doc.ug_approval_remarks = None
	doc.flags.ug_mr_step = True
	doc.save()
	from underground.alerts import notify, site_label

	if to_pm:  # 2026-12-30: bell to the site's PM
		notify([pm], _("Material Request {0} for {1} from {2}: check it and send it to the material team").format(
			doc.name, site_label(doc.ug_site), frappe.utils.get_fullname(frappe.session.user))[:140], doc)
	else:
		notify(approvers(), _("Material Request {0} for {1} waiting for your approval").format(doc.name, site_label(doc.ug_site)), doc)
	return doc.ug_approval_status


def _pm_step(name):
	"""2026-12-30: a request with the PM, checked for the PM's step."""
	doc = frappe.get_doc("Material Request", name)
	if doc.docstatus != 0 or doc.get("ug_approval_status") != PM_REVIEW:
		frappe.throw(_("{0} is not with the PM.").format(doc.name))
	if not is_site_pm(doc):
		frappe.throw(_("Only the site's PM can do this."), frappe.PermissionError)
	return doc


@frappe.whitelist(methods=["POST"])
def forward(name):
	"""2026-12-30: the PM (after any change) sends the request on to the material team."""
	doc = _pm_step(name)
	doc.ug_approval_status, doc.ug_pm_checked_by = PENDING, frappe.session.user
	doc.flags.ug_mr_step = True
	doc.flags.ignore_permissions = True  # 2026-12-30: the PM step is checked above
	doc.save()
	from underground.alerts import notify, site_label

	notify(approvers(), _("Material Request {0} for {1} waiting for your approval").format(doc.name, site_label(doc.ug_site)), doc)
	notify([doc.ug_sent_by], _("Material Request {0} for {1} sent to the material team by the PM").format(
		doc.name, site_label(doc.ug_site))[:140], doc)  # 2026-12-30: the requester knows it moved on
	return doc.ug_approval_status


@frappe.whitelist(methods=["POST"])
def send_back(name, reason=None):
	"""2026-12-30: the PM sends it back to the requester with the reason (Rejected - corrected and sent again)."""
	if not (reason or "").strip():
		frappe.throw(_("Give the reason for sending it back."))
	doc = _pm_step(name)
	doc.update({"ug_approval_status": REJECTED, "ug_approved_by": frappe.session.user, "ug_approved_on": now_datetime(),
	            "ug_approval_remarks": reason.strip()})
	doc.flags.ug_mr_step = True
	doc.flags.ignore_permissions = True  # 2026-12-30: the PM step is checked above
	doc.save()
	from underground.alerts import notify, site_label

	notify([doc.ug_sent_by or doc.owner], _("Material Request {0} for {1} sent back by the PM: {2}").format(
		doc.name, site_label(doc.ug_site), reason.strip())[:140], doc)
	return doc.ug_approval_status


def _decide(name, status, reason=None):
	"""2026-12-16: the material team's decision (UG Settings -> Approve Material Request)."""
	if not can(APPROVE_KEY):
		frappe.throw(_("You cannot approve Material Requests."), frappe.PermissionError)
	doc = frappe.get_doc("Material Request", name)
	doc.check_permission("read")
	if doc.docstatus != 0 or doc.get("ug_approval_status") != PENDING:
		frappe.throw(_("{0} is not waiting for approval.").format(doc.name))
	doc.update({"ug_approval_status": status, "ug_approved_by": frappe.session.user, "ug_approved_on": now_datetime(),
	            "ug_approval_remarks": reason})
	doc.flags.ug_mr_step = True
	doc.flags.ignore_permissions = True  # 2026-12-16: the approver may only read the request; the step is checked above
	doc.submit() if status == APPROVED else doc.save()
	from underground.approvals import log_decision

	log_decision(doc.doctype, doc.name, status, _("Material Request"), reason)
	if status == APPROVED:
		on_submit_alert(doc)
	else:
		from underground.alerts import notify, site_label

		notify([doc.get("ug_sent_by") or doc.owner], _("Material Request {0} for {1} rejected: {2}").format(
			doc.name, site_label(doc.ug_site), reason)[:140], doc)
	return doc.ug_approval_status


@frappe.whitelist(methods=["POST"])
def approve(name):
	"""2026-12-16: approve = submit; the Outward then sends the material."""
	return _decide(name, APPROVED)


@frappe.whitelist(methods=["POST"])
def reject(name, reason=None):
	"""2026-12-16: back to the requester with the reason; they correct it and send it again."""
	if not (reason or "").strip():
		frappe.throw(_("Give the reason for rejecting."))
	return _decide(name, REJECTED, reason.strip())


def app_work(user=None):
	"""2026-12-16: the app's My Work - requests to approve (material team) and the user's own to send / correct."""
	out = {"approve": [], "send": [], "review": []}  # 2026-12-30: + review - requests with the PM
	if not frappe.db.exists("DocType", "Material Request") or not frappe.get_meta("Material Request").has_field("ug_approval_status"):
		return out
	fields = ["name", "ug_site", "transaction_date", "schedule_date", "owner", "creation", "ug_sent_by", "ug_approval_status",
	          "ug_approval_remarks", "set_from_warehouse"]

	def rows(filters):
		out_rows = frappe.get_list("Material Request", filters=filters, fields=fields, order_by="modified asc",
		                           limit_page_length=100, ignore_permissions=False)
		for r in out_rows:
			r.node_id = frappe.db.get_value("UG Site", r.ug_site, "node_id") if r.ug_site else None
			r.lines = frappe.get_all("Material Request Item", filters={"parent": r.name}, fields=["item_code", "qty", "uom"],
			                         order_by="idx asc")
		return out_rows

	if can(APPROVE_KEY, user):
		out["approve"] = rows({"docstatus": 0, "ug_site": ["is", "set"], "ug_approval_status": PENDING})
	if frappe.has_permission("Material Request", "write"):
		# 2026-12-16: on the user's own sites (a system-made draft belongs to whoever saved the site)
		sites = frappe.get_list("UG Site", pluck="name", limit_page_length=0)
		if sites:
			out["send"] = rows({"docstatus": 0, "ug_site": ["in", sites],
			                    "ug_approval_status": ["not in", [PENDING, APPROVED, PM_REVIEW]]})  # 2026-12-30: not those with the PM
	pm_sites = frappe.get_all("UG Site", filters={"pm_user": user or frappe.session.user}, pluck="name")  # 2026-12-30
	if pm_sites:
		out["review"] = rows({"docstatus": 0, "ug_site": ["in", pm_sites], "ug_approval_status": PM_REVIEW})
	return out
