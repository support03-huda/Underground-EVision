# Last edited: 2026-12-24  (PO Length column - the PO / LA PO length, was Survey Length; 2026-11-25)
# Copyright (c) 2026, huda and contributors
# 2026-11-25: Vendor Cost Projection - the client's cost projection sheet, one row per site commercial.

from frappe import _
from frappe.utils import flt

from underground.vendor_billing import projection_rows, setting, TOP


def execute(filters=None):
	pct = {name: setting(field, default) for name, field, default in TOP}

	def cur(fieldname, label, width=120):
		return {"fieldname": fieldname, "label": label, "fieldtype": "Currency", "options": "INR", "width": width}

	def num(fieldname, label, width=100):
		return {"fieldname": fieldname, "label": label, "fieldtype": "Float", "width": width}

	columns = [
		{"fieldname": "name", "label": _("Commercial"), "fieldtype": "Link", "options": "UG Vendor Commercial", "width": 150},
		{"fieldname": "po_number", "label": _("PO No"), "fieldtype": "Data", "width": 110},
		{"fieldname": "po_unit", "label": _("Unit"), "fieldtype": "Data", "width": 60},
		num("po_qty", _("Qty"), 80), cur("po_rate", _("Rate")), cur("po_amount", _("PO Amount")),
		{"fieldname": "work_type", "label": _("Work Type"), "fieldtype": "Data", "width": 100},
		{"fieldname": "zone", "label": _("Area"), "fieldtype": "Data", "width": 90},
		{"fieldname": "district", "label": _("Location"), "fieldtype": "Data", "width": 100},
		{"fieldname": "job_id", "label": _("JOB ID"), "fieldtype": "Data", "width": 110},
		{"fieldname": "vendor", "label": _("Vendor"), "fieldtype": "Link", "options": "UG Vendor", "width": 120},
		{"fieldname": "approval_status", "label": _("Rate Approval"), "fieldtype": "Data", "width": 120},  # 2026-11-25
		num("survey_length", _("PO Length")), num("extn_length", _("Extn Length")), num("total_length", _("Total Length")),  # 2026-12-24: PO / LA PO length
		cur("vendor_rate", _("Vendor Rate"), 100), cur("projected_cost", _("Projection for completion"), 140),
		cur("row_rate", _("ROW Rate"), 90), cur("row_cost", _("ROW Cost")), cur("row_paid", _("ROW Paid")),
		cur("row_balance", _("Balance ROW Amount")),
		cur("payable_after_mobilisation", _("Payable Amount From Projection Cost"), 150),
		cur("mobilisation_amount", _("Mobilisation {0}%").format(f"{pct['Mobilisation']:g}")),
		cur("execution_eligible", _("Eligibility {0}% (Execution)").format(f"{pct['Execution']:g}"), 140),
		cur("route_offer_eligible", _("Eligibility {0}% (Route Offer)").format(f"{pct['Route Offer (FF1)']:g}"), 140),
		cur("atc_eligible", _("Eligibility {0}% (ATC & MRS)").format(f"{pct['ATC (MRS)']:g}"), 140),
		cur("total_paid", _("Paid Amount")), cur("balance_amount", _("Balance Amount")),
		cur("can_request_now", _("Can Request Now")),
		{"fieldname": "ff1_status", "label": _("FF1 Capturing Status"), "fieldtype": "Data", "width": 110},
		num("civil_length", _("Civil Length")), cur("billing_amount", _("100% Billing Amount"), 130),
		cur("pnl", _("P&L"), 120),
	]
	rows = projection_rows(filters)
	total = lambda f: sum(flt(r.get(f)) for r in rows)
	summary = [
		{"label": _("Sites"), "value": len(rows), "datatype": "Int", "indicator": "Blue"},
		{"label": _("Projected Vendor Cost"), "value": total("projected_cost"), "datatype": "Currency", "currency": "INR", "indicator": "Blue"},
		{"label": _("Paid to Vendors"), "value": total("total_paid"), "datatype": "Currency", "currency": "INR", "indicator": "Green"},
		{"label": _("Balance"), "value": total("balance_amount"), "datatype": "Currency", "currency": "INR", "indicator": "Orange"},
		{"label": _("Can Request Now"), "value": total("can_request_now"), "datatype": "Currency", "currency": "INR", "indicator": "Purple"},
		{"label": _("P&L"), "value": total("pnl"), "datatype": "Currency", "currency": "INR",
		 "indicator": "Green" if total("pnl") >= 0 else "Red"},
	]
	return columns, rows, None, None, summary
