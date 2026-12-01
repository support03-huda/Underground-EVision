# Last edited: 2026-12-01
# Copyright (c) 2026, huda and contributors
"""2026-12-01: site ageing (Day 0) now counts from the PO Date; work it out again for every site."""

import frappe


def execute():
	for name in frappe.get_all("UG Site", pluck="name"):
		doc = frappe.get_doc("UG Site", name)
		doc.set_ageing()
		for field in ("site_ageing", "kmz_ageing", "kmz_overdue"):
			doc.db_set(field, doc.get(field), update_modified=False)
