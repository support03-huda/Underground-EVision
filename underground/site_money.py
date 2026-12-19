# Last edited: 2026-12-16  (new: a site's material taken / used / to recover, its cost and its billing, in one place)
"""2026-12-16: user - "next time a material is required it should show how much was taken and consumed before, its
expense, the site's input and the site's billing - all in Billing". One summary per site, used by the UG Site
Billing tab (cost and margin card) and by the Material Request form (what this site took before)."""

import frappe
from frappe import _
from frappe.utils import flt


def material_rates(site):
	"""2026-12-16: value per unit of each material that reached the site: from the stock ledger of the site's warehouse
	(what the stores booked when they sent it), else the material's rate in UG Material Item."""
	rates = {}  # 2026-12-16: item -> rate
	from underground.erp_stock import stock_enabled  # 2026-12-16: ERPNext Stock on, or the app's own store

	wh = frappe.db.get_value("Warehouse", {"ug_site": site}, "name") if stock_enabled() else None  # 2026-12-16: site's store
	if wh:  # 2026-12-16: value in / qty in, cancelled entries left out
		for r in frappe.db.sql(
			"""select item_code, sum(actual_qty) as qty, sum(stock_value_difference) as value
			from `tabStock Ledger Entry` where warehouse = %s and actual_qty > 0 and is_cancelled = 0
			group by item_code""", wh, as_dict=True):
			if flt(r.qty):
				rates[r.item_code] = flt(r.value) / flt(r.qty)
	return rates


def materials(site):
	"""2026-12-16: per material (duct, fibre, ...): asked on Material Requests, taken (reached the site), consumed,
	wastage, to recover from the contractor, balance, and their value."""
	s = frappe.get_doc("UG Site", site)
	rates = material_rates(site)  # 2026-12-16: from the ledger
	asked = {}  # 2026-12-16: approved (submitted) Material Requests of the site, per item
	if frappe.db.exists("DocType", "Material Request"):
		for r in frappe.db.sql(
			"""select i.item_code, sum(i.qty) as qty from `tabMaterial Request Item` i
			join `tabMaterial Request` mr on mr.name = i.parent
			where mr.ug_site = %s and mr.docstatus = 1 group by i.item_code""", site, as_dict=True):
			asked[r.item_code] = flt(r.qty)
	items = [row.item for row in s.site_materials] + [i for i in asked if i not in {r.item for r in s.site_materials}]
	fallback = dict(frappe.get_all("UG Material Item", filters={"name": ["in", items or [""]]},
	                               fields=["name", "rate"], as_list=True))  # 2026-12-16: master rate when no ledger value
	by_item = {row.item: row for row in s.site_materials}
	out = []
	for item in items:  # 2026-12-16: one row per material
		row = by_item.get(item) or frappe._dict()
		rate = flt(rates.get(item) or fallback.get(item))
		taken, used, waste = flt(row.received_qty), flt(row.consumed_qty), flt(row.get("wastage_qty"))
		out.append({
			"item": item, "uom": row.uom or frappe.db.get_value("UG Material Item", item, "uom"),
			"asked": flt(asked.get(item), 3), "taken": flt(taken, 3), "consumed": flt(used, 3), "wastage": flt(waste, 3),
			"recover": flt(row.get("recover_qty"), 3), "balance": flt(row.balance_qty, 3), "rate": flt(rate, 2),
			"taken_value": flt(taken * rate, 2), "used_value": flt((used + waste) * rate, 2),
			"recover_value": flt(flt(row.get("recover_qty")) * rate, 2),
		})
	return out


@frappe.whitelist()
def material_history(site):
	"""2026-12-16: for the Material Request form - what this site asked, took and used before."""
	frappe.has_permission("UG Site", "read", site, throw=True)
	return materials(site)


@frappe.whitelist()
def site_summary(site):
	"""2026-12-16: the site's input (material used, vendor, ROW) against its billing, for the Billing tab."""
	frappe.has_permission("UG Site", "read", site, throw=True)
	mats = materials(site)
	vendor = frappe.db.get_value("UG Vendor Commercial", {"site": site}, ["projected_cost", "total_paid"], as_dict=True) \
		or frappe._dict()  # 2026-12-16: vendor cost of the site
	row = frappe.db.get_value("UG ROW Budget", {"ug_site": site}, ["approved_budget", "amount_paid", "status"],
	                          as_dict=True) or frappe._dict()  # 2026-12-16: ROW budget of the site
	invoices = frappe.get_all("UG Invoice", filters={"ug_site": site, "docstatus": 1},
	                          fields=["basic_amount", "received_total"])  # 2026-12-16: approved invoices
	material_used = sum(m["used_value"] for m in mats)  # 2026-12-16: consumed + wastage, valued
	row_cost = flt(row.approved_budget) if row.status == "Approved" else 0  # 2026-12-16: only an approved budget counts
	cost = material_used + flt(vendor.projected_cost) + row_cost  # 2026-12-16: the site's input
	billed = sum(flt(i.basic_amount) for i in invoices)  # 2026-12-16: invoiced, excl. GST
	po = flt(frappe.db.get_value("UG Site", site, "po_amount"))  # 2026-12-16: PO value - billing expected
	return {
		"materials": mats,
		"cost": {"material": flt(material_used, 2), "material_recover": flt(sum(m["recover_value"] for m in mats), 2),
		         "vendor": flt(vendor.projected_cost, 2), "vendor_paid": flt(vendor.total_paid, 2),
		         "row": flt(row_cost, 2), "row_paid": flt(row.amount_paid, 2), "total": flt(cost, 2)},
		"billing": {"po_value": flt(po, 2), "invoiced": flt(billed, 2),
		            "received": flt(sum(flt(i.received_total) for i in invoices), 2)},
		"margin": {"on_invoiced": flt(billed - cost, 2), "on_po": flt(po - cost, 2)},
	}
