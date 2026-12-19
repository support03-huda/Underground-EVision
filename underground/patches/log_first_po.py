# Last edited: 2026-11-05
"""PO History row for the first PO of sites made before PO History logged every PO."""

import frappe


def execute():
	logged = frappe.get_all("UG PO History", filters={"parenttype": "UG Site"}, pluck="parent", distinct=True)
	for name in frappe.get_all("UG Site", filters={"po_number": ("is", "set"), "po_copy": ("is", "set"),
	                                              "name": ("not in", logged or [""])}, pluck="name"):
		site = frappe.get_doc("UG Site", name)
		site.track_po_revision()
		for row in site.po_history:
			row.attached_by = site.owner
			row.db_insert()
