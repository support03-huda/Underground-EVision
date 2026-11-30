# Last edited: 2026-11-28
# Copyright (c) 2026, huda and contributors
"""2026-11-28: Consumption by Work Category - material sent out on the outward challans by their Work Category
(UG / FTTH / FTTB / LM / O&M / Rework / Extra Work ...), and what the sites used, wasted and returned, split over
the categories in the share each category had of the material sent to that site (a site's use carries no
category of its own)."""

import frappe
from frappe import _
from frappe.utils import flt, getdate

from underground.inventory import item_meta, movements

NONE = "(No Category)"


def execute(filters=None):
	f = frappe._dict(filters or {})
	inside = lambda d: (not f.from_date or (d and d >= getdate(f.from_date))) and (not f.to_date or (d and d <= getdate(f.to_date)))  # noqa: E731
	moves = [r for r in movements() if r.ug_site and not r.warehouse and (not f.item or r.item == f.item) and inside(r.date)]
	vouchers = {r.voucher_no for r in moves if r.kind == "Dispatched"}
	category = dict(frappe.get_all("Stock Entry", filters={"name": ["in", list(vouchers) or [""]]},
	                                fields=["name", "ug_work_category"], as_list=True))
	issued = {}  # (site, item) -> {category: qty}
	used = {}  # (site, item) -> {consumed, wastage, returned}
	for r in moves:
		key = (r.ug_site, r.item)
		if r.kind == "Dispatched" and r.qty_in:
			cat = category.get(r.voucher_no) or NONE
			issued.setdefault(key, {}).setdefault(cat, 0)
			issued[key][cat] += r.qty_in
		elif r.kind in ("Consumed", "Damaged", "Returned") and r.qty_out:
			u = used.setdefault(key, {"consumed": 0, "wastage": 0, "returned": 0})
			u[{"Consumed": "consumed", "Damaged": "wastage", "Returned": "returned"}[r.kind]] += r.qty_out
	out = {}
	for key, cats in issued.items():
		total = sum(cats.values()) or 1
		u = used.get(key, {})
		for cat, qty in cats.items():
			share = qty / total
			row = out.setdefault((cat, key[1]), {"category": cat, "item": key[1], "sites": set(), "issued": 0, "consumed": 0,
			                                      "wastage": 0, "returned": 0})
			row["sites"].add(key[0])
			row["issued"] += qty
			for k in ("consumed", "wastage", "returned"):
				row[k] += flt(u.get(k)) * share
	if f.category:
		out = {k: v for k, v in out.items() if v["category"] == f.category}
	meta = item_meta()
	data = []
	for (cat, item), r in sorted(out.items(), key=lambda kv: (kv[0][0] == NONE, kv[0][0], kv[0][1])):
		balance = r["issued"] - r["consumed"] - r["wastage"] - r["returned"]
		data.append({"category": cat, "item": item, "uom": (meta.get(item) or {}).get("uom"), "sites": len(r["sites"]),
		             "issued": flt(r["issued"], 3), "consumed": flt(r["consumed"], 3), "wastage": flt(r["wastage"], 3),
		             "returned": flt(r["returned"], 3), "balance": flt(balance, 3),
		             "consumption_pct": flt(r["consumed"] / r["issued"] * 100, 1) if r["issued"] else 0})
	columns = [
		{"fieldname": "category", "label": _("Work Category"), "fieldtype": "Data", "width": 130},
		{"fieldname": "item", "label": _("Material"), "fieldtype": "Link", "options": "UG Material Item", "width": 150},
		{"fieldname": "uom", "label": _("UOM"), "fieldtype": "Data", "width": 65},
		{"fieldname": "sites", "label": _("Sites"), "fieldtype": "Int", "width": 70},
		{"fieldname": "issued", "label": _("Issued (Outward)"), "fieldtype": "Float", "width": 120},
		{"fieldname": "consumed", "label": _("Consumed"), "fieldtype": "Float", "width": 110},
		{"fieldname": "wastage", "label": _("Wastage"), "fieldtype": "Float", "width": 100},
		{"fieldname": "returned", "label": _("Returned"), "fieldtype": "Float", "width": 100},
		{"fieldname": "balance", "label": _("Balance at Sites"), "fieldtype": "Float", "width": 120},
		{"fieldname": "consumption_pct", "label": _("Consumption %"), "fieldtype": "Percent", "width": 110},
	]
	cats = sorted({d["category"] for d in data})
	chart = None
	if cats:
		chart = {"data": {"labels": cats, "datasets": [
			{"name": _("Issued"), "values": [flt(sum(d["issued"] for d in data if d["category"] == c), 2) for c in cats]},
			{"name": _("Consumed"), "values": [flt(sum(d["consumed"] for d in data if d["category"] == c), 2) for c in cats]}]},
			"type": "bar", "colors": ["#2a78d6", "#1e7b46"]}
	return columns, data, None, chart
