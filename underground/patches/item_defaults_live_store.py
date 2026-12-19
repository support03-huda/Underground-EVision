# Last edited: 2026-11-28
"""2026-11-28: Item Defaults that still name a deleted warehouse (e.g. "Stores - R", gone after keeping only
Pune and Raigad) broke the ERPNext Sales Invoice made on invoice submit ("Could not find Warehouse").
They now point to Stock Settings -> Default Warehouse (blank when that is not set)."""

import frappe


def execute():
	if not frappe.db.exists("DocType", "Item Default"):
		return
	default = frappe.db.get_single_value("Stock Settings", "default_warehouse")
	if default and not frappe.db.exists("Warehouse", default):
		default = None
	live = set(frappe.get_all("Warehouse", pluck="name"))
	for row in frappe.get_all("Item Default", filters={"default_warehouse": ["is", "set"]}, fields=["name", "default_warehouse"]):
		if row.default_warehouse not in live:
			frappe.db.set_value("Item Default", row.name, "default_warehouse", default, update_modified=False)
	frappe.cache.delete_value("item_defaults")  # 2026-11-28: ERPNext caches item defaults
