# Last edited: 2026-12-30  (new: UG Settings -> BB PO: Add a Route Site switched on)
"""2026-12-30: user - a BB (ring) PO gets one site per node plus the route site (last node to the tapping point). The
switch starts on; it can be turned off in UG Settings."""

import frappe


def execute():
	frappe.reload_doc("underground", "doctype", "ug_settings")
	frappe.db.set_single_value("UG Settings", "bb_route_site", 1)  # 2026-12-30: on
	if not frappe.db.get_single_value("UG Settings", "bb_route_site_prefix"):
		from underground.utils import SETTINGS_DEFAULTS

		frappe.db.set_single_value("UG Settings", "bb_route_site_prefix", SETTINGS_DEFAULTS["bb_route_site_prefix"])
