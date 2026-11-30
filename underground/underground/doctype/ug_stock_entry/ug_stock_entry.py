# Last edited: 2026-11-19
# Copyright (c) 2026, huda and contributors
"""UG Stock Entry — material moves that are not an order receipt or a dispatch:
Opening Stock, Return to Warehouse (from a site / vendor), Warehouse Transfer, Site Consumption
(duct and other items; cable is counted from the meter readings on the site), Damage / Scrap and
Stock Adjustment (+ / - qty). The balances are in underground.inventory and the Material Inventory report."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from underground.inventory import check_warehouse_stock, entry_effects, warehouse_balance
from underground.underground.doctype.ug_site.ug_site import refresh_site

NEEDS_SITE = ("Return to Warehouse", "Site Consumption")


class UGStockEntry(Document):
	def validate(self):
		self.check_fields()
		needed = {}
		for row in self.items:
			row.cable_id = (row.cable_id or "").strip() or None
			for loc, qty in entry_effects(self.entry_type, self.from_warehouse, self.to_warehouse, row.ug_site, row.qty):
				if loc.get("warehouse") and qty < 0:
					key = (loc["warehouse"], row.item)
					needed[key] = needed.get(key, 0) - qty
		exclude = ("UG Stock Entry", self.name) if not self.is_new() else None
		check_warehouse_stock(needed, exclude)
		source = self.from_warehouse or self.to_warehouse
		for row in self.items:
			row.available_qty = flt(warehouse_balance(source, row.item, exclude), 3) if source else 0

	def check_fields(self):
		t = self.entry_type
		if t != "Warehouse Transfer":
			self.from_warehouse = self.from_warehouse if t == "Damage / Scrap" else None
		if t in ("Site Consumption", "Damage / Scrap"):
			self.to_warehouse = None
		if t == "Warehouse Transfer" and self.from_warehouse == self.to_warehouse:
			frappe.throw(_("From and To Warehouse must be different."))
		for row in self.items:
			if t == "Stock Adjustment":
				if not flt(row.qty):
					frappe.throw(_("Row {0}: enter the qty (+ to add, - to reduce).").format(row.idx))
			elif flt(row.qty) <= 0:
				frappe.throw(_("Row {0}: qty must be more than 0.").format(row.idx))
			if t in NEEDS_SITE and not row.ug_site:
				frappe.throw(_("Row {0}: select the UG Site.").format(row.idx))
			if t == "Site Consumption" and frappe.db.get_value("UG Material Item", row.item, "item_group") == "Cable":
				frappe.throw(_("Row {0}: cable used at a site is entered as meter readings in the UG Site's Cable Laid table, "
				               "not as Site Consumption.").format(row.idx))
			if t == "Damage / Scrap" and not self.from_warehouse and not row.ug_site:
				frappe.throw(_("Row {0}: select the From Warehouse or the UG Site where it was damaged.").format(row.idx))
			if t in ("Opening Stock", "Warehouse Transfer", "Stock Adjustment"):
				row.ug_site = None

	def on_update(self):
		self.refresh_sites()

	def after_delete(self):
		self.refresh_sites()

	def refresh_sites(self):
		sites = {row.ug_site for row in self.items}
		previous = self.get_doc_before_save()
		if previous:
			sites |= {row.ug_site for row in previous.items}
		for site in sites - {None, ""}:
			refresh_site(site)
