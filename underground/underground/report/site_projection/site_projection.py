# Last edited: 2026-12-01
# Copyright (c) 2026, huda and contributors
"""2026-12-01: Site Projection - per site, what Airtel will pay for the work done (PO value for the length done, capped
at the PO), less the ATC penalties / deductions plus rewards, less the vendor cost and the ROW cost RKBG bears = margin.
Next to it what has really happened: invoiced, received, outstanding, paid to the vendor.

Length used for the revenue, the first one known: ATC civil length > Final Civil Length > Survey Length (+ Extn) > PO.
Penalty: the ATC certificates' Quality + Performance penalties (else the invoices' penalty), plus the penalties / other
deductions Airtel took at payment. Reward: the ATC Performance Reward (else the invoices' reward)."""

import frappe
from frappe import _
from frappe.utils import flt

SITE_FIELDS = ["name", "node_id", "job_id", "work_type", "current_stage", "site_ageing", "po_amount", "po_civil_length",
               "survey_length", "final_civil_length", "row_cost_rkbg"]


def execute(filters=None):
	filters = frappe._dict(filters or {})
	rows = get_rows(filters)

	def cur(fieldname, label, width=120):
		return {"fieldname": fieldname, "label": label, "fieldtype": "Currency", "options": "INR", "width": width}

	def num(fieldname, label, width=95):
		return {"fieldname": fieldname, "label": label, "fieldtype": "Float", "precision": 0, "width": width}

	columns = [
		{"fieldname": "site", "label": _("Project ID"), "fieldtype": "Link", "options": "UG Site", "width": 150},
		{"fieldname": "node_id", "label": _("Node"), "fieldtype": "Data", "width": 140},
		{"fieldname": "job_id", "label": _("Job ID"), "fieldtype": "Data", "width": 85},
		{"fieldname": "work_type", "label": _("Work Type"), "fieldtype": "Data", "width": 95},
		{"fieldname": "current_stage", "label": _("Stage"), "fieldtype": "Data", "width": 150},
		{"fieldname": "site_ageing", "label": _("Ageing (days)"), "fieldtype": "Int", "width": 90},
		num("po_length", _("PO Length (m)")),
		num("billable_length", _("Length Done (m)")),
		{"fieldname": "length_basis", "label": _("Length From"), "fieldtype": "Data", "width": 95},
		cur("po_amount", _("PO Value")),
		cur("revenue", _("Projected Revenue")),
		cur("penalty", _("Penalty / Deductions")),
		cur("reward", _("Reward")),
		cur("net_revenue", _("Net Revenue")),
		cur("vendor_cost", _("Vendor Cost")),
		cur("row_cost", _("ROW Cost (RKBG)")),
		cur("margin", _("Projected Margin"), 130),
		{"fieldname": "margin_percent", "label": _("Margin %"), "fieldtype": "Percent", "width": 85},
		cur("invoiced", _("Invoiced (excl. GST)")),
		cur("received", _("Received")),
		cur("outstanding", _("Outstanding")),
		cur("vendor_paid", _("Paid to Vendor")),
	]

	def total(field):
		return sum(flt(r.get(field)) for r in rows)

	def money(label, value, colour):
		return {"label": label, "value": value, "datatype": "Currency", "currency": "INR", "indicator": colour}

	margin, net = total("margin"), total("net_revenue")
	summary = [
		{"label": _("Sites"), "value": len(rows), "datatype": "Int", "indicator": "Blue"},
		money(_("Projected Revenue"), total("revenue"), "Blue"),
		money(_("Penalty / Deductions"), total("penalty"), "Red" if total("penalty") else "Gray"),
		money(_("Vendor + ROW Cost"), total("vendor_cost") + total("row_cost"), "Orange"),
		money(_("Projected Margin"), margin, "Green" if margin >= 0 else "Red"),
		{"label": _("Margin %"), "value": round(margin / net * 100, 1) if net else 0, "datatype": "Percent",
		 "indicator": "Green" if margin >= 0 else "Red"},
	]
	return columns, rows, None, None, summary


def get_rows(filters):
	conditions = {"is_mobilization": 0}
	for key in ("zone", "project_manager", "work_type", "execution_vendor"):
		if filters.get(key):
			conditions[key] = filters[key]
	if filters.get("site"):
		conditions["name"] = filters.site
	if not filters.get("include_closed"):
		conditions["final_ug_status"] = ["not in", ["Truncated", "Cancelled"]]
	sites = frappe.get_list("UG Site", filters=conditions, fields=SITE_FIELDS, order_by="name")
	if not sites:
		return []
	names = [s.name for s in sites]
	certs = group("UG Billing Certificate", names,
	              ["civil_length", "quality_penalty", "performance_penalty", "performance_reward"], {"docstatus": ["!=", 2]})
	invoices = group("UG Invoice", names, ["basic_amount", "penalty_amount", "reward_amount", "received_total",
	                                       "penalty_deducted", "other_deduction_total", "outstanding_amount"], {"docstatus": 1})
	commercials = {c.site: c for c in frappe.get_all(
		"UG Vendor Commercial", filters={"site": ["in", names]},
		fields=["site", "projected_cost", "row_rate", "row_cost", "total_paid", "extn_length"])}

	rows = []
	for s in sites:
		cert, inv = certs.get(s.name, {}), invoices.get(s.name, {})
		com = commercials.get(s.name) or frappe._dict()
		po_len = flt(s.po_civil_length)
		survey = flt(s.survey_length) + flt(com.extn_length) if flt(s.survey_length) else 0
		basis, length = next(((b, flt(v)) for b, v in ((_("ATC"), cert.get("civil_length")), (_("Final Civil"), s.final_civil_length),
		                                               (_("Survey"), survey), (_("PO"), po_len)) if flt(v)), ("", 0))
		share = min(length / po_len, 1) if po_len else (1 if length else 0)
		revenue = flt(s.po_amount) * share
		atc_penalty = flt(cert.get("quality_penalty")) + flt(cert.get("performance_penalty"))
		penalty = ((atc_penalty or flt(inv.get("penalty_amount"))) + flt(inv.get("penalty_deducted"))
		           + flt(inv.get("other_deduction_total")))
		reward = flt(cert.get("performance_reward")) or flt(inv.get("reward_amount"))
		net = revenue - penalty + reward
		# ROW: what RKBG pays - the commercial's ROW rate x length when given, else RKBG's share on the ROW applications
		row_cost = flt(com.row_cost) if flt(com.row_rate) else flt(s.row_cost_rkbg)
		vendor = flt(com.projected_cost)
		margin = net - vendor - row_cost
		rows.append({
			"site": s.name, "node_id": s.node_id, "job_id": s.job_id, "work_type": s.work_type,
			"current_stage": s.current_stage, "site_ageing": s.site_ageing, "po_length": po_len,
			"billable_length": length, "length_basis": basis, "po_amount": flt(s.po_amount), "revenue": revenue,
			"penalty": penalty, "reward": reward, "net_revenue": net, "vendor_cost": vendor, "row_cost": row_cost,
			"margin": margin, "margin_percent": round(margin / net * 100, 1) if net else 0,
			"invoiced": flt(inv.get("basic_amount")), "received": flt(inv.get("received_total")),
			"outstanding": flt(inv.get("outstanding_amount")), "vendor_paid": flt(com.total_paid),
			"over_po": bool(po_len and length > po_len),
		})
	return rows


def group(doctype, sites, fields, filters):
	"""{site: {field: sum}} of a UG document linked to the site by ug_site."""
	out = {}
	for d in frappe.get_all(doctype, filters={"ug_site": ["in", sites], **filters}, fields=["ug_site", *fields]):
		row = out.setdefault(d.ug_site, {})
		for f in fields:
			row[f] = flt(row.get(f)) + flt(d.get(f))
	return out
