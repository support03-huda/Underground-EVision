# Last edited: 2026-12-19  (new: Sub-tab Colour starts as the dashboard's violet)
"""2026-12-19: user - "use a different colour for the sub-tabs". UG Settings -> Sub-tab Colour is filled from the dashboard's own
Violet colour (UG Settings), so the sub-tabs differ from the brand blue; it is changed in UG Settings (never in code)."""

import frappe


def execute():
	frappe.reload_doc("underground", "doctype", "ug_settings")  # 2026-12-19: new field theme_subtab
	if frappe.db.get_single_value("UG Settings", "theme_subtab"):  # 2026-12-19: already chosen - keep it
		return
	colour = frappe.db.get_single_value("UG Settings", "theme_violet")  # 2026-12-19: the dashboard's violet
	if colour:  # 2026-12-19: empty violet - the sub-tabs follow the brand colour
		frappe.db.set_single_value("UG Settings", "theme_subtab", colour)  # 2026-12-19: Sub-tab Colour
