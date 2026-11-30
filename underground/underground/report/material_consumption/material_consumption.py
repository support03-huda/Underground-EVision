# Last edited: 2026-11-23
# Copyright (c) 2026, huda and contributors
"""Material Consumption — one row per outward challan line: issued, consumed, wastage, returned,
balance, consumption % and status. What a site used (Cable Laid readings, Site Consumption),
wasted (Damage / Scrap at the site) or sent back (Return to Warehouse) is set against its challan
lines oldest first; a used cable drum (Fiber ID) is set against the challan that carried it first."""

import frappe
from frappe import _
from frappe.utils import flt, getdate

from underground.inventory import item_meta, movements

USES = ("Consumed", "Damaged", "Returned")
FIELD = {"Consumed": "consumed", "Damaged": "wastage", "Returned": "returned"}


def execute(filters=None):
	f = frappe._dict(filters or {})
	site_filters = {k: v for k, v in {"zone": f.zone, "name": f.ug_site, "execution_vendor": f.vendor}.items() if v}
	sites = {
		s.name: s
		for s in frappe.get_list("UG Site", filters=site_filters, limit_page_length=0,
		                         fields=["name", "node_id", "node_name", "job_id", "execution_vendor"])
	}
	meta = item_meta()
	issues, uses = {}, {}
	for r in movements():
		if r.warehouse or r.ug_site not in sites or (f.item and r.item != f.item):
			continue
		key = (r.ug_site, r.item)
		if r.kind == "Dispatched" and r.qty_in:
			issues.setdefault(key, []).append(frappe._dict(
				challan=r.voucher_no, date=r.date, qty=r.qty_in, cable_id=r.cable_id, consumed=0, wastage=0, returned=0))
		elif r.kind in USES and r.qty_out:
			uses.setdefault(key, []).append(frappe._dict(kind=r.kind, qty=r.qty_out, cable_id=r.cable_id))

	data = []
	for key, lines in issues.items():
		lines.sort(key=lambda x: (x.date or getdate("1900-01-01"), x.challan))
		allocate(lines, uses.get(key, []))
		site, item = sites[key[0]], meta.get(key[1]) or {}
		for line in lines:
			balance = flt(line.qty - line.consumed - line.wastage - line.returned, 3)
			pct = flt(line.consumed / line.qty * 100, 1) if line.qty else 0
			status = ("Not Used" if not (line.consumed or line.wastage or line.returned)
			          else "Excess" if balance < 0 else "Complete" if balance == 0 else "Partial")
			uom = item.get("uom") or ""
			data.append({
				"challan": line.challan, "date": line.date, "ug_site": key[0], "node_id": site.node_id,
				"site_name": site.node_name, "job_id": site.job_id, "contractor": site.execution_vendor,
				"material_code": item.get("material_code"), "item": key[1], "cable_id": line.cable_id, "uom": uom,
				"issued": flt(line.qty, 3), "consumed": flt(line.consumed, 3), "wastage": flt(line.wastage, 3),
				"returned": flt(line.returned, 3), "balance": balance, "consumption_pct": pct, "status": status,
				"remarks": (_("{0} {1} Balance").format(f"{balance:g}", uom).strip() if balance > 0
				            else _("{0} {1} used beyond issue").format(f"{-balance:g}", uom).strip() if balance < 0 else ""),
			})
	if f.from_date:
		data = [d for d in data if d["date"] and getdate(d["date"]) >= getdate(f.from_date)]
	if f.to_date:
		data = [d for d in data if d["date"] and getdate(d["date"]) <= getdate(f.to_date)]
	if f.status:
		data = [d for d in data if d["status"] == f.status]
	data.sort(key=lambda d: (d["date"] or getdate("1900-01-01"), d["challan"] or "", d["item"]))
	for i, d in enumerate(data, 1):
		d["sl_no"] = i
	return columns(), data, None, None, summary(data)


def allocate(lines, uses):
	"""Set each use against the challan lines: same drum first, then oldest first; what is left over
	beyond every issue goes on the last line (shown as Excess)."""
	for use in uses:
		left = flt(use.qty)
		field = FIELD[use.kind]
		ordered = ([l for l in lines if use.cable_id and l.cable_id == use.cable_id]
		           + [l for l in lines if not (use.cable_id and l.cable_id == use.cable_id)])
		for line in ordered:
			room = flt(line.qty - line.consumed - line.wastage - line.returned)
			if room <= 0 or left <= 0:
				continue
			take = min(room, left)
			line[field] += take
			left -= take
		if left > 1e-9 and lines:
			lines[-1][field] += left


def summary(data):
	issued = sum(d["issued"] for d in data)
	consumed = sum(d["consumed"] for d in data)
	return [
		{"label": _("Challan lines"), "value": len(data), "datatype": "Int"},
		{"label": _("With balance at site"), "value": sum(1 for d in data if d["balance"] > 0), "datatype": "Int",
		 "indicator": "Orange"},
		{"label": _("Used beyond issue"), "value": sum(1 for d in data if d["balance"] < 0), "datatype": "Int",
		 "indicator": "Red" if any(d["balance"] < 0 for d in data) else "Green"},
		{"label": _("Overall consumption %"), "value": flt(consumed / issued * 100, 1) if issued else 0, "datatype": "Percent"},
	]


def challan_doctype():
	from underground.erp_stock import stock_enabled

	return "Stock Entry" if stock_enabled() else "UG Material Dispatch"


def columns():
	return [
		{"fieldname": "sl_no", "label": _("Sl No"), "fieldtype": "Int", "width": 60},
		# 2026-11-23: the challan is an ERPNext Stock Entry once material runs on ERPNext Stock
		{"fieldname": "challan", "label": _("Challan No."), "fieldtype": "Link", "options": challan_doctype(), "width": 130},
		{"fieldname": "date", "label": _("Date"), "fieldtype": "Date", "width": 95},
		{"fieldname": "ug_site", "label": _("Site ID"), "fieldtype": "Link", "options": "UG Site", "width": 140},
		{"fieldname": "node_id", "label": _("Node ID"), "fieldtype": "Data", "width": 95},
		{"fieldname": "site_name", "label": _("Site Name"), "fieldtype": "Data", "width": 120},
		{"fieldname": "job_id", "label": _("Job ID"), "fieldtype": "Data", "width": 90},
		{"fieldname": "contractor", "label": _("Contractor"), "fieldtype": "Link", "options": "UG Vendor", "width": 120},
		{"fieldname": "material_code", "label": _("Material Code"), "fieldtype": "Data", "width": 105},
		{"fieldname": "item", "label": _("Material Description"), "fieldtype": "Link", "options": "UG Material Item", "width": 150},
		{"fieldname": "cable_id", "label": _("Fiber ID"), "fieldtype": "Data", "width": 100},
		{"fieldname": "uom", "label": _("UOM"), "fieldtype": "Data", "width": 60},
		{"fieldname": "issued", "label": _("Issued Qty"), "fieldtype": "Float", "width": 95},
		{"fieldname": "consumed", "label": _("Consumed Qty"), "fieldtype": "Float", "width": 105},
		{"fieldname": "balance", "label": _("Balance Qty"), "fieldtype": "Float", "width": 95},
		{"fieldname": "wastage", "label": _("Wastage Qty"), "fieldtype": "Float", "width": 95},
		{"fieldname": "returned", "label": _("Returned Qty"), "fieldtype": "Float", "width": 95},
		{"fieldname": "consumption_pct", "label": _("Consumption %"), "fieldtype": "Percent", "width": 110},
		{"fieldname": "status", "label": _("Status"), "fieldtype": "Data", "width": 90},
		{"fieldname": "remarks", "label": _("Remarks"), "fieldtype": "Data", "width": 160},
	]
