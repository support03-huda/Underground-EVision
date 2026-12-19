# Last edited: 2026-12-12  (FTV date dropped - FTV is not in the UG flow)
# Copyright (c) 2026, huda and contributors
"""Vendor Material Reconciliation — per vendor, site and material: what was sent, used, damaged and
is still at the site, against what the site should use (PO optical length for cable, PO civil length
for duct, plus the allowed wastage % in UG Settings). Recoverable from the vendor = used beyond the
allowance + damaged at the site + not returned after the site is done, valued at the material's rate."""

import frappe
from frappe import _
from frappe.utils import flt

from underground.inventory import KM_UOMS, item_meta, movements, site_done

# Material group -> UG Site field with the length (metres) the site should use.
SCOPE = {"Cable": "po_optical_length", "Duct": "po_civil_length"}


def execute(filters=None):
	f = frappe._dict(filters or {})
	meta = item_meta()
	wastage = frappe.db.get_single_value("UG Settings", "wastage_percent")
	wastage = 2 if wastage is None else flt(wastage)
	site_filters = {k: v for k, v in {"execution_vendor": f.vendor, "zone": f.zone, "name": f.ug_site}.items() if v}
	sites = {
		s.name: s
		for s in frappe.get_list(
			"UG Site", filters=site_filters, limit_page_length=0,
			fields=["name", "node_id", "node_name", "zone", "execution_vendor", "final_ug_status", "handover_status",
			        # 2026-12-12: FTV date dropped (FTV removed from the UG flow)
			        "handover_date", "clock_off_date", "atc_date", "modified", "po_civil_length",
			        "po_optical_length"])
	}
	moved = {}
	for r in movements():
		if r.warehouse or r.ug_site not in sites:
			continue
		row = moved.setdefault((r.ug_site, r.item), {"sent": 0, "returned": 0, "used": 0, "damaged": 0})
		if r.kind == "Dispatched":
			row["sent"] += r.qty_in - r.qty_out
		elif r.kind == "Returned":
			row["returned"] += r.qty_out
		elif r.kind == "Consumed":
			row["used"] += r.qty_out - r.qty_in
		elif r.kind == "Damaged":
			row["damaged"] += r.qty_out

	def per_unit(item):
		"""Item units per metre: 1/1000 for a km item, else 1."""
		return 1 / 1000 if ((meta.get(item) or {}).get("uom") or "").strip().lower() in KM_UOMS else 1

	# The site's allowance is per group (all cable items together, in metres); each item gets its
	# share by use, compared in metres so km and m items mix correctly.
	group_used, group_items = {}, {}
	for (site, item), row in moved.items():
		group = (meta.get(item) or {}).get("item_group")
		if group in SCOPE:
			group_used[(site, group)] = group_used.get((site, group), 0) + row["used"] / per_unit(item)
			group_items[(site, group)] = group_items.get((site, group), 0) + 1

	data = []
	for (name, item), row in moved.items():
		if f.item and item != f.item:
			continue
		site = sites[name]
		m = meta.get(item) or {}
		group = m.get("item_group")
		allowed = None
		if group in SCOPE and flt(site.get(SCOPE[group])):
			total_m = flt(site.get(SCOPE[group])) * (1 + wastage / 100)
			used_in_group = group_used[(name, group)]
			share = (row["used"] / per_unit(item)) / used_in_group if used_in_group else 1 / group_items[(name, group)]
			allowed = total_m * share * per_unit(item)
		sent = row["sent"] - row["returned"]
		at_site = sent - row["used"] - row["damaged"]
		done, _done_on = site_done(site)
		excess = max(row["used"] - allowed, 0) if allowed is not None else 0
		not_returned = max(at_site, 0) if done else 0
		recoverable = excess + row["damaged"] + not_returned
		rate = flt(m.get("rate"))
		out = {
			"vendor": site.execution_vendor, "ug_site": name, "node_id": site.node_id, "zone": site.zone,
			"site_status": _("Done") if done else _("Running"), "item": item, "uom": m.get("uom"),
			"sent": flt(sent, 3), "used": flt(row["used"], 3), "damaged": flt(row["damaged"], 3), "at_site": flt(at_site, 3),
			"allowed": flt(allowed, 3) if allowed is not None else None, "excess": flt(excess, 3),
			"not_returned": flt(not_returned, 3), "recoverable": flt(recoverable, 3), "rate": rate,
			"recovery": flt(recoverable * rate, 2),
		}
		if f.only_recoverable and not out["recoverable"]:
			continue
		data.append(out)
	data.sort(key=lambda x: (x["vendor"] or "~", x["node_id"] or x["ug_site"], x["item"]))
	return columns(), data, None, None, summary(data)


def summary(data):
	total = sum(d["recovery"] for d in data)
	return [
		{"label": _("Vendors"), "value": len({d["vendor"] for d in data if d["vendor"]}), "datatype": "Int"},
		{"label": _("Sites"), "value": len({d["ug_site"] for d in data}), "datatype": "Int"},
		{"label": _("Rows to recover"), "value": sum(1 for d in data if d["recoverable"]), "datatype": "Int",
		 "indicator": "Red" if any(d["recoverable"] for d in data) else "Green"},
		{"label": _("Recoverable Value"), "value": total, "datatype": "Currency", "indicator": "Red" if total else "Green"},
	]


def columns():
	return [
		{"fieldname": "vendor", "label": _("Vendor / Team"), "fieldtype": "Link", "options": "UG Vendor", "width": 150},
		{"fieldname": "ug_site", "label": _("UG Site"), "fieldtype": "Link", "options": "UG Site", "width": 140},
		{"fieldname": "node_id", "label": _("Node ID"), "fieldtype": "Data", "width": 95},
		{"fieldname": "zone", "label": _("Area"), "fieldtype": "Link", "options": "UG Zone", "width": 100},
		{"fieldname": "site_status", "label": _("Site"), "fieldtype": "Data", "width": 75},
		{"fieldname": "item", "label": _("Material"), "fieldtype": "Link", "options": "UG Material Item", "width": 160},
		{"fieldname": "uom", "label": _("Unit"), "fieldtype": "Data", "width": 55},
		{"fieldname": "sent", "label": _("Sent (net)"), "fieldtype": "Float", "width": 90},
		{"fieldname": "used", "label": _("Used"), "fieldtype": "Float", "width": 85},
		{"fieldname": "allowed", "label": _("Allowed Use"), "fieldtype": "Float", "width": 95},
		{"fieldname": "excess", "label": _("Used Extra"), "fieldtype": "Float", "width": 90},
		{"fieldname": "damaged", "label": _("Damaged at Site"), "fieldtype": "Float", "width": 100},
		{"fieldname": "at_site", "label": _("At Site"), "fieldtype": "Float", "width": 85},
		{"fieldname": "not_returned", "label": _("Not Returned"), "fieldtype": "Float", "width": 95},
		{"fieldname": "recoverable", "label": _("Recoverable Qty"), "fieldtype": "Float", "width": 110},
		{"fieldname": "rate", "label": _("Rate"), "fieldtype": "Currency", "width": 85},
		{"fieldname": "recovery", "label": _("Recover from Vendor"), "fieldtype": "Currency", "width": 130},
	]
