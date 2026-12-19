# Last edited: 2026-12-19  (new: system-made draft Material Requests that are no longer needed are removed)
"""2026-12-19: user - "why are there two material requests - one Draft and one Transferred?". The system's draft stayed
when a request made by hand covered the site. Each site with such a draft is checked again once: the draft goes when
another request covers it, or when a hand-made request is still open (erp_stock.erp_auto_material_request)."""

import frappe


def execute():
	if not frappe.db.exists("DocType", "Material Request") or not frappe.get_meta("Material Request").has_field("ug_auto_created"):
		return  # 2026-12-19: ERPNext stock not set up
	from underground.erp_stock import drop_auto_draft, erp_auto_material_request

	sites = frappe.get_all("Material Request", filters={"docstatus": 0, "ug_auto_created": 1, "ug_site": ["is", "set"]},
	                       pluck="ug_site", distinct=True)  # 2026-12-19: sites with a system draft
	for site in sites:
		if not frappe.db.exists("UG Site", site):  # 2026-12-19: site gone - its draft goes too
			drop_auto_draft(site)
			continue
		erp_auto_material_request(site)  # 2026-12-19: drops the draft when it is no longer needed
