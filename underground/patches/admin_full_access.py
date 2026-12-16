# Last edited: 2026-12-16  (new: the Admin designation gets the ERPNext / HR manager roles - full access)
"""2026-12-16: user's rule - "admin should have full access of everything". The UG Designation that carries UG Admin
gets the ERPNext / Frappe HR manager roles too (starting values - kept in the UG Designation master, changed there
later), every UG Admin login gets them now, and UG Admin is added to UG Settings -> Told When Leave Is Approved."""

import frappe

ADMIN_ROLE = "UG Admin"  # 2026-12-16: the app's admin role
# 2026-12-16: starting list - full access to stock, accounts, HR, projects, selling, buying, items and set-up
EXTRA = ("System Manager", "Stock Manager", "Stock User", "Accounts Manager", "Accounts User", "HR Manager", "HR User",
         "Projects Manager", "Sales Manager", "Purchase Manager", "Item Manager",
         "Sales Master Manager", "Purchase Master Manager")  # 2026-12-16: + Customer / Supplier masters


def execute():
	roles = [r for r in EXTRA if frappe.db.exists("Role", r)]  # 2026-12-16: only roles this site has (ERPNext / HR installed)
	# 2026-12-16: the designation(s) whose roles include UG Admin get the extra roles
	for des in frappe.get_all("UG Designation Role", filters={"parenttype": "UG Designation", "role": ADMIN_ROLE}, pluck="parent"):
		doc = frappe.get_doc("UG Designation", des)
		table = next(f.fieldname for f in doc.meta.fields if f.fieldtype in ("Table", "Table MultiSelect")
		             and f.options == "UG Designation Role")
		have = {r.role for r in doc.get(table)}
		for role in roles:
			if role not in have:
				doc.append(table, {"role": role})
		doc.flags.ignore_permissions = True
		doc.save()
	# 2026-12-16: every UG Admin login gets them now (Administrator has everything already)
	for user in frappe.get_all("Has Role", filters={"role": ADMIN_ROLE, "parenttype": "User"}, pluck="parent", distinct=True):
		if user == "Administrator" or not frappe.db.get_value("User", user, "enabled"):
			continue
		u = frappe.get_doc("User", user)
		missing = [r for r in roles if r not in {x.role for x in u.roles}]
		if missing:
			u.flags.ignore_permissions = True
			u.add_roles(*missing)
	# 2026-12-16: UG Admin is told when a leave is approved too (UG Settings -> Told When Leave Is Approved)
	meta = frappe.get_meta("UG Settings")
	if meta.has_field("roles_leave_hr") and not frappe.db.exists(
			"UG Role Item", {"parent": "UG Settings", "parentfield": "roles_leave_hr", "role": ADMIN_ROLE}):
		idx = frappe.db.count("UG Role Item", {"parent": "UG Settings", "parentfield": "roles_leave_hr"}) + 1
		frappe.get_doc({"doctype": "UG Role Item", "parent": "UG Settings", "parenttype": "UG Settings",
		                "parentfield": "roles_leave_hr", "idx": idx, "role": ADMIN_ROLE}).db_insert()
