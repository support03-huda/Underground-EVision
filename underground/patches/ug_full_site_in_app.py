# Last edited: 2026-12-14  (new: which designations open the full site in the app)
"""2026-12-14: user's ask - the COO (and others who do not need the app) go to the Frappe site page; the app shows the
full site only to the designations the role file marks "mobile app required". Starting values; edited in UG Designation."""

import frappe

START = ["Project Manager", "Survey", "Supervisor", "Execution SPOC", "ROW & ATC Manager", "ROW / ATC"]  # 2026-12-14


def execute():
	frappe.reload_doc("underground", "doctype", "ug_designation")  # 2026-12-14: new field
	for name in START:
		if frappe.db.exists("UG Designation", name):
			frappe.db.set_value("UG Designation", name, "full_site_in_app", 1, update_modified=False)
