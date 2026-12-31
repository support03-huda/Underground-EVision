# Last edited: 2026-12-14  (new: fills the UG Designation master)
"""2026-12-14: user's ask - a master for the UG designations with their login roles. Fills it with the designations of
the old fixed list (and the roles the code used to map them to), the ones on the Infratech employee sheet, and two new
roles for staff of the other projects (Gas, Transmission). Values in the master can be changed from then on."""

import frappe

# 2026-12-14: starting values only (designation, [roles]) - the master is edited in UG Designation afterwards
START = [
	("Admin", ["UG Admin"]),
	("COO", ["UG COO"]),
	("CFO", ["UG CFO"]),
	("Management Coordinator", ["UG Management Representative"]),
	("Director", ["UG Group Director"]),
	("Group Director", ["UG Group Director"]),
	("Group Advisor", ["UG Group Advisor"]),
	("Project Manager", ["UG Project Manager"]),
	("Supervisor", ["UG Execution Team"]),
	("Execution SPOC", ["UG Execution Team"]),
	("Survey", ["UG Survey Team"]),
	("ROW & ATC Manager", ["UG FF1 ATC"]),
	("ROW / ATC", ["UG FF1 ATC"]),
	("Material & FTTB", ["UG Material"]),
	("Material", ["UG Material"]),
	("MIS", ["UG MIS"]),
	("Billing & Invoicing", ["UG Billing Invoicing"]),
	("Accounts", ["UG Accounts"]),
	("HR", []),
	("Gas Project COO", ["Gas Project COO"]),
	("Transmission Project", ["Transmission Project"]),
	("Other", []),
]
NEW_ROLES = ["Gas Project COO", "Transmission Project"]  # 2026-12-14: roles for the other projects' staff


def execute():
	for role in NEW_ROLES:  # 2026-12-14: desk login roles of their own
		if not frappe.db.exists("Role", role):
			frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": 1}).insert(ignore_permissions=True)
	for name, roles in START:  # 2026-12-14: one master row each, with its roles
		if frappe.db.exists("UG Designation", name):
			continue
		frappe.get_doc({"doctype": "UG Designation", "designation_name": name, "is_active": 1,
		                "roles": [{"role": r} for r in roles if frappe.db.exists("Role", r)]}).insert(ignore_permissions=True)
	# 2026-12-14: a designation already on an employee but not in the list gets a master row too (no roles)
	if not frappe.db.exists("DocType", "UG Employee"):  # 2026-12-31: UG Employee removed
		return  # 2026-12-31: nothing to do
	for name in frappe.get_all("UG Employee", filters={"designation": ["is", "set"]}, pluck="designation", distinct=True):
		if not frappe.db.exists("UG Designation", name):
			frappe.get_doc({"doctype": "UG Designation", "designation_name": name, "is_active": 1}).insert(ignore_permissions=True)
