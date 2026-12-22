# Last edited: 2026-12-22
"""2026-12-22: user - a site whose survey lists ROW authorities needs ROW: ROW Required set to Yes on the sites made
before the rule (new saves set it themselves, ug_site.py sync_row_authorities)."""

import frappe


def execute():
	sites = frappe.db.sql(  # 2026-12-22: sites with survey authorities and ROW Required not Yes
		"""select distinct s.name from `tabUG Site` s
		join `tabUG Survey Authority` a on a.parent = s.name and a.parenttype = 'UG Site' and a.parentfield = 'survey_authorities'
		where ifnull(s.row_required, '') != 'Yes'""", pluck=True) if frappe.db.table_exists("UG Survey Authority") else []
	for name in sites:  # 2026-12-22: set without running the site's gates
		frappe.db.set_value("UG Site", name, "row_required", "Yes", update_modified=False)
