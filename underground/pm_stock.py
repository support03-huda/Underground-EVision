# Last edited: 2026-11-24
# Copyright (c) 2026, huda and contributors
"""2026-11-24: material held by a Project Manager (client's "RKBG Material Management Flow").

Three levels of stock: store warehouses (Pune, Raigad: "UG Stores"), each Project Manager's own warehouse
("UG Project Managers": material left over from his finished sites, still usable) and each site's warehouse
("UG Sites": material at / used on the site).

	Airtel challan -> Inward into a store
	PM's site needs material (Material Request) -> Net Material Requirement: required - available with the PM
	  -> "Allocate from PM Stock" (PM warehouse -> site, its own D.C.), only the net shortfall goes out from the store
	Site done -> "Release Balance to PM": the usable left-over goes to the PM's warehouse, the rest is booked as
	  wastage (Damage / Scrap); from there it is reused on his next site or returned to a store.
"""

import json

import frappe
from frappe import _
from frappe.utils import flt, nowdate

PM_GROUP = "UG Project Managers"


def pm_warehouse(pm, create=True):
	"""The Project Manager's own warehouse ("PM - <name>"), made once."""
	from underground.erp_stock import company, ensure_group_warehouse

	if not pm:
		return None
	found = frappe.db.get_value("Warehouse", {"ug_project_manager": pm, "company": company()}, "name")
	if found or not create:
		return found
	pm_name = frappe.db.get_value("Employee", pm, "employee_name") or pm  # 2026-12-14: PM is an Employee - name, not ID
	wh = frappe.get_doc({"doctype": "Warehouse", "warehouse_name": f"PM - {pm_name}", "company": company(), "is_group": 0,
	                     "parent_warehouse": ensure_group_warehouse(PM_GROUP), "ug_project_manager": pm})
	wh.insert(ignore_permissions=True)
	return wh.name


def bin_stock(warehouse):
	if not warehouse:
		return {}
	return {r.item_code: flt(r.actual_qty, 3) for r in frappe.get_all(
		"Bin", filters={"warehouse": warehouse, "actual_qty": [">", 0]}, fields=["item_code", "actual_qty"])}


def pm_free_stock(pm):
	"""{item: qty} lying in the PM's own warehouse (free for his next site)."""
	return bin_stock(pm_warehouse(pm, create=False))


# ------------------------------------------------------------ net requirement
@frappe.whitelist()
def net_requirement(material_request=None, site=None):
	"""Required (still to send on the request, or the site's PO need) - available with the PM = net from the store."""
	from underground.erp_stock import stock_enabled

	if not stock_enabled():
		return {}
	mr = frappe.get_doc("Material Request", material_request) if material_request else None
	if mr:
		mr.check_permission("read")
		site = mr.get("ug_site")
	if not site:
		return {}
	frappe.has_permission("UG Site", "read", site, throw=True)
	pm = frappe.db.get_value("UG Site", site, "project_manager")
	uoms = dict(frappe.get_all("UG Material Item", fields=["name", "uom"], as_list=True))
	required = {}
	if mr:
		for r in mr.items:
			left = flt(r.stock_qty or r.qty) - flt(r.ordered_qty)
			if left > 0:
				required[r.item_code] = required.get(r.item_code, 0) + left
	free = pm_free_stock(pm) if pm else {}
	rows = []
	for item, need in required.items():
		have = flt(free.get(item))
		use = min(need, have)
		rows.append({"item": item, "uom": uoms.get(item), "required": flt(need, 3), "available": flt(have, 3),
		             "use_from_pm": flt(use, 3), "net": flt(need - use, 3)})
	others = [{"item": i, "uom": uoms.get(i), "qty": q} for i, q in sorted(free.items()) if i not in required]
	return {"site": site, "project_manager": pm, "pm_warehouse": pm_warehouse(pm, create=False) if pm else None,
	        "rows": rows, "other_free": others, "docstatus": mr.docstatus if mr else None}


@frappe.whitelist()
def allocate_from_pm(material_request):
	"""PM warehouse -> site warehouse for what the PM already holds (linked to the request, so the store Outward
	then fills only the net shortfall). Submitted at once; it gets its own D.C. No."""
	from underground.erp_stock import company, site_warehouse

	mr = frappe.get_doc("Material Request", material_request)
	frappe.has_permission("Stock Entry", "create", throw=True)
	if mr.docstatus != 1:
		frappe.throw(_("Submit the Material Request first."))
	data = net_requirement(material_request=material_request)
	if not data.get("pm_warehouse"):
		frappe.throw(_("The site's Project Manager holds no material."))
	use = {r["item"]: r["use_from_pm"] for r in data["rows"] if r["use_from_pm"] > 0}
	if not use:
		frappe.throw(_("Nothing on this request is available with the Project Manager."))
	target = site_warehouse(mr.ug_site)
	rows = []
	for r in mr.items:
		left = min(flt(r.stock_qty or r.qty) - flt(r.ordered_qty), use.get(r.item_code, 0))
		if left <= 0:
			continue
		use[r.item_code] -= left
		rows.append({"item_code": r.item_code, "qty": flt(left, 3), "s_warehouse": data["pm_warehouse"], "t_warehouse": target,
		             "material_request": mr.name, "material_request_item": r.name})
	se = frappe.get_doc({
		"doctype": "Stock Entry", "stock_entry_type": "Material Transfer", "purpose": "Material Transfer", "company": company(),
		"ug_site": mr.ug_site, "from_warehouse": data["pm_warehouse"], "to_warehouse": target,
		"ug_issued_by": data["project_manager"], "remarks": _("Allocated from Project Manager stock ({0})").format(data["project_manager"]),
		"items": rows,
	})
	se.insert()
	se.submit()
	return se.name


# ------------------------------------------------------------ site done -> PM
@frappe.whitelist()
def release_preview(site):
	"""What is left in the site's warehouse, with the item's wastage norm, for the release dialog."""
	from underground.erp_stock import site_warehouse

	frappe.has_permission("UG Site", "read", site, throw=True)
	s = frappe.db.get_value("UG Site", site, ["project_manager", "erp_warehouse"], as_dict=True)
	left = bin_stock(s.erp_warehouse or site_warehouse(site))
	meta = {r.name: r for r in frappe.get_all("UG Material Item", fields=["name", "uom", "wastage_norm_percent"])}
	return {"project_manager": s.project_manager, "rows": [
		{"item": i, "uom": (meta.get(i) or {}).get("uom"), "balance": q, "usable": q,
		 "norm": flt((meta.get(i) or {}).get("wastage_norm_percent"))} for i, q in sorted(left.items())]}


@frappe.whitelist()
def release_to_pm(site, rows):
	"""Usable left-over -> the PM's warehouse (Material Transfer); balance - usable -> wastage (Material Issue,
	Damage / Scrap)."""
	from underground.erp_stock import company, site_warehouse

	frappe.has_permission("Stock Entry", "create", throw=True)
	frappe.has_permission("UG Site", "write", site, throw=True)
	rows = json.loads(rows) if isinstance(rows, str) else rows
	pm = frappe.db.get_value("UG Site", site, "project_manager")
	if not pm:
		frappe.throw(_("Set the site's Project Manager first."))
	source = site_warehouse(site)
	left = bin_stock(source)
	move, waste = [], []
	for r in rows or []:
		item, usable = r.get("item"), flt(r.get("usable"))
		balance = flt(left.get(item))
		if usable < 0 or usable - balance > 0.001:
			frappe.throw(_("{0}: usable {1} is more than the {2} left at the site.").format(item, usable, balance))
		if usable > 0:
			move.append({"item_code": item, "qty": flt(usable, 3), "s_warehouse": source, "t_warehouse": pm_warehouse(pm)})
		if balance - usable > 0.001:
			waste.append({"item_code": item, "qty": flt(balance - usable, 3), "s_warehouse": source})
	made = []
	common = {"doctype": "Stock Entry", "company": company(), "ug_site": site, "posting_date": nowdate()}
	if move:
		se = frappe.get_doc(dict(common, stock_entry_type="Material Transfer", purpose="Material Transfer", items=move,
		                         remarks=_("Site {0} left-over released to Project Manager {1}").format(site, pm)))
		se.insert()
		se.submit()
		made.append(se.name)
	if waste:
		se = frappe.get_doc(dict(common, stock_entry_type="Material Issue", purpose="Material Issue", ug_purpose="Damage / Scrap",
		                         items=waste, remarks=_("Wastage at site {0} close").format(site)))
		se.insert()
		se.submit()
		made.append(se.name)
	return made
