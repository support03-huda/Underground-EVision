# Last edited: 2026-12-18  (new: Site Profit & Loss - what each site really earned against what it really cost)
"""2026-12-18: user - "a report like the site's expense: how much came from the site's billing, how much profit we made
or how much loss from that site - like a balance sheet, as in Site Projection". Site Projection shows the expected
margin; this report shows the actual one, per site:
  Income   - PO value, invoiced (approved UG Invoices, excl. GST), received, outstanding
  Cost     - material used (consumed + wastage, valued from the site store's ledger; site_money.materials),
             vendor cost (UG Vendor Commercial) and ROW cost (approved UG ROW Budget) - same figures as the site's
             Billing tab cost card (site_money.site_summary)
  Result   - profit / loss on what is invoiced, and expected on the PO value
  Cash     - received less what was paid out (vendor paid + ROW paid)."""

import frappe
from frappe import _
from frappe.utils import flt

from underground.site_money import materials  # 2026-12-18: the site's material, valued - same as the cost card

SITE_FIELDS = ["name", "node_id", "current_stage", "execution_vendor", "po_amount"]  # 2026-12-18: site details shown


def execute(filters=None):
	filters = frappe._dict(filters or {})
	rows = get_rows(filters)  # 2026-12-18: one row per site

	def cur(fieldname, label, width=130):  # 2026-12-18: a money column
		return {"fieldname": fieldname, "label": label, "fieldtype": "Currency", "options": "INR", "width": width}

	columns = [
		{"fieldname": "site", "label": _("Project ID"), "fieldtype": "Link", "options": "UG Site", "width": 150},
		{"fieldname": "node_id", "label": _("Node"), "fieldtype": "Data", "width": 160},
		{"fieldname": "current_stage", "label": _("Stage"), "fieldtype": "Data", "width": 140},
		{"fieldname": "execution_vendor", "label": _("Vendor"), "fieldtype": "Link", "options": "UG Vendor", "width": 130},
		cur("po_value", _("PO Value")),
		cur("invoiced", _("Billed (excl. GST)")),
		cur("received", _("Received")),
		cur("outstanding", _("Outstanding")),
		cur("material", _("Material Used")),
		cur("vendor", _("Vendor Cost")),
		cur("row", _("ROW Cost")),
		cur("total_cost", _("Total Cost")),
		cur("profit", _("Profit / Loss"), 140),
		{"fieldname": "margin_percent", "label": _("Margin %"), "fieldtype": "Percent", "width": 90},
		{"fieldname": "result", "label": _("Result"), "fieldtype": "Data", "width": 110},
		cur("expected_profit", _("Expected Profit (on PO)"), 150),
		cur("paid_out", _("Paid Out (Vendor + ROW)"), 150),
		cur("cash", _("Cash in Hand"), 130),
	]

	def total(field):  # 2026-12-18: sum of a column, for the summary cards
		return sum(flt(r.get(field)) for r in rows)

	def money(label, value, colour):  # 2026-12-18: a money summary card
		return {"label": label, "value": value, "datatype": "Currency", "currency": "INR", "indicator": colour}

	profit, billed = total("profit"), total("invoiced")
	summary = [
		{"label": _("Sites"), "value": len(rows), "datatype": "Int", "indicator": "Blue"},
		money(_("Billed"), billed, "Blue"),
		money(_("Received"), total("received"), "Green"),
		money(_("Outstanding"), total("outstanding"), "Orange" if total("outstanding") else "Gray"),
		money(_("Total Cost"), total("total_cost"), "Orange"),
		money(_("Profit") if profit >= 0 else _("Loss"), profit, "Green" if profit >= 0 else "Red"),
		{"label": _("Margin %"), "value": round(profit / billed * 100, 1) if billed else 0, "datatype": "Percent",
		 "indicator": "Green" if profit >= 0 else "Red"},
	]
	return columns, rows, None, None, summary


def get_rows(filters):
	"""2026-12-18: the sites the user may see (get_list keeps the site access rules), with income, cost and result."""
	conditions = {"is_mobilization": 0}  # 2026-12-18: real sites only
	for key in ("zone", "project_manager", "work_type", "execution_vendor"):  # 2026-12-18: same filters as Site Projection
		if filters.get(key):
			conditions[key] = filters[key]
	if filters.get("site"):
		conditions["name"] = filters.site
	if not filters.get("include_closed"):  # 2026-12-18: truncated / cancelled sites left out unless asked
		conditions["final_ug_status"] = ["not in", ["Truncated", "Cancelled"]]
	sites = frappe.get_list("UG Site", filters=conditions, fields=SITE_FIELDS, order_by="name")
	if not sites:
		return []
	names = [s.name for s in sites]
	invoices = sums("UG Invoice", "ug_site", names, ["basic_amount", "received_total", "outstanding_amount"], {"docstatus": 1})
	vendors = {c.site: c for c in frappe.get_all("UG Vendor Commercial", filters={"site": ["in", names]},
	                                             fields=["site", "projected_cost", "total_paid"])}  # 2026-12-18: vendor cost / paid
	budgets = {b.ug_site: b for b in frappe.get_all("UG ROW Budget", filters={"ug_site": ["in", names]},
	                                                fields=["ug_site", "approved_budget", "amount_paid", "status"])}  # 2026-12-18: ROW

	rows = []
	for s in sites:
		inv = invoices.get(s.name, {})
		ven = vendors.get(s.name) or frappe._dict()
		bud = budgets.get(s.name) or frappe._dict()
		material = sum(flt(m["used_value"]) for m in materials(s.name))  # 2026-12-18: consumed + wastage, valued
		row_cost = flt(bud.approved_budget) if bud.status == "Approved" else 0  # 2026-12-18: only an approved budget counts
		cost = material + flt(ven.projected_cost) + row_cost  # 2026-12-18: the site's total input
		billed, received = flt(inv.get("basic_amount")), flt(inv.get("received_total"))
		profit = billed - cost  # 2026-12-18: on what is invoiced
		paid_out = flt(ven.total_paid) + flt(bud.amount_paid)  # 2026-12-18: cash that went out for the site
		rows.append({
			"site": s.name, "node_id": s.node_id, "current_stage": s.current_stage, "execution_vendor": s.execution_vendor,
			"po_value": flt(s.po_amount), "invoiced": billed, "received": received,
			"outstanding": flt(inv.get("outstanding_amount")), "material": flt(material, 2), "vendor": flt(ven.projected_cost),
			"row": row_cost, "total_cost": flt(cost, 2), "profit": flt(profit, 2),
			"margin_percent": round(profit / billed * 100, 1) if billed else 0,
			"result": (_("Profit") if profit >= 0 else _("Loss")) if billed else _("Not Billed"),  # 2026-12-18: in words
			"expected_profit": flt(flt(s.po_amount) - cost, 2), "paid_out": paid_out, "cash": flt(received - paid_out, 2),
		})
	return rows


def sums(doctype, link, sites, fields, filters):
	"""2026-12-18: {site: {field: sum}} of the documents of a doctype linked to the sites by `link`."""
	out = {}
	for d in frappe.get_all(doctype, filters={link: ["in", sites], **filters}, fields=[link, *fields]):
		row = out.setdefault(d.get(link), {})
		for f in fields:
			row[f] = flt(row.get(f)) + flt(d.get(f))
	return out
