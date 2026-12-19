# Last edited: 2026-12-15  (new: turns on UG Settings -> Phone: Compact Form Layout)
"""2026-12-15: user's ask - a better view of the UG forms on a phone. The switch lives in UG Settings (nothing in code);
this only turns it on once, if it was never set."""

import frappe


def execute():
	frappe.reload_doc("underground", "doctype", "ug_settings")  # 2026-12-15: the new phone_layout field
	if not frappe.db.get_single_value("UG Settings", "phone_layout"):  # 2026-12-15: only when still off
		frappe.db.set_single_value("UG Settings", "phone_layout", 1)  # 2026-12-15: compact layout on by default
	frappe.clear_cache()  # 2026-12-15: boot carries the new value
