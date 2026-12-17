# Last edited: 2026-12-16  (new: Verify Punch Point roles seeded; site Material tabs take their submitted reco's figures)
"""2026-12-16: user - punch points are verified by the PM and the FF1 team; the site's Material tab shows the reco's
consumed / wastage / recover for duct and fibre alike."""

import frappe

KEY = "roles_punch_point_verify"  # 2026-12-16: UG Settings -> Verify Punch Point


def execute():
	frappe.reload_doc("underground", "doctype", "ug_settings")  # 2026-12-16: new roles list
	frappe.reload_doc("underground", "doctype", "ug_site_material")  # 2026-12-16: wastage / recover columns
	from underground.utils import ROLE_DEFAULTS  # 2026-12-16: starting values, changed later in UG Settings

	if not frappe.db.exists("UG Role Item", {"parent": "UG Settings", "parentfield": KEY}):  # 2026-12-16: seed once
		for idx, role in enumerate(ROLE_DEFAULTS[KEY], 1):
			if frappe.db.exists("Role", role):  # 2026-12-16: only roles this site has
				frappe.get_doc({"doctype": "UG Role Item", "parent": "UG Settings", "parenttype": "UG Settings",
				                "parentfield": KEY, "idx": idx, "role": role}).db_insert()
	from underground.erp_stock import refresh_site  # 2026-12-16: Material tab rollup

	for site in set(frappe.get_all("UG Material Reco", filters={"docstatus": 1}, pluck="ug_site")):  # 2026-12-16
		if site:
			refresh_site(site)
