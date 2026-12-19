# Last edited: 2026-12-03
# Copyright (c) 2026, huda and contributors
"""2026-12-03: UG Employee designations follow the role sheet - old names renamed, and employees with a login and no
real designation ("Other" / empty) get the one of the login's UG role."""

import frappe

from underground.underground.doctype.ug_employee.ug_employee import designation_for

RENAMES = {"Back Office": "MIS", "ROW": "ROW / ATC", "ATC Manager": "ROW / ATC"}


def execute():
	for old, new in RENAMES.items():
		frappe.db.set_value("UG Employee", {"designation": old}, "designation", new, update_modified=False)
	for e in frappe.get_all("UG Employee", filters={"user": ["is", "set"]}, fields=["name", "user", "designation"]):
		if e.designation in (None, "", "Other"):
			new = designation_for(e.user)
			if new:
				frappe.db.set_value("UG Employee", e.name, "designation", new, update_modified=False)
