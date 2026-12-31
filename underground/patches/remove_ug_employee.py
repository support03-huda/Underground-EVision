# Last edited: 2026-12-31  (new: UG Employee master removed)
"""2026-12-31: user - "no need of employee master UG Employee, we will refer for dropdowns from HR employees". Its people were
moved to the HR Employee by ug_employee_to_employee (runs before this one), and no field links to it any more."""

import frappe  # 2026-12-31: framework


def execute():
	"""2026-12-31: the doctype, its saved list filters and its table go."""
	frappe.delete_doc("DocType", "UG Employee", force=True, ignore_permissions=True, ignore_missing=True)  # 2026-12-31: the master
	frappe.db.delete("List Filter", {"reference_doctype": "UG Employee"})  # 2026-12-31: saved filters of its list
	frappe.db.sql_ddl("drop table if exists `tabUG Employee`")  # 2026-12-31: its rows
