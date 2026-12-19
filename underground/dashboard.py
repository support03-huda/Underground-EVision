# Last edited: 2026-12-19  (tabs by role - UG Settings -> Dashboard: See ... Tab, data only for those tabs; money / ROW money / Finance only for the UG Settings dashboard money roles; 2026-12-15: ROW tab: budget / paid / pending / available totals and ROW approvals waiting; 2026-12-14: PM names from Employee; ROW Application removed: ROW tab and To do from the sites' ROW tables)
# Copyright (c) 2026, huda and contributors
"""Data for the UG Dashboard page (underground/page/ug_dashboard): KPI cards, money, site map,
stage and ageing charts, area table, weekly progress and the "needs attention" lists. Everything
goes through the user's permissions, so a Project Manager or Supervisor sees only their sites."""

import frappe
from frappe import _
from frappe.utils import add_days, add_months, cint, flt, get_first_day, get_first_day_of_week, getdate, today

from underground.utils import can, get_setting

DASH_TABS = ("overview", "map", "row", "finance", "areas")  # 2026-12-19: tab keys = UG Settings lists roles_dash_<tab> (ug_dashboard.js UGD_TABS)

SITE_FIELDS = [
	"name", "node_id", "node_name", "zone", "work_type", "current_stage", "final_ug_status", "site_ageing",
	"stage_overdue", "po_amount", "billing_ready", "billing_status", "invoice_amount", "retention_amount",
	"retention_recovery_status", "sd_bg_outstanding", "open_pp", "row_overall_status", "kmz_latitude",
	"kmz_longitude", "survey_latitude", "survey_longitude", "project_manager", "supervisor",
	"td_cumulative_km", "td_scope_km", "is_mobilization", "material_dispatched", "execution_release_date",
	# 2026-12-15: ROW money totals kept on the site by row_money.refresh (shown on the ROW tab)
	"row_approved_budget", "row_paid", "row_pending", "row_available", "row_refundable_paid", "row_airtel_paid",
]
ROW_MONEY = ("row_approved_budget", "row_paid", "row_pending", "row_available", "row_refundable_paid",
             "row_airtel_paid")  # 2026-12-15: ROW money fields summed for the ROW tab cards
FILTERS = ("zone", "work_type", "project_manager", "supervisor")
BILLED = ("Submitted", "Approved", "Paid")
AGEING_BUCKETS = [(0, 30, "0-30"), (31, 90, "31-90"), (91, 120, "91-120"), (121, 150, "121-150"),
                  (151, 180, "151-180"), (181, 100000, "180+")]
WEEKS = 12


# 2026-12-03: count for the home-page number cards on UG Site (type "Custom"). The card's filters use
# fields in locked sections (billing_ready is Billing, level 8), and a "Document Type" card made a PM
# get "no permission to access field". Here only the count comes back, over the sites the user may open.
@frappe.whitelist()
def site_card(filters=None):
	filters = frappe.parse_json(filters) or []
	visible = frappe.get_list("UG Site", pluck="name", limit_page_length=0)
	if not visible:
		return 0
	conditions = [f[1:] if len(f) == 4 else f for f in filters] + [["name", "in", visible]]
	return frappe.db.count("UG Site", filters=conditions)


@frappe.whitelist()
def get_data(zone=None, work_type=None, project_manager=None, supervisor=None):
	values = {"zone": zone, "work_type": work_type, "project_manager": project_manager, "supervisor": supervisor}
	filters = {k: v for k, v in values.items() if v}
	sites = frappe.get_list("UG Site", fields=SITE_FIELDS, filters=filters, limit_page_length=0)
	names = [s.name for s in sites]
	active = [s for s in sites if s.final_ug_status == "Active"]
	overdue_day = cint(get_setting("site_overdue_day")) or 150
	limit_day = cint(get_setting("site_limit_day")) or 180

	# 2026-12-19: role test - a vendor / PM saw PO values, ROW money and an empty Finance tab. Money goes out only to the
	# roles of UG Settings -> See Money on Dashboard (ROW money: See ROW Money on Dashboard); Finance tab also needs
	# UG Invoice read. The others get no amounts at all (not just hidden in the browser).
	show = {"money": can("roles_dashboard_money"), "row_money": can("roles_dashboard_row_money")}
	show["finance"] = show["money"] and bool(frappe.has_permission("UG Invoice", "read"))
	# 2026-12-19: user - role-based dashboard: the tabs of UG Settings -> Dashboard: See ... Tab (Finance also as above);
	# no tab allowed = Overview, so the page is never empty. Data is made only for the tabs shown.
	tabs = [t for t in DASH_TABS if can(f"roles_dash_{t}") and (t != "finance" or show["finance"])] or ["overview"]
	show["tabs"] = tabs  # 2026-12-19: ug_dashboard.js shows only these tab buttons
	on = set(tabs)  # 2026-12-19: quick lookup
	row = row_summary(sites) if "row" in on else {}  # 2026-12-19: ROW tab only
	if row and not show["row_money"]:
		row["money"] = {}  # 2026-12-19: ROW budget / paid totals left out
	areas = area_table(sites, overdue_day) if on & {"areas", "finance"} else []  # 2026-12-19: Areas and Finance tabs use it
	if not show["money"]:
		for a in areas:  # 2026-12-19: area PO value / billed left out
			a.pop("po_value", None)
			a.pop("billed", None)
	overview = "overview" in on  # 2026-12-19: Overview charts / lists only for that tab
	return {
		"show": show,  # 2026-12-19: what the browser may draw
		"kpis": kpis(sites, active, overdue_day, limit_day),
		"money": money(sites) if show["money"] else {},
		"stages": stage_counts(active) if overview else [],
		"ageing": ageing(active, overdue_day, limit_day) if overview else [],
		"work_types": count_by(active, "work_type") if overview else [],
		"areas": areas,
		"map": map_points(sites, overdue_day) if on & {"map", "areas"} else [],  # 2026-12-19: Map and Areas tabs use it
		"progress": weekly_progress(names) if overview else {},
		"attention": attention(active, names, overdue_day) if overview else {},
		"row": row,
		"finance": finance(names) if "finance" in on else None,  # 2026-11-24: Finance tab from the invoices / payments themselves
		"filters": filters,
		"limit_day": limit_day,
		"overdue_day": overdue_day,
	}


# 2026-11-24: stage "Fee Paid" renamed "DN Paid" (demand note paid)
# 2026-12-12: ROW Application removed - a ROW table row's stage comes from its attachments / dates
ROW_STAGES = ["Not Applied", "Applied", "Demand Note Received", "DN Paid", "Permission Received"]


def row_stage(r):
	if r.permission_received:
		return "Permission Received"
	if r.demand_note_paid_date:
		return "DN Paid"
	if r.demand_note_pdf or r.demand_note_received_date:
		return "Demand Note Received"
	return "Applied" if r.application_pdf else "Not Applied"


def site_row_rows(names):
	"""2026-12-12: the ROW table rows of the given (already permitted) sites, each with its stage and site label."""
	if not names:
		return []
	rows = frappe.get_all(
		"UG Site ROW Authority",
		filters={"parenttype": "UG Site", "parentfield": "row_authorities", "parent": ["in", names]},
		fields=["parent", "authority_type", "row_authority", "application_pdf", "demand_note_pdf", "permission_received",
		        "demand_note_received_date", "demand_note_paid_date",
		        # 2026-12-15: ROW flow fields shown in the ROW Tracker
		        "application_status", "application_no", "demand_note_status", "demand_note_amount", "paid_by",
		        "payment_amount", "permission_status", "row_stage", "current_blocker", "next_followup_date",
		        "responsible_person", "row_ageing_days", "sla_days", "sla_breach"],
	)
	nodes = dict(frappe.get_all("UG Site", filters={"name": ["in", list({r.parent for r in rows}) or [""]]},
	                            fields=["name", "node_id"], as_list=True))
	for r in rows:
		r.stage = row_stage(r)
		r.label = nodes.get(r.parent) or r.parent
	return rows


def row_summary(sites):
	"""ROW tab (2026-12-12: from the sites' ROW tables): rows by stage and authority type, sites still waiting for ROW,
	demand notes to pay and permissions awaited."""
	active = [s.name for s in sites if s.final_ug_status == "Active" and s.row_overall_status != "Not Required"]
	rows = site_row_rows(active)
	counts = {stage: 0 for stage in ROW_STAGES}
	types = {}
	for r in rows:
		counts[r.stage] += 1
		row = types.setdefault(r.authority_type or _("Not set"), {stage: 0 for stage in ROW_STAGES})
		row[r.stage] += 1
	item = lambda r, date: {"name": r.parent, "label": r.label, "detail": r.row_authority or r.authority_type or "",
	                        "date": str(date or "")}
	to_pay = sorted((r for r in rows if r.stage == "Demand Note Received"), key=lambda r: str(r.demand_note_received_date or ""))
	return {
		"stages": [{"stage": s, "count": counts[s]} for s in ROW_STAGES],
		"by_type": [{"type": t, **v, "total": sum(v.values())} for t, v in sorted(types.items())],
		"sites_pending": sum(1 for s in sites if s.final_ug_status == "Active" and s.row_overall_status == "Pending"),
		"to_pay": [item(r, r.demand_note_received_date) for r in to_pay][:8],
		"waiting": [item(r, r.demand_note_paid_date) for r in rows if r.stage in ("Applied", "DN Paid")][:8],
		"not_applied": [item(r, None) for r in rows if r.stage == "Not Applied"][:8],
		"charts": row_charts(rows),
		"money": {f: flt(sum(flt(s.get(f)) for s in sites)) for f in ROW_MONEY},  # 2026-12-15: ROW budget / paid totals
		"approvals": row_approvals_pending([s.name for s in sites]),  # 2026-12-15: ROW money records waiting for a decision
	}


def row_approvals_pending(names):
	"""2026-12-15: count of ROW budgets / payment requests / extensions still waiting for COO / CFO, and approved
	payment requests still to be released by Accounts, for the given sites."""
	if not names:
		return {"approvals": 0, "to_release": 0}
	waiting = ("Pending COO", "Pending CFO")
	count = lambda dt, **f: frappe.db.count(dt, {"ug_site": ["in", names], **f})
	return {
		"approvals": sum(count(dt, status=["in", waiting])
		                 for dt in ("UG ROW Budget", "UG ROW Payment Request", "UG ROW Budget Extension")),
		"to_release": count("UG ROW Payment Request", status="Approved", payment_status="Unpaid"),
	}


def row_charts(rows):
	"""ROW tab chart: demand notes received vs paid per month (last 12 months)."""
	first = getdate(today()).replace(day=1)
	months = []
	for i in range(11, -1, -1):
		y, m = divmod(first.year * 12 + first.month - 1 - i, 12)
		months.append((y, m + 1))
	key = lambda d: (getdate(d).year, getdate(d).month) if d else None
	return {
		"months": {"labels": [f"{['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][m - 1]} {str(y)[2:]}"
		                      for y, m in months],
		           "received": [sum(1 for r in rows if key(r.demand_note_received_date) == ym) for ym in months],
		           "paid": [sum(1 for r in rows if key(r.demand_note_paid_date) == ym) for ym in months]},
	}


def kpis(sites, active, overdue_day, limit_day):
	return {
		"total": len(sites),
		"active": len(active),
		"completed": sum(1 for s in sites if s.final_ug_status == "Completed"),
		"in_execution": sum(1 for s in active if s.execution_release_date),
		"stage_overdue": sum(1 for s in active if s.stage_overdue),
		"past_overdue": sum(1 for s in active if cint(s.site_ageing) > overdue_day),
		"past_limit": sum(1 for s in active if cint(s.site_ageing) > limit_day),
		"row_pending": sum(1 for s in active if s.row_overall_status in ("Pending", "Rejected")),
		"open_pp": sum(cint(s.open_pp) for s in active),
		"billing_ready": sum(1 for s in sites if s.billing_ready and s.billing_status not in BILLED),
		"td_done_km": flt(sum(flt(s.td_cumulative_km) for s in sites), 2),
		"td_scope_km": flt(sum(flt(s.td_scope_km) for s in sites), 2),
		"avg_ageing": round(sum(cint(s.site_ageing) for s in active) / len(active)) if active else 0,
	}


def money(sites):
	billed = [s for s in sites if s.billing_status in BILLED]
	return {
		"po_value": sum(flt(s.po_amount) for s in sites),
		"billed": sum(flt(s.invoice_amount) for s in billed),
		"paid": sum(flt(s.invoice_amount) for s in sites if s.billing_status == "Paid"),
		"ready_not_billed": sum(flt(s.po_amount) for s in sites if s.billing_ready and s.billing_status not in BILLED),
		"retention_pending": sum(flt(s.retention_amount) for s in sites if s.retention_recovery_status != "Recovered"),
		"sd_bg_outstanding": sum(flt(s.sd_bg_outstanding) for s in sites),
	}


FIN_AGEING = [(0, 30, "0-30"), (31, 60, "31-60"), (61, 90, "61-90"), (91, 180, "91-180"), (181, 100000, "180+")]
FIN_MONTHS = 12


def finance(names):
	"""2026-11-24: Finance tab from the issued UG Invoices and their payment allocations (sites in view):
	billed / received / TDS / penalty / reward / other deductions / outstanding / retention, a 12-month trend,
	penalty vs reward by month, outstanding ageing, invoice status, Project Manager-wise table and the
	biggest outstanding invoices. Penalty = cut on the invoice + deducted by Airtel on payment;
	reward = added on the invoice + paid by Airtel on payment."""
	out = {"totals": {}, "months": {}, "ageing": {}, "status": [], "pm": [], "top": [], "drafts": {"count": 0, "amount": 0}}
	if not names or not frappe.has_permission("UG Invoice", "read"):
		return out
	invoices = frappe.get_list("UG Invoice", filters={"ug_site": ["in", names], "docstatus": ["<", 2]}, limit_page_length=0,
	                           fields=["name", "invoice_no", "invoice_date", "docstatus", "status", "ug_site", "job_id",
	                                   "project_manager", "zone", "grand_total", "taxable_amount", "cgst_amount",
	                                   "sgst_amount", "igst_amount", "penalty_amount", "reward_amount", "received_total",
	                                   "tds_total", "penalty_deducted", "reward_total", "other_deduction_total",
	                                   "outstanding_amount", "retention_balance", "follow_up_date"])
	drafts = [i for i in invoices if i.docstatus == 0]
	issued = [i for i in invoices if i.docstatus == 1]
	out["drafts"] = {"count": len(drafts), "amount": sum(flt(i.grand_total) for i in drafts)}
	day = getdate(today())

	def total(field):
		return flt(sum(flt(i.get(field)) for i in issued), 2)

	out["totals"] = t = {
		"invoices": len(issued),
		"billed": total("grand_total"),
		"taxable": total("taxable_amount"),
		"gst": flt(total("cgst_amount") + total("sgst_amount") + total("igst_amount"), 2),
		"received": total("received_total"),
		"tds": total("tds_total"),
		"penalty_invoice": total("penalty_amount"),
		"penalty_payment": total("penalty_deducted"),
		"reward_invoice": total("reward_amount"),
		"reward_payment": total("reward_total"),
		"other": total("other_deduction_total"),
		"outstanding": total("outstanding_amount"),
		"retention": total("retention_balance"),
		"overdue": flt(sum(max(flt(i.outstanding_amount) - flt(i.retention_balance), 0) for i in issued
		                   if i.follow_up_date and getdate(i.follow_up_date) < day), 2),
	}
	t["penalty"] = flt(t["penalty_invoice"] + t["penalty_payment"], 2)
	t["reward"] = flt(t["reward_invoice"] + t["reward_payment"], 2)
	t["due_now"] = flt(max(t["outstanding"] - t["retention"], 0), 2)

	# months: billed / penalty / reward on the invoice date, received / penalty / reward on the receipt date
	first = getdate(get_first_day(day))
	keys = [add_months(first, -n).strftime("%Y-%m") for n in range(FIN_MONTHS - 1, -1, -1)]
	months = {k: {"billed": 0, "received": 0, "penalty": 0, "reward": 0} for k in keys}
	for i in issued:
		k = i.invoice_date and getdate(i.invoice_date).strftime("%Y-%m")
		if k in months:
			months[k]["billed"] += flt(i.grand_total)
			months[k]["penalty"] += flt(i.penalty_amount)
			months[k]["reward"] += flt(i.reward_amount)
	inv_names = [i.name for i in issued]
	if inv_names:
		for p in frappe.db.sql(
			"""select r.receipt_date, a.amount, a.penalty, a.reward from `tabUG Payment Allocation` a
			join `tabUG Payment Receipt` r on r.name = a.parent
			where r.docstatus = 1 and a.invoice in %s""", [inv_names], as_dict=True):
			k = p.receipt_date and getdate(p.receipt_date).strftime("%Y-%m")
			if k in months:
				months[k]["received"] += flt(p.amount)
				months[k]["penalty"] += flt(p.penalty)
				months[k]["reward"] += flt(p.reward)
	out["months"] = {"labels": [getdate(k + "-01").strftime("%b %y") for k in keys]}
	for f in ("billed", "received", "penalty", "reward"):
		out["months"][f] = [round(months[k][f]) for k in keys]

	# outstanding (without retention) by days since the invoice date
	buckets = {label: 0 for _lo, _hi, label in FIN_AGEING}
	for i in issued:
		due = flt(i.outstanding_amount) - flt(i.retention_balance)
		if due <= 1 or not i.invoice_date:
			continue
		age = (day - getdate(i.invoice_date)).days
		for lo, hi, label in FIN_AGEING:
			if lo <= age <= hi:
				buckets[label] += due
				break
	out["ageing"] = {"labels": list(buckets), "values": [round(v) for v in buckets.values()]}

	status = {}
	for i in invoices:
		status[i.status] = status.get(i.status, 0) + 1
	out["status"] = [{"status": s, "count": c} for s, c in sorted(status.items(), key=lambda x: -x[1])]

	pm_names = dict(frappe.get_all("Employee", fields=["name", "employee_name"], as_list=True))  # 2026-12-14: PM is an Employee
	pms = {}
	for i in issued:
		key = i.project_manager or ""
		row = pms.setdefault(key, {"pm": key, "pm_name": pm_names.get(key) or key or _("Not set"), "invoices": 0,
		                            "billed": 0, "received": 0, "penalty": 0, "reward": 0, "outstanding": 0})
		row["invoices"] += 1
		row["billed"] += flt(i.grand_total)
		row["received"] += flt(i.received_total)
		row["penalty"] += flt(i.penalty_amount) + flt(i.penalty_deducted)
		row["reward"] += flt(i.reward_amount) + flt(i.reward_total)
		row["outstanding"] += flt(i.outstanding_amount)
	out["pm"] = sorted(pms.values(), key=lambda r: -r["billed"])

	out["top"] = [{"name": i.name, "invoice_no": i.invoice_no or i.name, "job_id": i.job_id, "ug_site": i.ug_site,
	               "status": i.status, "outstanding": flt(i.outstanding_amount), "retention": flt(i.retention_balance),
	               "age": (day - getdate(i.invoice_date)).days if i.invoice_date else 0}
	              for i in sorted(issued, key=lambda x: -flt(x.outstanding_amount)) if flt(i.outstanding_amount) > 1][:10]
	return out


def stage_counts(active):
	from underground.underground.doctype.ug_site.ug_site import STAGES

	counts = {stage: 0 for stage in STAGES}
	overdue = {stage: 0 for stage in STAGES}
	for s in active:
		if s.current_stage in counts:
			counts[s.current_stage] += 1
			overdue[s.current_stage] += 1 if s.stage_overdue else 0
	return {"labels": list(counts), "on_time": [counts[k] - overdue[k] for k in counts],
	        "overdue": [overdue[k] for k in counts]}


def ageing(active, overdue_day, limit_day):
	counts = [0] * len(AGEING_BUCKETS)
	for s in active:
		days = cint(s.site_ageing)
		for i, (low, high, _label) in enumerate(AGEING_BUCKETS):
			if low <= days <= high:
				counts[i] += 1
				break
	return {"labels": [b[2] for b in AGEING_BUCKETS], "values": counts}


def count_by(rows, field):
	counts = {}
	for row in rows:
		key = row.get(field) or _("Not set")
		counts[key] = counts.get(key, 0) + 1
	ordered = sorted(counts.items(), key=lambda kv: -kv[1])
	return {"labels": [k for k, _v in ordered], "values": [v for _k, v in ordered]}


def area_table(sites, overdue_day):
	areas = {}
	for s in sites:
		a = areas.setdefault(s.zone or _("Not set"), {
			"zone": s.zone or _("Not set"), "active": 0, "completed": 0, "row_pending": 0, "open_pp": 0,
			"overdue": 0, "billing_ready": 0, "po_value": 0, "billed": 0, "ageing": 0,
		})
		a["po_value"] += flt(s.po_amount)
		if s.billing_status in BILLED:
			a["billed"] += flt(s.invoice_amount)
		if s.billing_ready and s.billing_status not in BILLED:
			a["billing_ready"] += 1
		if s.final_ug_status == "Completed":
			a["completed"] += 1
		if s.final_ug_status != "Active":
			continue
		a["active"] += 1
		a["ageing"] += cint(s.site_ageing)
		a["row_pending"] += 1 if s.row_overall_status in ("Pending", "Rejected") else 0
		a["open_pp"] += cint(s.open_pp)
		a["overdue"] += 1 if (s.stage_overdue or cint(s.site_ageing) > overdue_day) else 0
	rows = sorted(areas.values(), key=lambda a: (-a["active"], a["zone"]))
	for a in rows:
		a["avg_ageing"] = round(a.pop("ageing") / a["active"]) if a["active"] else 0
	return rows


def health(site, overdue_day):
	"""done / late / watch / on_track — the colour of the site on the map."""
	if site.final_ug_status != "Active":
		return "done"
	if cint(site.site_ageing) > overdue_day:
		return "late"
	if site.stage_overdue:
		return "watch"
	return "on_track"


def map_points(sites, overdue_day):
	points = []
	for s in sites:
		lat = flt(s.survey_latitude) or flt(s.kmz_latitude)
		lon = flt(s.survey_longitude) or flt(s.kmz_longitude)
		if not (lat and lon):
			continue
		points.append({
			"name": s.name, "node_id": s.node_id or s.name, "node_name": s.node_name, "lat": lat, "lon": lon,
			"zone": s.zone, "stage": s.current_stage, "ageing": cint(s.site_ageing), "work_type": s.work_type,
			"health": health(s, overdue_day),
		})
	return {"points": points, "without_location": len(sites) - len(points)}


def weekly_progress(names):
	"""T&D and cable blowing (km) per week for the last WEEKS weeks, from Daily Progress."""
	start = get_first_day_of_week(add_days(today(), -7 * (WEEKS - 1)))
	weeks = [add_days(start, 7 * i) for i in range(WEEKS)]
	td, blowing = [0.0] * WEEKS, [0.0] * WEEKS
	# 2026-12-19: role test - Accounts cannot read Daily Progress and the whole dashboard failed; such roles get an empty chart
	if names and frappe.has_permission("UG Daily Progress", "read"):
		rows = frappe.get_list(
			"UG Daily Progress",
			fields=["progress_date", "td_km", "cable_blowing_km"],
			filters={"ug_site": ["in", names], "progress_date": [">=", start]},
			limit_page_length=0,
		)
		for row in rows:
			index = (getdate(row.progress_date) - getdate(start)).days // 7
			if 0 <= index < WEEKS:
				td[index] += flt(row.td_km)
				blowing[index] += flt(row.cable_blowing_km)
	return {
		"labels": [getdate(w).strftime("%d %b") for w in weeks],
		"td": [flt(v, 3) for v in td],
		"blowing": [flt(v, 3) for v in blowing],
	}


def attention(active, names, overdue_day):
	"""What needs someone today, each list short and linked."""
	user = frappe.session.user
	day = today()
	result = {}

	result["late_sites"] = [
		{"name": s.name, "label": s.node_id or s.name, "detail": f"{s.current_stage or ''}", "days": cint(s.site_ageing),
		 "zone": s.zone}
		for s in sorted(active, key=lambda s: -cint(s.site_ageing))[:8]
		if cint(s.site_ageing) > 0
	]

	from underground.underground.doctype.ug_site.ug_site import get_assignments

	board = get_assignments()
	result["my_approvals"] = [
		{"name": r["site"], "label": r["node_id"] or r["site"], "detail": _(r["kind"]), "status": r["status"]}
		for r in board["rows"]
		if r["mine"] and r["status"] == "Pending"
	][:8]

	if names:
		# 2026-12-12: ROW Application removed - demand notes received on the ROW tables, not paid yet
		to_pay = [r for r in site_row_rows([x.name for x in active]) if r.stage == "Demand Note Received"]
		result["row_to_pay"] = [
			{"name": r.parent, "label": r.label, "detail": r.row_authority or r.authority_type or "",
			 "date": str(r.demand_note_received_date or "")}
			for r in sorted(to_pay, key=lambda r: str(r.demand_note_received_date or ""))
		][:8]
		result["material_requests"] = [
			{"name": r.name, "label": r.node_id or r.ug_site, "detail": r.status, "date": str(r.requested_on or "")}
			for r in frappe.get_list(
				"UG Material Request",
				fields=["name", "ug_site", "node_id", "status", "requested_on"],
				filters={"ug_site": ["in", names], "status": "Requested"},
				order_by="requested_on asc",
				limit_page_length=8,
			)
		] if frappe.db.exists("DocType", "UG Material Request") and frappe.has_permission("UG Material Request", "read") else []  # 2026-12-19: only for roles that may read it
	return result
