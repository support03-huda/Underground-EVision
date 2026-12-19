# Last edited: 2026-12-14  (new: UG Employee -> Employee - one employee master)
"""2026-12-14: user's ask - the Employee (HR) is the only employee master. Adds UG Designation + Zone to the Employee,
finds (or makes) the Employee of every UG Employee (by login, else by name), copies designation / zone, and moves
every Project Manager / Supervisor / Execution SPOC value on the UG records to the Employee's ID.
Runs only where the Employee doctype exists (ERPNext); elsewhere nothing changes."""

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

# 2026-12-14: (doctype, field) that held a UG Employee
LINKS = [("UG Site", "project_manager"), ("UG Site", "supervisor"), ("UG Site", "execution_spoc"),
         ("Airtel PO", "project_manager"), ("UG Invoice", "project_manager"), ("UG Material Request", "project_manager"),
         ("UG Vendor Commercial", "project_manager"), ("UG Vendor Payment", "project_manager"),
         ("Warehouse", "ug_project_manager")]


def execute():
	if not frappe.db.exists("DocType", "Employee"):  # 2026-12-14: no ERPNext - keep UG Employee as it is
		return
	create_custom_fields({"Employee": [  # 2026-12-14: what UG Employee had and Employee has not
		{"fieldname": "ug_designation", "fieldtype": "Link", "options": "UG Designation", "label": "UG Designation",
		 "insert_after": "designation", "in_standard_filter": 1},
		{"fieldname": "ug_zone", "fieldtype": "Link", "options": "UG Zone", "label": "UG Zone", "insert_after": "ug_designation"},
	]}, update=True)
	# 2026-12-14: links to an Employee show its name, not the ID
	frappe.make_property_setter({"doctype": "Employee", "doctype_or_field": "DocType", "property": "show_title_field_in_link",
	                             "value": "1", "property_type": "Check"}, validate_fields_for_doctype=False)
	# 2026-12-14: UG roles may pick / see an Employee in a link (select only - no address, PAN etc.)
	from frappe.permissions import add_permission

	roles = set(frappe.get_all("UG Designation Role", pluck="role")) | set(frappe.get_all("Role", filters={"name": ["like", "UG %"]}, pluck="name"))
	for role in sorted(roles):
		if not frappe.db.exists("Custom DocPerm", {"parent": "Employee", "role": role, "permlevel": 0}):
			add_permission("Employee", role, 0, "select")
			# 2026-12-14: add_permission also ticks Read - take it off (select = pick in a link, no personal details)
			frappe.db.set_value("Custom DocPerm", {"parent": "Employee", "role": role, "permlevel": 0}, "read", 0)
	# 2026-12-14: UG Admin made UG Employees before - now makes / edits Employees (with HR)
	frappe.db.set_value("Custom DocPerm", {"parent": "Employee", "role": "UG Admin", "permlevel": 0},
	                    {"read": 1, "write": 1, "create": 1, "select": 1})
	frappe.clear_cache(doctype="Employee")
	if not frappe.db.exists("DocType", "UG Employee"):
		return
	company = frappe.db.get_single_value("UG Settings", "hr_company") or frappe.defaults.get_global_default("company")
	moved = {}
	for u in frappe.get_all("UG Employee", fields=["name", "employee_name", "user", "designation", "zone", "mobile_no", "email", "is_active"]):
		emp = (u.user and frappe.db.get_value("Employee", {"user_id": u.user})) \
			or frappe.db.get_value("Employee", {"employee_name": u.employee_name})
		if not emp:  # 2026-12-14: an employee only in UG (no HR record yet) - made with what UG had
			first, _sp, last = (u.employee_name or u.name).partition(" ")
			doc = frappe.get_doc({"doctype": "Employee", "first_name": first, "last_name": last, "company": company,
			                      "status": "Active" if u.is_active else "Inactive", "date_of_joining": frappe.utils.nowdate(),
			                      "user_id": u.user if u.user and not frappe.db.exists("Employee", {"user_id": u.user}) else None,
			                      "cell_number": u.mobile_no, "company_email": u.email})
			doc.flags.ignore_mandatory = True
			doc.insert(ignore_permissions=True)
			emp = doc.name
		frappe.db.set_value("Employee", emp, {"ug_designation": u.designation, "ug_zone": u.zone}, update_modified=False)
		moved[u.name] = emp
	for dt, field in LINKS:  # 2026-12-14: same record, now pointing to the Employee
		if not frappe.db.exists("DocType", dt) or not frappe.get_meta(dt).has_field(field):
			continue
		for old, new in moved.items():
			frappe.db.sql(f"update `tab{dt}` set `{field}`=%s where `{field}`=%s", (new, old))
	# 2026-12-14: PM / supervisor logins on the sites from the Employee
	frappe.db.sql("""update `tabUG Site` s join `tabEmployee` e on e.name = s.project_manager set s.pm_user = e.user_id
		where ifnull(e.user_id, '') != ''""")
	frappe.db.sql("""update `tabUG Site` s join `tabEmployee` e on e.name = s.supervisor set s.supervisor_user = e.user_id
		where ifnull(e.user_id, '') != ''""")
