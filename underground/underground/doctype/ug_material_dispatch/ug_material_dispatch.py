# Last edited: 2026-11-23
# Copyright (c) 2026, huda and contributors
"""UG Material Dispatch — material sent from the warehouse to a vendor / team or site, split by site.
A fibre cable drum is dispatched with its Cable ID and start / end meter readings."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from underground.inventory import KM_UOMS, check_warehouse_stock
from underground.underground.doctype.ug_material_order.ug_material_order import (
	refresh_item_sites,
	validate_sites_have_vlc,
)


class UGMaterialDispatch(Document):
	def validate(self):
		validate_sites_have_vlc(self.items)
		if self.dispatch_to_type == "Vendor / Team" and not self.dispatch_to_vendor:
			frappe.throw(_("Select the Vendor / Team the material is dispatched to."))
		from underground.underground.doctype.ug_material_request.ug_material_request import open_request_for

		self.set_challan()
		for row in self.items:
			if self.ug_site and not row.ug_site:
				row.ug_site = self.ug_site
			row.cable_id = (row.cable_id or "").strip() or None
			if flt(row.end_reading):
				# Meter readings are metres; a cable kept in km is dispatched in km.
				metres = abs(flt(row.end_reading) - flt(row.start_reading))
				uom = (row.uom or frappe.db.get_value("UG Material Item", row.item, "uom") or "").strip().lower()
				row.qty = flt(metres / 1000, 3) if uom in KM_UOMS else metres
			if (flt(row.start_reading) or flt(row.end_reading)) and not row.cable_id:
				frappe.throw(_("Row {0}: enter the Cable ID / Drum No for the cable readings.").format(row.idx))
			if flt(row.qty) <= 0:
				frappe.throw(_("Row {0}: qty must be more than 0.").format(row.idx))
			if not row.material_request and row.ug_site and row.item:
				row.material_request = open_request_for(row.ug_site, row.item)
		self.check_stock()

	def set_challan(self):
		"""Outward challan: its number is the record's; the status decides whether stock goes out."""
		self.challan_no = self.challan_no or self.name
		if not self.dispatch_status:
			self.dispatch_status = "Dispatched" if self.dispatched else "Pending"
		self.dispatched = int(self.dispatch_status in ("Dispatched", "Delivered"))
		groups = {frappe.db.get_value("UG Material Item", row.item, "item_group") for row in self.items if row.item}
		if not self.material_category and groups:
			self.material_category = groups.pop() if len(groups) == 1 else "Mixed"
		if self.dispatch_to_vendor and not self.contractor_number:
			self.contractor_number = frappe.db.get_value("UG Vendor", self.dispatch_to_vendor, "contact_no")

	def check_stock(self):
		"""A dispatch cannot send out more than the From Warehouse holds (see underground.inventory)."""
		if not self.dispatched:
			return
		if not self.warehouse:
			frappe.throw(_("Select the From Warehouse, so the stock goes out of it."))
		needed = {}
		for row in self.items:
			needed[(self.warehouse, row.item)] = needed.get((self.warehouse, row.item), 0) + flt(row.qty)
		check_warehouse_stock(needed, None if self.is_new() else ("UG Material Dispatch", self.name))

	def linked_requests(self):
		requests = {row.material_request for row in self.items}
		before = self.get_doc_before_save()
		if before:
			requests |= {row.material_request for row in before.items}
		return requests

	def on_update(self):
		from underground.underground.doctype.ug_material_request.ug_material_request import update_dispatch_status

		refresh_item_sites(self)
		update_dispatch_status(self.linked_requests())

	def after_delete(self):
		from underground.underground.doctype.ug_material_request.ug_material_request import update_dispatch_status

		refresh_item_sites(self)
		update_dispatch_status({row.material_request for row in self.items})


@frappe.whitelist()
def items_for_site(site, warehouse=None):
	"""2026-11-23: rows for a challan to one site, filled when the site / warehouse is picked:
	- what is still to send on the site's open requests (Requested / Ordered), linked to the request;
	- with a warehouse: every other item lying in that warehouse, with all its stock.
	With a warehouse, no item gets more than its stock there."""
	from underground.inventory import movements
	from underground.underground.doctype.ug_material_request.ug_material_request import dispatched_against

	frappe.has_permission("UG Site", "read", site, throw=True)
	stock = {}
	if warehouse:
		for r in movements():
			if r.warehouse == warehouse:
				stock[r.item] = stock.get(r.item, 0) + r.qty_in - r.qty_out
	requests = frappe.get_all("UG Material Request", {"ug_site": site, "status": ["in", ["Requested", "Ordered"]]},
	                          pluck="name", order_by="creation asc")
	sent = dispatched_against(requests)
	rows = []
	for request in requests:
		for line in frappe.get_all("UG Material Request Item", {"parent": request, "parenttype": "UG Material Request"},
		                           ["item", "net_qty"], order_by="idx asc"):
			left = flt(line.net_qty) - flt(sent.get((request, line.item)))
			if left > 0:
				rows.append({"item": line.item, "qty": left, "material_request": request})
	if warehouse:
		left_in_stock = {item: max(flt(qty), 0) for item, qty in stock.items()}
		for row in rows:
			row["qty"] = min(row["qty"], left_in_stock.get(row["item"], 0))
			left_in_stock[row["item"]] = left_in_stock.get(row["item"], 0) - row["qty"]
		asked = {row["item"] for row in rows}
		for item, qty in sorted(stock.items()):
			if item not in asked and flt(qty, 3) > 0:
				rows.append({"item": item, "qty": flt(qty, 3)})
	uoms = dict(frappe.get_all("UG Material Item", fields=["name", "uom"], as_list=True))
	return [dict(row, qty=flt(row["qty"], 3), ug_site=site, uom=uoms.get(row["item"]))
	        for row in rows if flt(row["qty"], 3) > 0]
