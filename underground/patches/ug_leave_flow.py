# Last edited: 2026-12-14  (new: leave flow settings - approver = the COO, HR told, rejection reason field)
"""2026-12-14: user's ask - leaves go to the COO, once approved they go straight to HR (no second approval).
Starting values only; changed later in UG Settings > Attendance and Leave."""

import frappe


def execute():
	frappe.reload_doc("underground", "doctype", "ug_settings")  # 2026-12-14: new Leave section
	if "hrms" not in frappe.get_installed_apps():  # 2026-12-14: no Frappe HR on this site - nothing to set
		return
	s = frappe.get_single("UG Settings")
	if not s.leave_approver and frappe.db.exists("DocType", "UG Employee"):  # 2026-12-31: only while it exists; 2026-12-14: the login of the active COO (from the UG Employee master)
		s.leave_approver = frappe.db.get_value("UG Employee", {"designation": "COO", "is_active": 1, "user": ["is", "set"]}, "user")
	if not s.roles_leave_hr:  # 2026-12-14: HR gets the approved leaves
		s.append("roles_leave_hr", {"role": "HR Manager"})
	s.hr_company = s.hr_company or frappe.defaults.get_global_default("company")
	s.save(ignore_permissions=True)
	if s.leave_approver:  # 2026-12-14: Frappe HR lets a Leave Approver see the leaves sent to him
		u = frappe.get_doc("User", s.leave_approver)
		u.flags.ignore_permissions = True
		u.add_roles("Leave Approver")
	# 2026-12-14: HR designation logins get HR Manager (they receive the approved leaves)
	if frappe.db.exists("UG Designation", "HR"):
		d = frappe.get_doc("UG Designation", "HR")
		if "HR Manager" not in [r.role for r in d.roles]:
			d.append("roles", {"role": "HR Manager"})
			d.save(ignore_permissions=True)
	# 2026-12-14: reason shown to the employee when the COO rejects
	if not frappe.db.exists("Custom Field", {"dt": "Leave Application", "fieldname": "custom_rejection_reason"}):
		frappe.get_doc({"doctype": "Custom Field", "dt": "Leave Application", "fieldname": "custom_rejection_reason",
		                "label": "Rejection Reason", "fieldtype": "Small Text", "insert_after": "status", "read_only": 1,
		                "depends_on": "eval:doc.status=='Rejected'"}).insert(ignore_permissions=True)
	# 2026-12-14: every existing employee's leave goes to the approver
	for e in frappe.get_all("Employee", filters={"status": "Active"}, fields=["name", "user_id"]):
		if e.user_id != s.leave_approver:
			frappe.db.set_value("Employee", e.name, "leave_approver", s.leave_approver)
