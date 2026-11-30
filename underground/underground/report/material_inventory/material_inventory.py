# Last edited: 2026-11-23
# Copyright (c) 2026, huda and contributors
"""Material Inventory — views of the movements in underground.inventory:
Warehouse Stock (opening / in / out / balance per warehouse and item), Site Stock (dispatched /
returned / consumed / damaged / balance per site and item) and Stock Ledger (every movement with a
running balance), plus Drum Balance (what is left on each cable drum and where it is). Stock views
carry the value at the material's rate."""

import frappe
from frappe import _
from frappe.utils import flt, getdate

from underground.inventory import drum_balance, item_meta, movements
from underground.utils import sees_all_sites

NOT_SET = "(Not set)"


def execute(filters=None):
	f = frappe._dict(filters or {})
	f.view = f.view or "Warehouse Stock"
	frappe.flags.ug_warehouse_zones = None
	f.from_date = getdate(f.from_date) if f.from_date else None
	f.to_date = getdate(f.to_date) if f.to_date else None
	meta = item_meta()
	sites = site_meta(f)
	rows = [r for r in movements(to_date=f.to_date) if keep(r, f, meta, sites)]
	if not sees_all_sites():
		# PM / Supervisor / Vendor: only their own sites, no warehouse figures
		rows = [r for r in rows if not r.warehouse and r.ug_site in sites]
	if f.view == "Site Stock":
		return site_columns(), site_stock(rows, meta, sites)
	if f.view == "Stock Ledger":
		return ledger_columns(), ledger(rows, f, meta, sites)
	if f.view == "Drum Balance":
		data = drum_balance(rows, sites)
		for row in data:
			row.update(item_cols(frappe._dict(item=row["item"]), meta))
		if f.ug_site:
			data = [d for d in data if any(p["type"] == "Site" and p["name"] == f.ug_site for p in d["places"])]
		if f.warehouse:
			data = [d for d in data if any(p["type"] == "Warehouse" and p["name"] == f.warehouse for p in d["places"])]
		return drum_columns(), data
	return warehouse_columns(), warehouse_stock(rows, f, meta)


def site_meta(f):
	filters = {"zone": f.zone} if f.zone else {}
	return {s.name: s for s in frappe.get_list("UG Site", fields=["name", "node_id", "zone"], filters=filters, limit_page_length=0)}


def keep(r, f, meta, sites):
	if f.item and r.item != f.item:
		return False
	if f.item_group and (meta.get(r.item) or {}).get("item_group") != f.item_group:
		return False
	at_site = bool(r.ug_site) and not r.warehouse
	if f.view == "Warehouse Stock" and at_site:
		return False
	if f.view == "Site Stock" and not at_site:
		return False
	if f.view == "Drum Balance" and not r.cable_id:
		return False
	if f.warehouse and f.view not in ("Site Stock", "Drum Balance") and (at_site or (r.warehouse or NOT_SET) != f.warehouse):
		return False
	if f.ug_site and f.view not in ("Warehouse Stock", "Drum Balance") and r.ug_site != f.ug_site:
		return False
	if f.zone and at_site and r.ug_site not in sites:
		return False
	if f.zone and not at_site and f.view != "Drum Balance" and warehouse_zones().get(r.warehouse) not in (None, f.zone):
		return False
	return True


def warehouse_zones():
	if frappe.flags.ug_warehouse_zones is None:
		# 2026-11-23: ERPNext store warehouses or the old UG Warehouses
		from underground.inventory import warehouse_zones as zones

		frappe.flags.ug_warehouse_zones = zones()
	return frappe.flags.ug_warehouse_zones


def item_cols(r, meta):
	m = meta.get(r.item) or {}
	return {"item": r.item, "item_group": m.get("item_group"), "uom": m.get("uom"), "rate": flt(m.get("rate"))}


# ------------------------------------------------------------ warehouse stock
def warehouse_stock(rows, f, meta):
	out = {}
	for r in rows:
		key = (r.warehouse or NOT_SET, r.item)
		row = out.setdefault(key, {"warehouse": key[0], **item_cols(r, meta), "opening": 0, "qty_in": 0, "qty_out": 0})
		if f.from_date and r.date and r.date < f.from_date:
			row["opening"] += r.qty_in - r.qty_out
		else:
			row["qty_in"] += r.qty_in
			row["qty_out"] += r.qty_out
	data = []
	for row in sorted(out.values(), key=lambda x: (x["warehouse"], x["item"])):
		row["balance"] = row["opening"] + row["qty_in"] - row["qty_out"]
		for k in ("opening", "qty_in", "qty_out", "balance"):
			row[k] = flt(row[k], 3)
		row["value"] = flt(row["balance"] * row["rate"], 2)
		if any(row[k] for k in ("opening", "qty_in", "qty_out", "balance")):
			data.append(row)
	return data


def warehouse_doctype():
	from underground.erp_stock import stock_enabled

	return "Warehouse" if stock_enabled() else "UG Warehouse"


def warehouse_columns():
	return [
		# 2026-11-23: an ERPNext Warehouse once material runs on ERPNext Stock
		{"fieldname": "warehouse", "label": _("Warehouse"), "fieldtype": "Link", "options": warehouse_doctype(), "width": 170},
		{"fieldname": "item", "label": _("Item"), "fieldtype": "Link", "options": "UG Material Item", "width": 200},
		{"fieldname": "item_group", "label": _("Group"), "fieldtype": "Data", "width": 110},
		{"fieldname": "uom", "label": _("UOM"), "fieldtype": "Data", "width": 70},
		{"fieldname": "opening", "label": _("Opening"), "fieldtype": "Float", "width": 100},
		{"fieldname": "qty_in", "label": _("In"), "fieldtype": "Float", "width": 100},
		{"fieldname": "qty_out", "label": _("Out"), "fieldtype": "Float", "width": 100},
		{"fieldname": "balance", "label": _("Balance"), "fieldtype": "Float", "width": 110},
		{"fieldname": "rate", "label": _("Rate"), "fieldtype": "Currency", "width": 90},
		{"fieldname": "value", "label": _("Value"), "fieldtype": "Currency", "width": 120},
	]


# ------------------------------------------------------------ site stock
SITE_KINDS = {"Dispatched": "dispatched", "Returned": "returned", "Consumed": "consumed", "Damaged": "damaged"}


def site_stock(rows, meta, sites):
	out = {}
	for r in rows:
		key = (r.ug_site, r.item)
		site = sites.get(r.ug_site) or {}
		row = out.setdefault(key, {
			"ug_site": r.ug_site, "node_id": site.get("node_id"), "zone": site.get("zone"), **item_cols(r, meta),
			"dispatched": 0, "returned": 0, "consumed": 0, "damaged": 0,
		})
		field = SITE_KINDS.get(r.kind)
		if field:
			row[field] += r.qty_in + r.qty_out
	data = []
	for row in sorted(out.values(), key=lambda x: (x["node_id"] or x["ug_site"] or "", x["item"])):
		row["balance"] = row["dispatched"] - row["returned"] - row["consumed"] - row["damaged"]
		for k in ("dispatched", "returned", "consumed", "damaged", "balance"):
			row[k] = flt(row[k], 3)
		row["value"] = flt(row["balance"] * row["rate"], 2)
		data.append(row)
	return data


def site_columns():
	return [
		{"fieldname": "ug_site", "label": _("UG Site"), "fieldtype": "Link", "options": "UG Site", "width": 130},
		{"fieldname": "node_id", "label": _("Node ID"), "fieldtype": "Data", "width": 100},
		{"fieldname": "zone", "label": _("Area"), "fieldtype": "Link", "options": "UG Zone", "width": 110},
		{"fieldname": "item", "label": _("Item"), "fieldtype": "Link", "options": "UG Material Item", "width": 190},
		{"fieldname": "uom", "label": _("UOM"), "fieldtype": "Data", "width": 70},
		{"fieldname": "dispatched", "label": _("Dispatched"), "fieldtype": "Float", "width": 100},
		{"fieldname": "returned", "label": _("Returned"), "fieldtype": "Float", "width": 95},
		{"fieldname": "consumed", "label": _("Consumed"), "fieldtype": "Float", "width": 100},
		{"fieldname": "damaged", "label": _("Damaged"), "fieldtype": "Float", "width": 90},
		{"fieldname": "balance", "label": _("At Site"), "fieldtype": "Float", "width": 100},
		{"fieldname": "value", "label": _("Value"), "fieldtype": "Currency", "width": 120},
	]


# ------------------------------------------------------------ drums
def drum_columns():
	return [
		{"fieldname": "cable_id", "label": _("Cable ID / Drum No"), "fieldtype": "Data", "width": 140},
		{"fieldname": "item", "label": _("Item"), "fieldtype": "Link", "options": "UG Material Item", "width": 180},
		{"fieldname": "uom", "label": _("UOM"), "fieldtype": "Data", "width": 60},
		{"fieldname": "received", "label": _("Received"), "fieldtype": "Float", "width": 95},
		{"fieldname": "laid", "label": _("Laid"), "fieldtype": "Float", "width": 90},
		{"fieldname": "damaged", "label": _("Damaged"), "fieldtype": "Float", "width": 85},
		{"fieldname": "returned", "label": _("Returned"), "fieldtype": "Float", "width": 85},
		{"fieldname": "balance", "label": _("Left on Drum"), "fieldtype": "Float", "width": 105},
		{"fieldname": "location_type", "label": _("Now At"), "fieldtype": "Data", "width": 100},
		{"fieldname": "location", "label": _("Warehouse / Site (qty)"), "fieldtype": "Data", "width": 230},
		{"fieldname": "last_date", "label": _("Last Movement"), "fieldtype": "Date", "width": 105},
	]


# ------------------------------------------------------------ ledger
def ledger(rows, f, meta, sites):
	balance, data = {}, []
	for r in rows:
		location = r.warehouse or (r.ug_site and (sites.get(r.ug_site) or {}).get("node_id") or r.ug_site) or NOT_SET
		key = (r.warehouse or r.ug_site or NOT_SET, r.item)
		balance[key] = balance.get(key, 0) + r.qty_in - r.qty_out
		if f.from_date and r.date and r.date < f.from_date:
			continue
		data.append({
			"date": r.date, "kind": r.kind, "voucher_type": r.voucher_type, "voucher_no": r.voucher_no,
			"location_type": _("Warehouse") if r.warehouse else _("Site"), "location": location, "ug_site": r.ug_site,
			**item_cols(r, meta), "cable_id": r.cable_id,
			"qty_in": flt(r.qty_in, 3), "qty_out": flt(r.qty_out, 3), "balance": flt(balance[key], 3),
		})
	return data


def ledger_columns():
	return [
		{"fieldname": "date", "label": _("Date"), "fieldtype": "Date", "width": 95},
		{"fieldname": "kind", "label": _("Type"), "fieldtype": "Data", "width": 95},
		{"fieldname": "location_type", "label": _("At"), "fieldtype": "Data", "width": 85},
		{"fieldname": "location", "label": _("Warehouse / Site"), "fieldtype": "Data", "width": 150},
		{"fieldname": "item", "label": _("Item"), "fieldtype": "Link", "options": "UG Material Item", "width": 180},
		{"fieldname": "uom", "label": _("UOM"), "fieldtype": "Data", "width": 65},
		{"fieldname": "qty_in", "label": _("In"), "fieldtype": "Float", "width": 90},
		{"fieldname": "qty_out", "label": _("Out"), "fieldtype": "Float", "width": 90},
		{"fieldname": "balance", "label": _("Balance"), "fieldtype": "Float", "width": 100},
		{"fieldname": "cable_id", "label": _("Cable ID"), "fieldtype": "Data", "width": 110},
		{"fieldname": "voucher_type", "label": _("Record Type"), "fieldtype": "Data", "width": 150},
		{"fieldname": "voucher_no", "label": _("Record"), "fieldtype": "Dynamic Link", "options": "voucher_type", "width": 140},
	]
