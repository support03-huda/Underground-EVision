# Last edited: 2026-12-11  (new)
# Copyright (c) 2026, huda and contributors
"""2026-12-11: user's ask - the print view opens after Submit (or Save, for documents that are not submitted). Starting
list for UG Settings -> Open Print View After Save / Submit; changed on the settings screen afterwards."""

import frappe

START = ("Stock Entry", "Material Request", "UG Invoice", "UG Payment Receipt", "UG Vendor Payment")


def execute():
	settings = frappe.get_single("UG Settings")
	if settings.get("print_after_doctypes"):
		return
	for doctype in START:
		if frappe.db.exists("DocType", doctype):
			settings.append("print_after_doctypes", {"doc_type": doctype})
	settings.flags.ignore_mandatory = True
	settings.save(ignore_permissions=True)
