# Last edited: 2026-11-28
# Copyright (c) 2026, huda and contributors
"""Billing & Collection — the client's management reports in one place (pick the View):
Job ID-wise Billing & Collection, PO-wise Invoice Summary, Monthly Invoicing vs Payment Received,
Outstanding Payment Ageing, Retention Due, Penalty & Reward, Project Manager-wise Billing Status,
Operationally Closed but Financially Open. Uses the user's permissions on UG Site / UG Invoice."""

import frappe
from frappe import _
from frappe.utils import flt, getdate, today

VIEWS = ["Job ID-wise", "PO-wise", "Monthly", "Outstanding Ageing", "Retention Due", "Penalty & Reward",
         "Project Manager-wise", "Closed but Financially Open"]


def execute(filters=None):
	f = frappe._dict(filters or {})
	view = f.view or "Job ID-wise"
	site_filters = {k: v for k, v in {"zone": f.zone, "project_manager": f.project_manager, "name": f.ug_site}.items() if v}
	site_filters["is_mobilization"] = 0
	sites = {s.name: s for s in frappe.get_list(
		"UG Site", filters=site_filters, limit_page_length=0,
		fields=["name", "job_id", "node_id", "node_name", "zone", "project_manager", "po_number", "po_amount",
		        "operational_status", "financial_status", "financial_closure_date", "billed_percent"])}
	inv_filters = {"docstatus": 1, "ug_site": ["in", list(sites) or [""]]}
	if f.from_date and f.to_date:
		inv_filters["invoice_date"] = ["between", [f.from_date, f.to_date]]
	elif f.from_date:
		inv_filters["invoice_date"] = [">=", f.from_date]
	elif f.to_date:
		inv_filters["invoice_date"] = ["<=", f.to_date]
	invoices = frappe.get_list(
		"UG Invoice", filters=inv_filters, limit_page_length=0,
		fields=["name", "invoice_no", "invoice_date", "ug_site", "job_id", "certificate_type", "airtel_po", "po_number",
		        "po_revision", "basic_amount", "grand_total", "penalty_amount", "reward_amount", "received_total", "tds_total",
		        "penalty_deducted", "reward_total", "other_deduction_total", "outstanding_amount", "retention_amount",
		        "retention_due_date", "retention_released", "retention_balance", "portal_status", "portal_submitted_on",
		        "payment_status", "status", "last_payment_date", "bill_percent"])
	handler = {
		"Job ID-wise": job_wise, "PO-wise": po_wise, "Monthly": monthly, "Outstanding Ageing": ageing,
		"Retention Due": retention, "Penalty & Reward": penalty_reward, "Project Manager-wise": pm_wise,
		"Closed but Financially Open": closed_open,
	}[view]
	cols, rows, message, chart, summary = handler(sites, invoices)
	# 2026-11-24: every view gets a chart and summary cards on top (Frappe UI report look)
	return cols, rows, message, chart or view_chart(view, rows), summary or view_summary(view, rows)


BLUE, GREEN, AMBER, RED, VIOLET, TEAL = "#2a78d6", "#1baf7a", "#eda100", "#e34948", "#6250d6", "#0f9d8a"
CHART_ROWS = 15


def view_chart(view, rows):
	"""2026-11-24: a chart for the views that had none (biggest rows first, at most CHART_ROWS bars)."""
	if not rows:
		return None

	def bars(label_of, sets, colors, stacked=0, key=None, chart_type="bar"):
		top = sorted(rows, key=key or (lambda r: 0))[:CHART_ROWS]
		return {"data": {"labels": [str(label_of(r) or "-") for r in top],
		                 "datasets": [{"name": name, "values": [flt(get(r), 2) for r in top]} for name, get in sets]},
		        "type": chart_type, "colors": colors, "barOptions": {"stacked": stacked}, "fieldtype": "Currency"}

	if view in ("Job ID-wise", "Closed but Financially Open"):
		return bars(lambda r: r["job_id"] or r["ug_site"],
		            [(_("Received"), lambda r: r["received"]), (_("Outstanding"), lambda r: r["outstanding"])],
		            [GREEN, AMBER], 1, key=lambda r: -r["invoiced_total"])
	if view == "PO-wise":
		return bars(lambda r: r["po_number"],
		            [(_("Invoiced (excl. GST)"), lambda r: r["invoiced_basic"]), (_("Left to Bill"), lambda r: max(r["balance_to_bill"], 0))],
		            [BLUE, AMBER], 1, key=lambda r: -r["po_value"])
	if view == "Project Manager-wise":
		return bars(lambda r: r["project_manager"],
		            [(_("Invoiced"), lambda r: r["invoiced_total"]), (_("Received"), lambda r: r["received"]),
		             (_("Outstanding"), lambda r: r["outstanding"])], [BLUE, GREEN, AMBER], key=lambda r: -r["invoiced_total"])
	if view == "Outstanding Ageing":
		labels = ["0-30", "31-60", "61-90", "91-180", "180+"]
		return {"data": {"labels": [f"{l} days" for l in labels],
		                 "datasets": [{"name": _("Outstanding"), "values": [flt(sum(r[l] for r in rows), 2) for l in labels]}]},
		        "type": "bar", "colors": [AMBER], "fieldtype": "Currency"}
	if view == "Retention Due":
		due = sum(r["retention_balance"] for r in rows if r["due"] == "Due")
		later = sum(r["retention_balance"] for r in rows if r["due"] != "Due")
		released = sum(r["retention_released"] for r in rows)
		return {"data": {"labels": [_("Due now"), _("Not due yet"), _("Released")],
		                 "datasets": [{"values": [flt(due, 2), flt(later, 2), flt(released, 2)]}]},
		        "type": "donut", "colors": [RED, VIOLET, GREEN], "fieldtype": "Currency"}
	if view == "Penalty & Reward":
		return bars(lambda r: r["job_id"] or r["ug_site"],
		            [(_("Penalty"), lambda r: r["penalty_on_invoice"] + r["penalty_on_payment"]),
		             (_("Reward"), lambda r: r["reward"] + r["reward_on_invoice"])],
		            [RED, VIOLET], key=lambda r: -(r["penalty_on_invoice"] + r["penalty_on_payment"] + r["reward"] + r["reward_on_invoice"]))
	return None


def view_summary(view, rows):
	"""2026-11-24: summary cards for the views that had none."""
	tot = lambda k: flt(sum(flt(r.get(k)) for r in rows), 2)
	if view == "Monthly":
		invoiced, received = tot("invoiced"), tot("received")
		return [{"label": _("Invoiced"), "value": invoiced, "datatype": "Currency", "indicator": "Blue"},
		        {"label": _("Received"), "value": received, "datatype": "Currency", "indicator": "Green"},
		        {"label": _("Unpaid"), "value": flt(invoiced - received, 2), "datatype": "Currency", "indicator": "Orange"},
		        {"label": _("Realization"), "value": flt(received / invoiced * 100, 1) if invoiced else 0, "datatype": "Percent"}]
	if view == "Penalty & Reward":
		penalty = tot("penalty_on_invoice") + tot("penalty_on_payment")
		reward = tot("reward") + tot("reward_on_invoice")
		return [{"label": _("Penalty (on invoice)"), "value": tot("penalty_on_invoice"), "datatype": "Currency", "indicator": "Red"},
		        {"label": _("Penalty (on payment)"), "value": tot("penalty_on_payment"), "datatype": "Currency", "indicator": "Red"},
		        {"label": _("Reward"), "value": reward, "datatype": "Currency", "indicator": "Green"},
		        {"label": _("TDS"), "value": tot("tds"), "datatype": "Currency"},
		        {"label": _("Other Deductions"), "value": tot("other"), "datatype": "Currency", "indicator": "Orange"},
		        {"label": _("Net (reward - penalties)"), "value": flt(reward - penalty - tot("other"), 2), "datatype": "Currency",
		         "indicator": "Green" if reward >= penalty else "Red"}]
	return None


def C(fieldname, label, fieldtype="Data", width=110, options=None):
	col = {"fieldname": fieldname, "label": _(label), "fieldtype": fieldtype, "width": width}
	if options:
		col["options"] = options
	return col


MONEY = ["po_value", "atoc_billed", "atc_billed", "invoiced_basic", "invoiced_total", "received", "deductions", "rewards",
         "retention", "outstanding"]


def by_site(sites, invoices):
	out = {}
	for name, s in sites.items():
		out[name] = {"ug_site": name, "job_id": s.job_id, "node_id": s.node_id, "site_name": s.node_name, "zone": s.zone,
		             "project_manager": s.project_manager, "po_number": s.po_number, "po_value": flt(s.po_amount),
		             "operational_status": s.operational_status, "financial_status": s.financial_status or "Open",
		             "billed_percent": flt(s.billed_percent), "atoc_billed": 0, "atc_billed": 0, "invoiced_basic": 0,
		             "invoiced_total": 0, "received": 0, "deductions": 0, "rewards": 0, "retention": 0, "outstanding": 0,
		             "invoices": 0}
	for i in invoices:
		r = out.get(i.ug_site)
		if not r:
			continue
		r["invoices"] += 1
		r["atc_billed"] += flt(i.basic_amount)  # 2026-11-28: ATC only
		r["invoiced_basic"] += flt(i.basic_amount)
		r["invoiced_total"] += flt(i.grand_total)
		r["received"] += flt(i.received_total)
		r["deductions"] += flt(i.penalty_amount) + flt(i.penalty_deducted) + flt(i.tds_total) + flt(i.other_deduction_total)
		r["rewards"] += flt(i.reward_total)
		r["retention"] += flt(i.retention_balance)
		r["outstanding"] += flt(i.outstanding_amount)
	for r in out.values():
		r["realization"] = flt(r["received"] / r["invoiced_total"] * 100, 1) if r["invoiced_total"] else 0
	return out


def job_columns():
	return [
		C("job_id", "Job ID", width=95), C("ug_site", "Project ID", "Link", 135, "UG Site"), C("node_id", "Node ID", width=90),
		C("site_name", "Site Name", width=120), C("project_manager", "Project Manager", "Link", 120, "Employee"),
		C("po_number", "PO No", width=95), C("po_value", "PO Value", "Currency", 115), C("billed_percent", "Billed %", "Percent", 80),
		C("atc_billed", "ATC Billed", "Currency", 110),
		C("invoiced_total", "Invoiced (incl. GST)", "Currency", 130), C("received", "Received", "Currency", 115),
		C("deductions", "Deductions", "Currency", 105), C("rewards", "Rewards", "Currency", 95),
		C("retention", "Retention Outstanding", "Currency", 125), C("outstanding", "Outstanding", "Currency", 120),
		C("realization", "Realization %", "Percent", 95), C("operational_status", "Operational", width=95),
		C("financial_status", "Financial", width=120),
	]


def money_summary(rows):
	tot = lambda k: sum(flt(r.get(k)) for r in rows)
	received, invoiced = tot("received"), tot("invoiced_total")
	return [
		{"label": _("Invoiced"), "value": invoiced, "datatype": "Currency"},
		{"label": _("Received"), "value": received, "datatype": "Currency", "indicator": "Green"},
		{"label": _("Outstanding"), "value": tot("outstanding"), "datatype": "Currency", "indicator": "Orange"},
		{"label": _("Retention Outstanding"), "value": tot("retention"), "datatype": "Currency"},
		{"label": _("Realization"), "value": flt(received / invoiced * 100, 1) if invoiced else 0, "datatype": "Percent"},
	]


def job_wise(sites, invoices):
	rows = [r for r in by_site(sites, invoices).values() if r["invoices"] or r["operational_status"] == "Completed"]
	rows.sort(key=lambda r: -r["outstanding"])
	return job_columns(), rows, None, None, money_summary(rows)


def closed_open(sites, invoices):
	rows = [r for r in by_site(sites, invoices).values()
	        if r["operational_status"] == "Completed" and r["financial_status"] != "Financially Closed"]
	rows.sort(key=lambda r: -r["outstanding"])
	return job_columns(), rows, None, None, money_summary(rows)


def pm_wise(sites, invoices):
	jobs = by_site(sites, invoices)
	out = {}
	for r in jobs.values():
		pm = r["project_manager"] or _("(No PM)")
		row = out.setdefault(pm, {"project_manager": pm, "jobs": 0, "completed": 0, "financially_closed": 0,
		                          **{k: 0 for k in MONEY}})
		row["jobs"] += 1
		row["completed"] += int(r["operational_status"] == "Completed")
		row["financially_closed"] += int(r["financial_status"] == "Financially Closed")
		for k in MONEY:
			row[k] += r[k]
	rows = sorted(out.values(), key=lambda r: -r["outstanding"])
	for r in rows:
		r["realization"] = flt(r["received"] / r["invoiced_total"] * 100, 1) if r["invoiced_total"] else 0
	cols = [C("project_manager", "Project Manager", width=150), C("jobs", "Jobs", "Int", 60), C("completed", "Completed", "Int", 85),
	        C("financially_closed", "Fin. Closed", "Int", 85), C("po_value", "PO Value", "Currency", 120),
	        C("invoiced_total", "Invoiced", "Currency", 120), C("received", "Received", "Currency", 120),
	        C("retention", "Retention Outstanding", "Currency", 130), C("outstanding", "Outstanding", "Currency", 120),
	        C("realization", "Realization %", "Percent", 95)]
	return cols, rows, None, None, money_summary(rows)


def po_wise(sites, invoices):
	out = {}
	for i in invoices:
		key = (i.po_number or i.airtel_po or "-", i.po_revision or "0")
		s = sites.get(i.ug_site) or {}
		row = out.setdefault(key, {"po_number": key[0], "po_revision": key[1], "job_id": i.job_id, "ug_site": i.ug_site,
		                           "po_value": flt(s.get("po_amount")), "invoices": 0, "invoiced_basic": 0, "invoiced_total": 0,
		                           "received": 0, "outstanding": 0, "invoice_nos": []})
		row["invoices"] += 1
		row["invoiced_basic"] += flt(i.basic_amount)
		row["invoiced_total"] += flt(i.grand_total)
		row["received"] += flt(i.received_total)
		row["outstanding"] += flt(i.outstanding_amount)
		row["invoice_nos"].append(i.invoice_no or i.name)
	rows = []
	for r in out.values():
		r["invoice_nos"] = ", ".join(r["invoice_nos"])
		r["balance_to_bill"] = flt(r["po_value"] - r["invoiced_basic"], 2)
		rows.append(r)
	cols = [C("po_number", "PO No", width=110), C("po_revision", "Rev", width=55), C("job_id", "Job ID", width=95),
	        C("ug_site", "Project ID", "Link", 135, "UG Site"), C("po_value", "PO Value", "Currency", 120),
	        C("invoices", "Invoices", "Int", 70), C("invoiced_basic", "Invoiced (excl. GST)", "Currency", 135),
	        C("balance_to_bill", "Left to Bill", "Currency", 115), C("invoiced_total", "Invoiced (incl. GST)", "Currency", 135),
	        C("received", "Received", "Currency", 115), C("outstanding", "Outstanding", "Currency", 115),
	        C("invoice_nos", "Invoice Nos", width=220)]
	return cols, rows, None, None, money_summary(rows)


def monthly(sites, invoices):
	out = {}
	for i in invoices:
		key = getdate(i.invoice_date).strftime("%Y-%m") if i.invoice_date else "-"
		out.setdefault(key, {"month": key, "invoiced": 0, "received": 0})["invoiced"] += flt(i.grand_total)
	receipts = frappe.db.sql(
		"""select date_format(r.receipt_date, '%%Y-%%m') as m, sum(a.amount) from `tabUG Payment Allocation` a
		join `tabUG Payment Receipt` r on r.name = a.parent
		where r.docstatus = 1 and a.parenttype = 'UG Payment Receipt' and a.invoice in %(inv)s group by m""",
		{"inv": [i.name for i in invoices] or [""]},
	)
	for m, amount in receipts:
		out.setdefault(m, {"month": m, "invoiced": 0, "received": 0})["received"] += flt(amount)
	rows = sorted(out.values(), key=lambda r: r["month"])
	running = 0
	for r in rows:
		running += r["invoiced"] - r["received"]
		r["gap"] = flt(running, 2)
	cols = [C("month", "Month", width=90), C("invoiced", "Invoiced (incl. GST)", "Currency", 150),
	        C("received", "Payment Received", "Currency", 150), C("gap", "Cumulative Unpaid", "Currency", 150)]
	chart = {"data": {"labels": [r["month"] for r in rows], "datasets": [
		{"name": _("Invoiced"), "values": [r["invoiced"] for r in rows]},
		{"name": _("Received"), "values": [r["received"] for r in rows]}]}, "type": "bar", "colors": ["#2a78d6", "#1baf7a"]}
	return cols, rows, None, chart, None


def ageing(sites, invoices):
	day = getdate(today())
	buckets = [("0-30", 0, 30), ("31-60", 31, 60), ("61-90", 61, 90), ("91-180", 91, 180), ("180+", 181, 10**6)]
	rows = []
	for i in invoices:
		due_now = flt(i.outstanding_amount) - flt(i.retention_balance)
		if due_now <= 1:
			continue
		start = getdate(i.portal_submitted_on or i.invoice_date)
		days = (day - start).days
		row = {"invoice": i.name, "invoice_no": i.invoice_no, "job_id": i.job_id, "ug_site": i.ug_site,
		       "invoice_date": i.invoice_date, "submitted_on": i.portal_submitted_on, "days": days,
		       "outstanding": flt(due_now, 2), "last_payment": i.last_payment_date, "status": i.status}
		for label, lo, hi in buckets:
			row[label] = flt(due_now, 2) if lo <= days <= hi else 0
		rows.append(row)
	rows.sort(key=lambda r: -r["days"])
	cols = [C("invoice", "Invoice", "Link", 120, "UG Invoice"), C("invoice_no", "Invoice No", width=125),
	        C("job_id", "Job ID", width=90), C("ug_site", "Project ID", "Link", 130, "UG Site"),
	        C("invoice_date", "Invoice Date", "Date", 95), C("submitted_on", "On Portal", "Date", 95), C("days", "Days", "Int", 60),
	        C("outstanding", "Outstanding (excl. retention)", "Currency", 150)] + \
	       [C(label, f"{label} days", "Currency", 105) for label, _lo, _hi in buckets] + \
	       [C("last_payment", "Last Payment", "Date", 100), C("status", "Status", width=95)]
	summary = [{"label": f"{label} days", "value": sum(r[label] for r in rows), "datatype": "Currency",
	            "indicator": "Red" if lo > 60 else "Orange" if lo > 30 else "Green"} for label, lo, _hi in buckets]
	return cols, rows, None, None, summary


def retention(sites, invoices):
	day = getdate(today())
	rows = [{"invoice": i.name, "invoice_no": i.invoice_no, "job_id": i.job_id, "ug_site": i.ug_site,
	         "retention_amount": flt(i.retention_amount), "retention_due_date": i.retention_due_date,
	         "retention_released": flt(i.retention_released), "retention_balance": flt(i.retention_balance),
	         "due": "Due" if i.retention_due_date and getdate(i.retention_due_date) <= day else "Not yet"}
	        for i in invoices if flt(i.retention_amount)]
	rows.sort(key=lambda r: (r["retention_due_date"] or getdate("2999-01-01")))
	cols = [C("invoice", "Invoice", "Link", 120, "UG Invoice"), C("invoice_no", "Invoice No", width=125), C("job_id", "Job ID", width=90),
	        C("ug_site", "Project ID", "Link", 130, "UG Site"), C("retention_amount", "Retention", "Currency", 115),
	        C("retention_due_date", "Due Date", "Date", 95), C("retention_released", "Released", "Currency", 115),
	        C("retention_balance", "Balance", "Currency", 115), C("due", "Due Now", width=80)]
	summary = [{"label": _("Retention held"), "value": sum(r["retention_balance"] for r in rows), "datatype": "Currency"},
	           {"label": _("Due now"), "value": sum(r["retention_balance"] for r in rows if r["due"] == "Due"),
	            "datatype": "Currency", "indicator": "Red"}]
	return cols, rows, None, None, summary


def penalty_reward(sites, invoices):
	rows = [{"invoice": i.name, "invoice_no": i.invoice_no, "job_id": i.job_id, "ug_site": i.ug_site,
	         "penalty_on_invoice": flt(i.penalty_amount), "penalty_on_payment": flt(i.penalty_deducted), "tds": flt(i.tds_total),
	         "other": flt(i.other_deduction_total), "reward": flt(i.reward_total),
	         # 2026-11-24: reward added on the invoice counts too
	         "reward_on_invoice": flt(i.reward_amount),
	         "net": flt(i.reward_total) + flt(i.reward_amount) - flt(i.penalty_amount) - flt(i.penalty_deducted)
	         - flt(i.other_deduction_total)}
	        for i in invoices if flt(i.penalty_amount) or flt(i.penalty_deducted) or flt(i.reward_total) or flt(i.other_deduction_total)
	        or flt(i.tds_total) or flt(i.reward_amount)]
	cols = [C("invoice", "Invoice", "Link", 120, "UG Invoice"), C("invoice_no", "Invoice No", width=125), C("job_id", "Job ID", width=90),
	        C("ug_site", "Project ID", "Link", 130, "UG Site"), C("penalty_on_invoice", "Penalty (on invoice)", "Currency", 130),
	        C("penalty_on_payment", "Penalty (on payment)", "Currency", 135), C("tds", "TDS", "Currency", 100),
	        C("other", "Other Deductions", "Currency", 120), C("reward_on_invoice", "Reward (on invoice)", "Currency", 130),
	        C("reward", "Reward (on payment)", "Currency", 130),
	        C("net", "Net (reward - penalties)", "Currency", 140)]
	return cols, rows, None, None, None
