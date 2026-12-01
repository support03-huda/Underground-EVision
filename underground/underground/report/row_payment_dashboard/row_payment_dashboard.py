# Last edited: 2026-12-01
# Copyright (c) 2026, huda and contributors
"""2026-12-01: ROW Payment Dashboard - the Airtel ROW payment sheet (Evision - Payment dashboard_ROW.xlsx) from the
ROW Applications, in the sheet's column order, with the ageing slabs; Export gives the same layout in Excel."""

import frappe
from frappe import _
from frappe.utils import flt

# (field, sheet heading, type, width); "site." = from the UG Site
COLUMNS = [
	("ticket_no", "TICKET", "Data", 90), ("row_no", "ROW NO", "Data", 80),
	("dn_acceptance_date", "FINAL DN ACCEPTANCE DATE", "Date", 110), ("mail_received_on", "MAIL RECEIVED DATE/TICKET DATE", "Datetime", 140),
	("sent_for_nfa_date", "SENT FOR NFA CREATION", "Date", 110), ("nfa_status", "NFA APPROVED & HOLD REASON", "Data", 120),
	("payment_month", "MONTH", "Data", 70), ("nfa_number", "NFA NUMBER", "Data", 150), ("enfa_creation_date", "ENFA CREATION DATE", "Date", 110),
	("cost_model", "RCM/FCM", "Data", 70), ("row_spoc", "ROW SPOC TO PROCESS", "Data", 110), ("minor_category", "MINOR CATEGORY", "Data", 150),
	("business_unit", "BUSINESS UNIT", "Data", 140), ("circle", "CIRCLE", "Data", 60), ("city", "CITY", "Data", 90),
	("site.work_type", "LM/BB/FTTH", "Data", 70), ("execution_type", "EXECUTION TYPE (UG/OH)", "Data", 80),
	("delay_reason", "REASON FOR DELAY (>2 DAYS)", "Data", 160), ("application_no", "APPLICATION NUMBER", "Data", 170),
	("application_date", "ROW APPLICATION DATE", "Date", 110), ("demand_note_no", "DEMAND NOTE REFERENCE NUMBER", "Data", 150),
	("demand_note_date", "DEMAND NOTE DATE", "Date", 110), ("section_length_m", "SECTION LENGTH (MTR)", "Float", 90),
	("total_route_m", "TOTAL ROUTE (MTR)", "Float", 90), ("rate_per_m", "RATE/MTR - CURRENT DN (UG/OH)", "Currency", 100),
	("non_refundable_cost", "NON REFUNDABLE COST (AMOUNT TO PROCESS)", "Currency", 130), ("cost_category", "COST CATEGORY 1", "Data", 130),
	("authority_type", "AUTHORITY", "Data", 100), ("beneficiary_name", "BENEFICIARY NAME", "Data", 170),
	("airtel_payment_mode", "MODE OF PAYMENT (DD/ONLINE-URL/ONLINE-NEFT/BHARATKOSH)", "Data", 110),
	("beneficiary_account_no", "A/C NO", "Data", 130), ("beneficiary_ifsc", "IFSC CODE", "Data", 110),
	("printing_location", "PRINTING LOCATION", "Data", 90), ("supplier_code", "SUPPLIER CODE (IF TEAM HAVE)", "Data", 90),
	("supplier_site", "SUPPLIER SITE NAME (IF TEAM HAVE)", "Data", 100), ("locator_code", "LOCATOR CODE", "Data", 170),
	("site.po_number", "PO NO.", "Data", 90), ("business_nfa_no", "BUSINESS NFA NUMBER (APPROVED CAF)", "Data", 150),
	("site.route", "ROUTE NAME (AS PER CWIP)", "Data", 150), ("section_name", "SECTION NAME FOR ROW (AS PER CWIP)", "Data", 150),
	("site.job_id", "JOB ID", "Data", 80), ("site.cwip_id", "CWIP ID", "Data", 100), ("node_id", "NODE ID", "Data", 100),
	("non_refundable_cost", "TOTAL NON REFUNDABLE AMOUNT", "Currency", 120), ("gst_amount", "TOTAL GST AMOUNT", "Currency", 100),
	("bg_amount", "BG AMOUNT", "Currency", 100), ("sd_amount", "SD AMOUNT", "Currency", 100),
	("total_refundable", "TOTAL REFUNDABLE AMOUNT (SD+BG)", "Currency", 120), ("total_dn_amount", "TOTAL DN AMOUNT", "Currency", 120),
	("user_form_date", "ENTRY IN USER FORM", "Date", 100), ("supplier_request_no", "SUPPLIER REQUEST NO", "Data", 120),
	("ticket_remarks", "TICKET NUMBER IF RAISED", "Data", 160), ("phd_date", "PHD DATE", "Date", 100),
	("sent_to_circle_rush", "SEND TO CIRCLE RUSH", "Datetime", 140), ("received_from_circle_rush", "RECEIVE FROM CIRCLE RUSH", "Datetime", 140),
	("voucher_no", "VOUCHER NUMBER", "Data", 90), ("bar_code", "BAR CODE", "Data", 90), ("airtel_invoice_no", "INVOICE NO", "Data", 110),
	("payment_date", "PAYMENT DATE", "Date", 100), ("document_no", "DOCUMENT NO", "Data", 110),
	("hold_delay_reason", "HOLD/ DELAY REASON", "Data", 150), ("airtel_payment_status", "FINAL STATUS", "Data", 110),
	("working_days", "WORKING DAYS", "Int", 80), ("ageing_slab", "AGEING", "Data", 100),
	("cdh_approval_date", "CDH APPROVAL DATE", "Date", 100), ("cto_approval_date", "CTO APPROVAL DATE", "Date", 100),
	("restoration_utr", "RESTORATION UTR", "Data", 120), ("sd_request_id", "SD REQUEST ID", "Data", 100),
	("sd_invoice_no", "SD INVOICE NO.", "Data", 100), ("sd_payment_date", "SD PAYMENT DATE", "Date", 100),
	("sd_utr", "SD UTR NO", "Data", 110), ("airtel_sd_status", "SD STATUS", "Data", 90), ("bg_request_id", "BG REQUEST ID", "Data", 100),
	("bg_handover_date", "BG HANDOVER DATE", "Date", 100), ("airtel_bg_status", "BG STATUS", "Data", 120),
	("airtel_permission_status", "PERMISSION STATUS", "Data", 120), ("permission_date", "PERMISSION DATE", "Date", 100),
	("payment_ageing_days", "AGEING FOR ROW PAYMENT", "Int", 90), ("final_remark", "FINAL REMARK", "Data", 160),
	("special_remark", "SPECIAL REMARK", "Data", 160), ("name", "ROW APPLICATION", "Link/ROW Application", 130),
	("ug_site", "UG SITE", "Link/UG Site", 140),
]
SITE_FIELDS = ("work_type", "po_number", "route", "job_id", "cwip_id")


def execute(filters=None):
	filters = frappe._dict(filters or {})
	columns = []
	for i, (field, label, ftype, width) in enumerate(COLUMNS):
		col = {"fieldname": f"c{i}", "label": _(label), "width": width}
		if ftype.startswith("Link/"):
			col.update(fieldtype="Link", options=ftype[5:])
		elif ftype == "Currency":
			col.update(fieldtype="Currency", options="INR")
		else:
			col["fieldtype"] = ftype
		columns.append(col)
	conditions = {}
	for key in ("airtel_payment_status", "ageing_slab", "row_spoc", "ug_site", "authority_type"):
		if filters.get(key):
			conditions[key] = filters[key]
	if filters.get("from_date") and filters.get("to_date"):
		conditions["dn_acceptance_date"] = ["between", [filters.from_date, filters.to_date]]
	elif filters.get("from_date"):
		conditions["dn_acceptance_date"] = [">=", filters.from_date]
	elif filters.get("to_date"):
		conditions["dn_acceptance_date"] = ["<=", filters.to_date]
	if not filters.get("include_without_payment"):
		conditions["airtel_payment_status"] = conditions.get("airtel_payment_status") or ["is", "set"]
	own = sorted({c[0] for c in COLUMNS if not c[0].startswith("site.")})
	apps = frappe.get_list("ROW Application", filters=conditions, fields=own, order_by="dn_acceptance_date asc, name asc")
	sites = {s.name: s for s in frappe.get_all("UG Site", filters={"name": ["in", list({a.ug_site for a in apps}) or ["-"]]},
	                                            fields=["name", *SITE_FIELDS])}
	data = []
	for a in apps:
		s = sites.get(a.ug_site) or frappe._dict()
		data.append({f"c{i}": (s.get(f[5:]) if f.startswith("site.") else a.get(f)) for i, (f, *_rest) in enumerate(COLUMNS)})
	return columns, data, None, chart(apps), summary(apps)


def chart(apps):
	labels = ["0 to 7 Days", "8 to 10 Days", "11 to 15 Days", ">15 Days"]
	done = [sum(1 for a in apps if a.ageing_slab == l and a.airtel_payment_status == "Payment Done") for l in labels]
	pending = [sum(1 for a in apps if a.ageing_slab == l and a.airtel_payment_status != "Payment Done") for l in labels]
	return {"data": {"labels": labels, "datasets": [{"name": _("Payment Done"), "values": done},
	                                                 {"name": _("Pending"), "values": pending}]},
	        "type": "bar", "barOptions": {"stacked": 1}, "colors": ["#30A66D", "#E8A33D"]}


def summary(apps):
	done = [a for a in apps if a.airtel_payment_status == "Payment Done"]
	pending = [a for a in apps if a.airtel_payment_status not in ("Payment Done", "Cancelled")]
	money = lambda v: {"value": v, "datatype": "Currency", "currency": "INR"}  # noqa: E731
	avg = round(sum(a.payment_ageing_days or 0 for a in done) / len(done), 1) if done else 0
	return [
		{"label": _("ROW Payments"), "value": len(apps), "datatype": "Int", "indicator": "Blue"},
		{"label": _("Total DN Amount"), **money(sum(flt(a.total_dn_amount) for a in apps)), "indicator": "Blue"},
		{"label": _("Paid"), **money(sum(flt(a.total_dn_amount) for a in done)), "indicator": "Green"},
		{"label": _("Pending"), "value": len(pending), "datatype": "Int", "indicator": "Orange" if pending else "Green"},
		{"label": _("Over 15 Days"), "value": sum(1 for a in apps if a.ageing_slab == ">15 Days"), "datatype": "Int",
		 "indicator": "Red"},
		{"label": _("Avg. Days to Pay"), "value": avg, "datatype": "Float", "indicator": "Gray"},
	]
