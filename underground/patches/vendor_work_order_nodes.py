# Last edited: 2026-12-17  (new: Vendor Work Order with several nodes - the Nodes table and Max Nodes per Work Order)
"""2026-12-17: user - the Vendor Work Order is its own item (not on the UG Site) and covers several nodes of one vendor,
up to UG Settings -> Max Nodes per Work Order (starting value here, changed there later, never in code)."""

import frappe


def execute():
	frappe.reload_doc("underground", "doctype", "ug_vendor_work_order_line")  # 2026-12-17: the node rows
	frappe.reload_doc("underground", "doctype", "ug_vendor_work_order")  # 2026-12-17: Nodes table, Total Length
	frappe.reload_doc("underground", "doctype", "ug_settings")  # 2026-12-17: Max Nodes per Work Order
	from underground.utils import SETTINGS_DEFAULTS

	if not frappe.db.get_single_value("UG Settings", "wo_max_nodes"):  # 2026-12-17: once
		frappe.db.set_single_value("UG Settings", "wo_max_nodes", SETTINGS_DEFAULTS["wo_max_nodes"])
