# Last edited: 2026-12-14  (Project Manager links to Employee; 2026-11-27: Node Name column dropped - Node ID is the name)
# Copyright (c) 2026, huda and contributors
"""Site Punch Points — punch points site by site: Site Summary (one row per site: total / open /
in progress / closed, open per category, RKBG vs Airtel, oldest open, overdue, closure %) or All
Punch Points (one row per punch point with its ageing). Uses the user's permissions, so a PM,
supervisor or vendor sees only their own sites."""

import frappe
from frappe import _
from frappe.utils import cint, date_diff, getdate, today

from underground.utils import get_setting

OPEN = ("Open", "In Progress")


def execute(filters=None):
	f = frappe._dict(filters or {})
	f.view = f.view or "Site Summary"
	limit = cint(get_setting("pp_ageing_alert_days")) or 15
	sites = get_sites(f)
	pps = get_punch_points(f, sites)
	for pp in pps:
		pp.ageing = ageing(pp)
		pp.overdue = int(pp.status in OPEN and pp.ageing > limit)
	if f.view == "All Punch Points":
		data = detail_rows(pps, sites)
		return detail_columns(), data, None, category_chart(pps), detail_summary(pps, limit)
	categories = sorted({pp.pp_category or _("(No category)") for pp in pps if pp.status in OPEN})
	data = summary_rows(pps, sites, categories)
	if f.only_open:
		data = [d for d in data if d["open"] or d["in_progress"]]
	return summary_columns(categories), data, None, category_chart(pps), site_summary(data, limit)


def get_sites(f):
	filters = {k: v for k, v in {"zone": f.zone, "name": f.ug_site, "project_manager": f.project_manager,
	                             "execution_vendor": f.vendor}.items() if v}
	return {
		s.name: s
		for s in frappe.get_list(
			"UG Site", filters=filters, limit_page_length=0,
			fields=["name", "node_id", "node_name", "zone", "project_manager", "execution_vendor",
			        "ff1_submission_status", "atc_status", "final_ug_status"])
	}


def get_punch_points(f, sites):
	if not sites:
		return []
	filters = [["ug_site", "in", list(sites)]]
	for field in ("status", "responsible_party", "pp_category"):
		if f.get(field):
			filters.append([field, "=", f.get(field)])
	if f.from_date:
		filters.append(["date_assigned", ">=", f.from_date])
	if f.to_date:
		filters.append(["date_assigned", "<=", f.to_date])
	return frappe.get_list(
		"UG Punch Point", filters=filters, limit_page_length=0, order_by="date_assigned asc",
		fields=["name", "ug_site", "node_id", "pp_round", "pp_category", "sub_category", "status", "issue_description",
		        "action_required", "action_taken", "responsible_party", "responsible_person", "date_assigned",
		        "nc_resolved_date", "current_ageing"])


def ageing(pp):
	"""Open: days since assigned. Closed: days it took to close."""
	if not pp.date_assigned:
		return cint(pp.current_ageing)
	end = pp.nc_resolved_date if pp.status == "Closed" and pp.nc_resolved_date else today()
	return max(date_diff(end, pp.date_assigned), 0)


def scrub_category(name):
	return "cat_" + frappe.scrub(name)


# ------------------------------------------------------------ site summary
def summary_rows(pps, sites, categories):
	out = {}
	for pp in pps:
		s = sites.get(pp.ug_site) or frappe._dict()
		row = out.setdefault(pp.ug_site, {
			"ug_site": pp.ug_site, "node_id": s.node_id, "node_name": s.node_name, "zone": s.zone,
			"project_manager": s.project_manager, "vendor": s.execution_vendor, "ff1_status": s.ff1_submission_status,
			"atc_status": s.atc_status, "total": 0, "open": 0, "in_progress": 0, "closed": 0, "rkbg_open": 0,
			"airtel_open": 0, "overdue": 0, "oldest_open": 0, "last_round": 0, "last_assigned": None,
			"close_days": [], **{scrub_category(c): 0 for c in categories},
		})
		row["total"] += 1
		row["last_round"] = max(row["last_round"], cint(pp.pp_round))
		if pp.date_assigned and (not row["last_assigned"] or getdate(pp.date_assigned) > getdate(row["last_assigned"])):
			row["last_assigned"] = pp.date_assigned
		if pp.status == "Closed":
			row["closed"] += 1
			if pp.date_assigned and pp.nc_resolved_date:
				row["close_days"].append(pp.ageing)
			continue
		row["open" if pp.status == "Open" else "in_progress"] += 1
		row[scrub_category(pp.pp_category or _("(No category)"))] += 1
		if pp.responsible_party == "RKBG":
			row["rkbg_open"] += 1
		elif pp.responsible_party == "Airtel":
			row["airtel_open"] += 1
		row["overdue"] += pp.overdue
		row["oldest_open"] = max(row["oldest_open"], pp.ageing)
	data = []
	for row in out.values():
		days = row.pop("close_days")
		row["avg_close_days"] = round(sum(days) / len(days)) if days else None
		row["closed_pct"] = round(row["closed"] * 100 / row["total"], 1) if row["total"] else 0
		data.append(row)
	return sorted(data, key=lambda r: (-r["overdue"], -(r["open"] + r["in_progress"]), -r["oldest_open"]))


def summary_columns(categories):
	return [
		{"fieldname": "ug_site", "label": _("UG Site"), "fieldtype": "Link", "options": "UG Site", "width": 140},
		{"fieldname": "node_id", "label": _("Node ID"), "fieldtype": "Data", "width": 95},
		{"fieldname": "zone", "label": _("Area"), "fieldtype": "Link", "options": "UG Zone", "width": 100},
		{"fieldname": "project_manager", "label": _("Project Manager"), "fieldtype": "Link", "options": "Employee", "width": 130},
		{"fieldname": "vendor", "label": _("Vendor / Team"), "fieldtype": "Link", "options": "UG Vendor", "width": 130},
		{"fieldname": "ff1_status", "label": _("FF1"), "fieldtype": "Data", "width": 90},
		{"fieldname": "atc_status", "label": _("ATC"), "fieldtype": "Data", "width": 85},
		{"fieldname": "last_round", "label": _("Round"), "fieldtype": "Int", "width": 65},
		{"fieldname": "total", "label": _("Total"), "fieldtype": "Int", "width": 65},
		{"fieldname": "open", "label": _("Open"), "fieldtype": "Int", "width": 65},
		{"fieldname": "in_progress", "label": _("In Progress"), "fieldtype": "Int", "width": 90},
		{"fieldname": "closed", "label": _("Closed"), "fieldtype": "Int", "width": 70},
		{"fieldname": "closed_pct", "label": _("Closed %"), "fieldtype": "Percent", "width": 85},
		{"fieldname": "rkbg_open", "label": _("Open with RKBG"), "fieldtype": "Int", "width": 105},
		{"fieldname": "airtel_open", "label": _("Open with Airtel"), "fieldtype": "Int", "width": 110},
		{"fieldname": "overdue", "label": _("Overdue"), "fieldtype": "Int", "width": 80},
		{"fieldname": "oldest_open", "label": _("Oldest Open (days)"), "fieldtype": "Int", "width": 120},
		{"fieldname": "avg_close_days", "label": _("Avg Days to Close"), "fieldtype": "Int", "width": 120},
		{"fieldname": "last_assigned", "label": _("Last Assigned"), "fieldtype": "Date", "width": 105},
	] + [
		{"fieldname": scrub_category(c), "label": _("Open: {0}").format(c), "fieldtype": "Int", "width": 110}
		for c in categories
	]


def site_summary(data, limit):
	open_pp = sum(r["open"] + r["in_progress"] for r in data)
	overdue = sum(r["overdue"] for r in data)
	return [
		{"label": _("Sites"), "value": len(data), "datatype": "Int"},
		{"label": _("Sites with open punch points"), "value": sum(1 for r in data if r["open"] or r["in_progress"]),
		 "datatype": "Int", "indicator": "Orange"},
		{"label": _("Open punch points"), "value": open_pp, "datatype": "Int", "indicator": "Orange" if open_pp else "Green"},
		{"label": _("Open over {0} days").format(limit), "value": overdue, "datatype": "Int",
		 "indicator": "Red" if overdue else "Green"},
	]


# ------------------------------------------------------------ all punch points
def detail_rows(pps, sites):
	return [
		{
			"name": pp.name, "ug_site": pp.ug_site, "node_id": pp.node_id or (sites.get(pp.ug_site) or {}).get("node_id"),
			"zone": (sites.get(pp.ug_site) or {}).get("zone"), "pp_round": pp.pp_round, "pp_category": pp.pp_category,
			"sub_category": pp.sub_category, "issue_description": pp.issue_description, "action_required": pp.action_required,
			"action_taken": pp.action_taken, "responsible_party": pp.responsible_party,
			"responsible_person": pp.responsible_person, "status": pp.status, "date_assigned": pp.date_assigned,
			"nc_resolved_date": pp.nc_resolved_date, "ageing": pp.ageing, "overdue": pp.overdue,
		}
		for pp in sorted(pps, key=lambda p: (p.status == "Closed", -p.ageing))
	]


def detail_columns():
	return [
		{"fieldname": "name", "label": _("Punch Point"), "fieldtype": "Link", "options": "UG Punch Point", "width": 120},
		{"fieldname": "ug_site", "label": _("UG Site"), "fieldtype": "Link", "options": "UG Site", "width": 140},
		{"fieldname": "node_id", "label": _("Node ID"), "fieldtype": "Data", "width": 95},
		{"fieldname": "zone", "label": _("Area"), "fieldtype": "Link", "options": "UG Zone", "width": 100},
		{"fieldname": "pp_round", "label": _("Round"), "fieldtype": "Int", "width": 65},
		{"fieldname": "pp_category", "label": _("Category"), "fieldtype": "Link", "options": "PP Category", "width": 130},
		{"fieldname": "sub_category", "label": _("Sub-Category"), "fieldtype": "Link", "options": "PP Sub Category", "width": 130},
		{"fieldname": "issue_description", "label": _("Issue"), "fieldtype": "Data", "width": 220},
		{"fieldname": "action_required", "label": _("Action Required"), "fieldtype": "Data", "width": 180},
		{"fieldname": "action_taken", "label": _("Action Taken"), "fieldtype": "Data", "width": 180},
		{"fieldname": "responsible_party", "label": _("Responsible"), "fieldtype": "Data", "width": 95},
		{"fieldname": "responsible_person", "label": _("Person"), "fieldtype": "Link", "options": "User", "width": 140},
		{"fieldname": "status", "label": _("Status"), "fieldtype": "Data", "width": 95},
		{"fieldname": "date_assigned", "label": _("Assigned"), "fieldtype": "Date", "width": 95},
		{"fieldname": "nc_resolved_date", "label": _("Resolved"), "fieldtype": "Date", "width": 95},
		{"fieldname": "ageing", "label": _("Ageing (days)"), "fieldtype": "Int", "width": 100},
	]


def detail_summary(pps, limit):
	open_pp = [pp for pp in pps if pp.status in OPEN]
	closed = [pp for pp in pps if pp.status == "Closed" and pp.date_assigned and pp.nc_resolved_date]
	overdue = sum(pp.overdue for pp in pps)
	return [
		{"label": _("Punch points"), "value": len(pps), "datatype": "Int"},
		{"label": _("Open / In Progress"), "value": len(open_pp), "datatype": "Int", "indicator": "Orange" if open_pp else "Green"},
		{"label": _("Open over {0} days").format(limit), "value": overdue, "datatype": "Int",
		 "indicator": "Red" if overdue else "Green"},
		{"label": _("Avg days to close"), "value": round(sum(pp.ageing for pp in closed) / len(closed)) if closed else 0,
		 "datatype": "Int"},
	]


def category_chart(pps):
	counts = {}
	for pp in pps:
		if pp.status in OPEN:
			key = pp.pp_category or _("(No category)")
			counts[key] = counts.get(key, 0) + 1
	if not counts:
		return None
	labels = sorted(counts, key=lambda k: -counts[k])[:15]
	return {
		"data": {"labels": labels, "datasets": [{"name": _("Open punch points"), "values": [counts[k] for k in labels]}]},
		"type": "bar",
		"colors": ["#eb6834"],
		"title": _("Open punch points by category"),
	}
