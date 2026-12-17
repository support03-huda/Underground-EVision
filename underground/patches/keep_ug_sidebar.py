# Last edited: 2026-12-17  (new: switch on "Keep Underground Side Menu on ERPNext Pages" and "Full Screen UG Pages")
"""2026-12-17: user - ERPNext pages (stock, material ...) opened from UG must keep the Underground side menu. Starting value
of the UG Settings switch (changed there later, never in code)."""

import frappe


def execute():
	frappe.reload_doc("underground", "doctype", "ug_settings")  # 2026-12-17: new field
	frappe.db.set_single_value("UG Settings", "keep_ug_sidebar", 1)  # 2026-12-17: on
	frappe.db.set_single_value("UG Settings", "ug_full_width", 1)  # 2026-12-17: user - "use full screen"
	if not frappe.db.get_single_value("UG Settings", "theme_font_scale"):  # 2026-12-17: user - "fonts a little bigger"
		frappe.db.set_single_value("UG Settings", "theme_font_scale", 110)
