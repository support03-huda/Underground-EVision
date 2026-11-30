# Last edited: 2026-11-04
# Copyright (c) 2026, huda and contributors
"""Meeting of 3 Nov 2026: a site's PO number is only its number part ('TNL-FF-Maharashtra/PUR/10012674'
is kept as '10012674'), in the site, its original PO number and its PO History."""

import frappe

from underground.po_reader import short_po_no


def execute():
	for doctype, fields in (("UG Site", ("po_number", "original_po_number")), ("UG PO History", ("po_number",))):
		for row in frappe.get_all(doctype, fields=["name", *fields]):
			values = {f: short_po_no(row[f]) for f in fields if row[f] and short_po_no(row[f]) != row[f]}
			if values:
				frappe.db.set_value(doctype, row.name, values, update_modified=False)
