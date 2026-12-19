# Last edited: 2026-11-27
# Copyright (c) 2026, huda and contributors
"""2026-11-24: PM Material Ledger: Project Manager-wise material: issued to his sites, used (Cable Laid /
Consumption), damaged, returned and still in hand, per item (view "By Project Manager") or per site
("By Site"). The store looks here before giving a PM more material."""

import frappe
from frappe import _
from frappe.utils import flt

from underground.inventory import item_meta, material_by_site, pm_sites

QTY = ("issued", "consumed", "damaged", "returned", "in_hand")
COLORS = {"issued": "#2a78d6", "consumed": "#1baf7a", "returned": "#6250d6", "in_hand": "#eda100"}


def execute(filters=None):
	f = frappe._dict(filters or {})
	view = f.view or "By Project Manager"
	sites = pm_sites(f.project_manager, f.zone, use_permissions=True)
	if f.ug_site:
		sites = {k: v for k, v in sites.items() if k == f.ug_site}
	meta = item_meta()
	moves = [r for r in material_by_site(sites, to_date=f.to_date).values() if not f.item or r.item == f.item]
	if not f.show_returned:
		moves = [r for r in moves if r.in_hand > 0 or r.issued > r.returned]

	rows = []
	if view == "By Site":
		for r in moves:
			s = sites[r.ug_site]
			rows.append(dict(r, project_manager=s.project_manager or _("(No PM)"), job_id=s.job_id, node_name=s.node_id,
			                 status=s.final_ug_status, uom=(meta.get(r.item) or {}).get("uom")))
		rows.sort(key=lambda r: (r["project_manager"], r["ug_site"], r["item"]))
	else:
		out = {}
		for r in moves:
			pm = sites[r.ug_site].project_manager or _("(No PM)")
			t = out.setdefault((pm, r.item), {"project_manager": pm, "item": r.item, "uom": (meta.get(r.item) or {}).get("uom"),
			                                  "sites": 0, "last_issue": None, **{k: 0 for k in QTY}})
			for k in QTY:
				t[k] = flt(t[k] + r[k], 3)
			t["sites"] += 1 if r.in_hand > 0 else 0
			if r.last_issue and (not t["last_issue"] or r.last_issue > t["last_issue"]):
				t["last_issue"] = r.last_issue
		# 2026-11-24: + what is free in each PM's own warehouse (left-over released from his finished sites)
		from underground.erp_stock import stock_enabled

		if stock_enabled():
			from underground.pm_stock import pm_free_stock

			for pm in {s.project_manager for s in sites.values() if s.project_manager}:
				for item, qty in pm_free_stock(pm).items():
					if f.item and item != f.item:
						continue
					t = out.setdefault((pm, item), {"project_manager": pm, "item": item, "uom": (meta.get(item) or {}).get("uom"),
					                                "sites": 0, "last_issue": None, **{k: 0 for k in QTY}})
					t["free"] = flt(qty, 3)
		for t in out.values():
			t.setdefault("free", 0)
			t["with_pm"] = flt(t["in_hand"] + t["free"], 3)
		rows = sorted(out.values(), key=lambda r: (r["project_manager"], -r["issued"]))
	for r in rows:
		r["used_pct"] = flt(r["consumed"] / r["issued"] * 100, 1) if r["issued"] else 0
	return columns(view), rows, None, chart(rows, f), summary(rows, f)


def C(fieldname, label, fieldtype="Data", width=100, options=None):
	col = {"fieldname": fieldname, "label": _(label), "fieldtype": fieldtype, "width": width}
	if options:
		col["options"] = options
	return col


def columns(view):
	cols = [C("project_manager", "Project Manager", "Link", 150, "Employee")]
	if view == "By Site":
		cols += [C("ug_site", "Site ID", "Link", 140, "UG Site"), C("job_id", "Job ID", width=85),
		         C("node_name", "Node ID", width=120), C("status", "Site Status", width=95)]
	cols += [C("item", "Item", "Link", 120, "UG Material Item"), C("uom", "UOM", width=65)]
	if view != "By Site":
		cols.append(C("sites", "Sites Holding", "Int", 95))
	cols += [C("issued", "Issued", "Float", 95), C("consumed", "Used", "Float", 95), C("damaged", "Damaged", "Float", 85),
	         C("returned", "Returned / Released", "Float", 110), C("in_hand", "At Sites", "Float", 95)]
	if view != "By Site":
		cols += [C("free", "Free with PM", "Float", 100), C("with_pm", "Total with PM", "Float", 105)]
	cols += [C("used_pct", "Used %", "Percent", 75),
	         C("last_issue", "Last Issued", "Date", 95)]
	return cols


def chart(rows, f):
	"""One item picked: bars per Project Manager; else bars per item (quantities of different items are not added)."""
	if not rows:
		return None
	group = "project_manager" if f.item else "item"
	totals = {}
	for r in rows:
		t = totals.setdefault(r[group], {k: 0 for k in QTY})
		for k in QTY:
			t[k] += r[k]
	labels = sorted(totals, key=lambda k: -totals[k]["issued"])[:15]
	sets = [("issued", _("Issued")), ("consumed", _("Used")), ("returned", _("Returned")), ("in_hand", _("In Hand"))]
	return {"data": {"labels": labels, "datasets": [{"name": name, "values": [flt(totals[label][k], 2) for label in labels]}
	                                                 for k, name in sets]},
	        "type": "bar", "colors": [COLORS[k] for k, _name in sets], "barOptions": {"spaceRatio": 0.3}}


def summary(rows, f):
	pms = {r["project_manager"] for r in rows}
	holding = {r["project_manager"] for r in rows if r["in_hand"] > 0}
	out = [{"label": _("Project Managers"), "value": len(pms), "datatype": "Int", "indicator": "Blue"},
	       {"label": _("Holding Material"), "value": len(holding), "datatype": "Int", "indicator": "Orange"}]
	if f.item:
		def tot(k):
			return flt(sum(r[k] for r in rows), 3)

		out += [{"label": _("Issued"), "value": tot("issued"), "datatype": "Float", "indicator": "Blue"},
		        {"label": _("Used"), "value": tot("consumed"), "datatype": "Float", "indicator": "Green"},
		        {"label": _("Damaged"), "value": tot("damaged"), "datatype": "Float", "indicator": "Red"},
		        {"label": _("In Hand"), "value": tot("in_hand"), "datatype": "Float", "indicator": "Orange"}]
	return out
