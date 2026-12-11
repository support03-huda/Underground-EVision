# Last edited: 2026-12-11  (new)
# Copyright (c) 2026, huda and contributors
"""2026-12-11: user's ask - only the two stores as warehouses (underground.erp_stock.remove_extra_warehouses)."""

import frappe


def execute():
	if "erpnext" not in frappe.get_installed_apps():
		return
	from underground.erp_stock import remove_extra_warehouses

	print(remove_extra_warehouses())
