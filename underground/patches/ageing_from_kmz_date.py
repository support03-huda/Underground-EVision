# Last edited: 2026-12-28  (new: site ageing worked out again - Day 0 is the KMZ Received Date)
# Copyright (c) 2026, huda and contributors
"""2026-12-28: user - "the site ageing should start from the KMZ receive date": work the ageing out again for every site."""

import frappe


def execute():
	for name in frappe.get_all("UG Site", pluck="name"):  # 2026-12-28: every site
		doc = frappe.get_doc("UG Site", name)
		doc.set_ageing()  # 2026-12-28: Day 0 = KMZ Received Date
		for field in ("site_ageing", "kmz_ageing", "kmz_overdue"):  # 2026-12-28: only the ageing fields, no full save
			doc.db_set(field, doc.get(field), update_modified=False)
