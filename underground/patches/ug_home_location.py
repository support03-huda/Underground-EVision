# Last edited: 2026-12-14  (new: home location approval by the COO)
"""2026-12-14: user's ask - "Anil will approve the home location": the approver in UG Settings starts as the leave
approver (the COO); a rejection reason field on Employee Home Location for the employee to read."""

import frappe


def execute():
	frappe.reload_doc("underground", "doctype", "ug_settings")  # 2026-12-14: new field
	if not frappe.db.get_single_value("UG Settings", "home_location_approver"):
		frappe.db.set_single_value("UG Settings", "home_location_approver", frappe.db.get_single_value("UG Settings", "leave_approver"))
	if frappe.db.exists("DocType", "Employee Home Location") and not frappe.db.exists(
			"Custom Field", {"dt": "Employee Home Location", "fieldname": "rejection_reason"}):
		frappe.get_doc({"doctype": "Custom Field", "dt": "Employee Home Location", "fieldname": "rejection_reason",
		                "label": "Rejection Reason", "fieldtype": "Small Text", "insert_after": "approved_on", "read_only": 1,
		                "depends_on": "eval:doc.approval_status=='Rejected'"}).insert(ignore_permissions=True)
