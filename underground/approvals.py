# Last edited: 2026-12-03
# Copyright (c) 2026, huda and contributors
"""2026-12-03: "Pending for my approval" on the Underground home page (Custom HTML Block "UG Pending Approvals").

One line per kind of work waiting for the logged-in user, with how many and a link to the list (already filtered).
Each line is shown only to the roles that act on it (UG Settings -> Who Can Do What, or the same role checks the
buttons use), and counts go through frappe.get_list, so a PM counts only the PM's own sites."""

import frappe
from frappe import _

from underground.utils import can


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
	for field, status in (("pm_user", "pm_approval_status"), ("supervisor_user", "sup_approval_status"),
	                      ("vendor_user", "vendor_approval_status")):
		own += frappe.db.count("UG Site", {field: user, status: "Pending"})
	if own:
		rows.append({"label": _("Sites assigned to you - Accept or Reject (Assignments board below)"), "count": own,
		             "board": 1})
	if {COO_ROLE} & roles or admin:
		add(_("Project Manager allocations waiting for the COO"), "UG Site", [["pm_approval_status", "=", "With COO"]])
	if DEPLOY_APPROVERS & roles:
		add(_("Deployment plans waiting for the COO"), "UG Site", [["deployment_plan_status", "=", "Pending COO"]])
	if can("roles_survey_approve"):
		add(_("Surveys to approve"), "UG Site", [["survey_approval_status", "=", "Pending"]])
	if can("roles_dpr_approve"):
		add(_("Daily Progress to approve"), "UG Daily Progress", [["approval_status", "=", "Pending"]])
	if {"UG Execution Team", "UG Project Manager"} & roles:
		add(_("Daily Progress sent back for correction"), "UG Daily Progress",
		    [["approval_status", "in", ["Needs Correction", "Rejected"]], ["owner", "=", user]])
	if {"UG Project Manager", "UG Execution Team"} & roles or admin:
		if frappe.db.exists("DocType", "Material Request") and frappe.get_meta("Material Request").has_field("ug_site"):
			sites = frappe.get_list("UG Site", pluck="name", limit_page_length=0)
			if sites:
				add(_("Material Requests to check and submit"), "Material Request",
				    [["docstatus", "=", 0], ["ug_site", "in", sites]], [["docstatus", "=", 0]])
	if {"UG FF1 ATC"} & roles or admin:
		add(_("Punch points to verify"), "UG Punch Point", [["status", "=", "Closed"], ["verification_status", "=", "Pending Verification"]])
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
	return rows
