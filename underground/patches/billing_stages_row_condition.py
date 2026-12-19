# Last edited: 2026-11-19
import frappe


def execute():
	"""PO payment terms: "30% on AT signoff and ROW permission" - the ATC Service stage also needs ROW."""
	for name in frappe.get_all("UG Billing Milestone", filters={"parent": "UG Settings", "milestone": "ATC - Service",
	                                                             "condition": ["in", ["", None]]}, pluck="name"):
		frappe.db.set_value("UG Billing Milestone", name, "condition", "ROW Permissions Received")
