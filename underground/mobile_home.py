# Last edited: 2026-12-26  (Job ID done once entered - approval status removed; 2026-12-19: Every Step roles count every waiting leave; survey approval step: PM → COO; My Work / Approvals tile counts include ROW work; 2026-12-14: Team attendance tile for the Team Dashboard roles; full site in the app from the designation's Full Site in App; approvals tile counts home locations too; designation from the Employee (no UG Employee); full site details: in the app only for Field Work designations, others get the desk link; leave approver gets a Leave Approvals tile first; phase 2: work lists per tile with one action each, step board for COO / coordinator; new: the mobile app's home tiles per designation and the simple site journey for everyone)
# Copyright (c) 2026, huda and contributors
"""2026-12-14: user's ask (Roles_visibility.docx) - every employee gets attendance and a simple view-only site page;
designations marked "Field Work" in UG Designation also get their own home tiles. The site journey is the 13-step
process of the file, each step with ✔ / waiting, who does it, and the one NEXT STEP.

Who sees what comes from the UG Designation master (Mobile App, App Home Tiles) - nothing about roles is fixed here."""

import frappe
from frappe import _
from frappe.utils import cint

# 2026-12-14: the summary fields the view-only site page shows (no rates / money)
SIMPLE_FIELDS = ["name", "node_id", "node_name", "job_id", "zone", "district", "route", "work_type", "current_stage",
                 "stage_overdue", "site_ageing", "final_ug_status", "on_hold", "project_manager", "execution_vendor",
                 "td_scope_km", "td_cumulative_km", "po_number", "po_start_date", "kmz_received", "kmz_received_date",
                 "pm_approval_status", "survey_status", "survey_photos_received", "survey_actual_date",
                 "survey_approval_status", "sld_prepared", "sld_upload_date", "cwip_id", "vlc_code", "vlc_request_date",
                 "row_required", "row_overall_status", "job_id", "material_dispatched",  # 2026-12-26: Job ID approval removed
                 "execution_release_date", "airtel_booking_date", "otdr_status", "execution_start_date",
                 "ff1_submission_status", "ff1_submission_date", "pp_closure_status", "atc_status", "atc_date",
                 "billing_status", "invoice_date", "handover_date"]
ROW_DONE = ("All Received", "Not Required")  # 2026-12-14: same as the desk stage bar (ug_site.js UG_ROW_DONE)
PP_DONE = ("No PP", "All Closed", "", None)


def _pending(v):
	return v in (None, "", "Pending")


# 2026-12-14: the 13 steps of the process (docx "Final process flow"): key, label, who does it, done-check, date,
# and the app tile that does the work (the NEXT STEP button opens it when the person has that tile)
STEPS = [
	("po", "PO Received", "MIS", lambda d: bool(d.po_number), "po_start_date", None),
	("pm", "KMZ & Project Manager", "MIS → COO", lambda d: bool(cint(d.kmz_received)) and d.pm_approval_status in ("In Progress", "Closed"),
	 "kmz_received_date", "approvals"),
	("survey", "Survey & Photos", "PM / Survey Team", lambda d: d.survey_status == "Done" and d.survey_photos_received == "Yes",
	 "survey_actual_date", "survey"),
	# 2026-12-16: survey approval - the site's PM first, then the COO
	("survey_ok", "Survey Approval", "PM → COO", lambda d: d.survey_approval_status == "Approved", None, "approvals"),
	("sld", "SLD", "PM", lambda d: bool(cint(d.sld_prepared)), "sld_upload_date", "survey"),
	("cwip", "CWIP ID & VLC", "MIS", lambda d: bool(d.cwip_id and d.vlc_code), "vlc_request_date", None),
	("row", "ROW Permissions", "ROW Team", lambda d: d.row_required == "No" or d.row_overall_status in ROW_DONE, None, "row_sites"),
	("job", "Job ID", "MIS", lambda d: bool(d.job_id), None, None),  # 2026-12-26: done once entered
	("material", "Material", "Material Team", lambda d: bool(cint(d.material_dispatched) or d.execution_release_date),
	 "airtel_booking_date", "material_request"),
	("execution", "Site Work", "PM / Site Team", lambda d: d.otdr_status == "Passed" or not _pending(d.ff1_submission_status),
	 "execution_start_date", "dpr"),
	("ff1", "FF1 & Punch Points", "ROW & ATC / PM", lambda d: d.ff1_submission_status == "Accepted" and d.pp_closure_status in PP_DONE,
	 "ff1_submission_date", "punch_points"),
	("atc", "ATOC / ATC", "ATC Team", lambda d: d.atc_status == "Approved", "atc_date", None),
	("billing", "Billing & Closure", "Billing / Management", lambda d: d.billing_status == "Paid" or d.final_ug_status == "Completed",
	 "invoice_date", None),
]


def my_designation(user=None):
	"""2026-12-14: the UG Designation of the login (its Employee), else the one its roles match."""
	from underground.employee import designation_of

	return designation_of(user or frappe.session.user)


def my_tiles(user=None):
	"""2026-12-14: (app access, [tile keys]) from the designation master. A vendor keeps the app as before."""
	des = my_designation(user)
	if not des or not frappe.db.exists("UG Designation", des):
		return "View Only", []
	access = frappe.db.get_value("UG Designation", des, "app_access") or "View Only"
	tiles = frappe.get_all("UG Designation Tile", filters={"parent": des, "parenttype": "UG Designation"},
	                       pluck="tile", order_by="idx asc") if access == "Field Work" else []
	return access, tiles


def can_view_sites():
	"""2026-12-14: everyone with a UG role, or an employee on the HRMS (view-only summary)."""
	return bool(frappe.has_permission("UG Site", "read")) or bool(frappe.db.exists("Employee", {"user_id": frappe.session.user, "status": "Active"}))


@frappe.whitelist()
def app_home():
	"""2026-12-14: the home page: designation, app access, tiles (with a count of waiting items where there is one)."""
	from underground.mobile import pm_pending

	access, tiles = my_tiles()
	counts = {}
	if tiles:
		try:
			p = pm_pending()
		except Exception:
			p = {}
		n = lambda *keys: sum(len(p.get(k) or []) for k in keys)
		r = p.get("row") or {}  # 2026-12-15: ROW work (decide / release / send / fix)
		rows = sum(len(r.get(k) or []) for k in ("decide", "release", "send", "fix"))  # 2026-12-15
		counts = {"my_work": n("coo", "plans", "dprs", "surveys", "assignments", "corrections", "rejected", "my_surveys", "punch_points", "no_vendor") + rows,
		          "approvals": n("coo", "plans", "surveys") + rows,  # 2026-12-15: + ROW work "assigned_sites": n("assignments"), "survey": n("my_surveys"),
		          "my_surveys": n("my_surveys"), "punch_points": n("punch_points", "pp_verify"), "dpr": n("dprs", "corrections"),
		          "escalations": n("late"), "pending_actions": n("late")}
	out = [{"key": t, "count": counts.get(t) or 0} for t in tiles]
	from underground.hr_leave import hr_installed, is_approver, is_home_approver, pending_homes

	if hr_installed() and (is_approver() or is_home_approver()):  # 2026-12-14: COO - leave + home location approvals first
		from underground.utils import is_super  # 2026-12-19: Can Approve / Reject Every Step

		mine = {} if is_super() else {"leave_approver": frappe.session.user}  # 2026-12-19: Every Step roles count every leave
		leaves = frappe.db.count("Leave Application", {**mine, "status": "Open", "docstatus": 0}) if is_approver() else 0
		homes = len(pending_homes()) if is_home_approver() else 0
		out.insert(0, {"key": "leave_approvals", "count": leaves + homes})
	from underground.hr_team import can_see_team

	if hr_installed() and can_see_team():  # 2026-12-14: Admin / COO (UG Settings) - the team attendance dashboard
		out.insert(0, {"key": "team", "count": 0})
	return {"designation": my_designation(), "access": access, "can_view_sites": can_view_sites(), "tiles": out}


@frappe.whitelist()
def simple_sites(search=None):
	"""2026-12-14: the view-only site list for everyone: big cards, the current step and its colour."""
	if not can_view_sites():
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	filters = {"final_ug_status": ["not in", ["Truncated"]]}
	or_filters = {"node_id": ["like", f"%{search}%"], "node_name": ["like", f"%{search}%"], "job_id": ["like", f"%{search}%"]} if search else None
	# own sites by the desk rules; a person with no UG role sees all active sites as a summary
	reader = frappe.get_list if frappe.has_permission("UG Site", "read") else frappe.get_all
	rows = reader("UG Site", fields=SIMPLE_FIELDS, filters=filters, or_filters=or_filters,
	              order_by="stage_overdue desc, modified desc", limit_page_length=300)
	out = []
	for d in rows:
		j = journey(d)
		out.append({"name": d.name, "node_id": d.node_id, "node_name": d.node_name, "zone": d.zone, "district": d.district,
		            "late": bool(cint(d.stage_overdue)), "on_hold": bool(cint(d.on_hold)), "done": j["done"], "total": len(STEPS),
		            "next": j["next"]})
	return out


def journey(d, tiles=()):
	"""2026-12-14: the steps of one site, and the first step not done yet (the NEXT STEP)."""
	steps, nxt, done = [], None, 0
	for key, label, owner, check, date_field, tile in STEPS:
		ok = bool(check(d))
		done += ok
		step = {"key": key, "label": _(label), "owner": _(owner), "done": ok, "date": d.get(date_field) if date_field else None}
		steps.append(step)
		if not ok and not nxt:
			nxt = {**step, "tile": tile, "mine": bool(tile and tile in tiles)}
	return {"steps": steps, "next": nxt, "done": done}


@frappe.whitelist()
def site_journey(site):
	"""2026-12-14: the simple site page: summary, the 13 steps and the NEXT STEP (open it when it is this person's work)."""
	if not can_view_sites():
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	if frappe.has_permission("UG Site", "read") and not frappe.has_permission("UG Site", "read", doc=site):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	d = frappe.db.get_value("UG Site", site, SIMPLE_FIELDS, as_dict=True)
	if not d:
		frappe.throw(_("Site {0} not found").format(site))
	_access, tiles = my_tiles()
	j = journey(d, tiles)
	from urllib.parse import urlparse

	# 2026-12-14: user's ask - full details open in the app only for people who need the app (Field Work); the others
	# go to the site's page on the Frappe desk (the path is joined to the app's server address on the phone)
	from underground.employee import full_site_in_app

	extra = {"open_in_app": full_site_in_app(), "desk_path": urlparse(frappe.utils.get_url_to_form("UG Site", site)).path}  # 2026-12-14: Full Site in App
	keep = ("name", "node_id", "node_name", "job_id", "zone", "district", "route", "work_type", "current_stage",
	        "stage_overdue", "site_ageing", "final_ug_status", "on_hold", "project_manager", "execution_vendor",
	        "td_scope_km", "td_cumulative_km")
	return {"site": {k: d.get(k) for k in keep}, "can_open": bool(frappe.has_permission("UG Site", "read", doc=site)), **extra, **j}


# ---- 2026-12-14: phase 2 - one simple work list per tile: each card = one site / item and ONE action button
LIST_FIELDS = ["name", "node_id", "node_name", "district", "stage_overdue", "current_stage"]  # 2026-12-14: card text


def _sites(filters, or_filters=None, extra=()):
	"""2026-12-14: the person's sites (desk rules) with the card fields."""
	return frappe.get_list("UG Site", fields=LIST_FIELDS + list(extra), filters={"final_ug_status": "Active", **filters},
	                       or_filters=or_filters, order_by="stage_overdue desc, modified desc", limit_page_length=200)


def _card(d, action, screen, params, sub=None):
	"""2026-12-14: one card of a work list."""
	return {"key": d.name, "site": d.get("ug_site") or d.name, "title": d.node_id or d.name, "sub": sub or d.get("node_name") or "",
	        "late": bool(cint(d.get("stage_overdue"))), "action": _(action), "screen": screen, "params": params}


def _l_my_surveys(user):  # 2026-12-14: survey team / PM - surveys given to me, not done
	return _("My Surveys"), [_card(d, "Start Survey", "survey", {"site": d.name}, d.survey_planned_date and _("Planned: {0}").format(frappe.format(d.survey_planned_date, "Date")))
	                         for d in _sites({"survey_assigned_to": user, "survey_status": ["!=", "Done"]}, extra=["survey_planned_date"])]


def _l_survey(user):  # 2026-12-14: PM - my sites whose survey is not done (or needs correction)
	return _("Survey"), [_card(d, "Open Survey", "survey", {"site": d.name}, _(d.survey_status or "Pending"))
	                     for d in _sites({"pm_user": user, "survey_status": ["!=", "Done"]}, extra=["survey_status"])]


def _l_assign_survey(user):  # 2026-12-14: PM - my sites with nobody given the survey yet
	return _("Give Survey"), [_card(d, "Give Survey", "survey", {"site": d.name})
	                          for d in _sites({"pm_user": user, "survey_status": ["!=", "Done"], "survey_assigned_to": ["is", "not set"]})]


def _l_dpr(user):  # 2026-12-14: site team / PM - sites released for work, FF1 not accepted yet
	return _("Today's Work (DPR)"), [_card(d, "Add Today's Work", "dprForm", {"site": d.name}, _(d.current_stage or ""))
	                                 for d in _sites({"execution_release_date": ["is", "set"], "ff1_submission_status": ["!=", "Accepted"]})]


def _l_row(user):  # 2026-12-14: ROW team - sites where ROW is needed and not finished
	return _("ROW Sites"), [_card(d, "Update ROW", "section", {"site": d.name, "level": 4}, _(d.row_overall_status or "Pending"))
	                        for d in _sites({"row_required": ["!=", "No"], "row_overall_status": ["not in", list(ROW_DONE)]}, extra=["row_overall_status"])]


def _l_punch_points(user):  # 2026-12-14: open punch points I am responsible for (or of my sites)
	rows = frappe.get_list("UG Punch Point", fields=["name", "ug_site", "node_id", "pp_category", "issue_description", "status"],
	                       filters={"status": ["!=", "Closed"]}, or_filters={"responsible_person": user, "pm_user": user},
	                       order_by="modified desc", limit_page_length=200)
	return _("Punch Points"), [_card(d, "Clear Punch Point", "record", {"doctype": "UG Punch Point", "name": d.name},
	                                 " · ".join(filter(None, [_(d.pp_category or ""), (d.issue_description or "")[:60]]))) for d in rows]


def _l_payment(user):  # 2026-12-14: PM - my sites with a vendor: raise a payment request (Billing screen of the site)
	return _("Payment"), [_card(d, "Payment Request", "billing", {"site": d.name}, d.execution_vendor)
	                      for d in _sites({"pm_user": user, "execution_vendor": ["is", "set"]}, extra=["execution_vendor"])]


def _l_material(user):  # 2026-12-14: PM / site team - my released sites: raise a material request
	return _("Material"), [_card(d, "Ask Material", "records", {"doctype": "UG Material Request", "site": d.name}, _(d.current_stage or ""))
	                       for d in _sites({"pm_user": user, "job_id": ["is", "set"]})]


TILE_LISTS = {"my_surveys": _l_my_surveys, "survey": _l_survey, "assign_survey": _l_assign_survey, "dpr": _l_dpr,
              "row_sites": _l_row, "row_status": _l_row, "punch_points": _l_punch_points, "payment_request": _l_payment,
              "material_request": _l_material}  # 2026-12-14: tile key -> its work list


@frappe.whitelist()
def tile_list(tile):
	"""2026-12-14: the work list of a home tile - only for a tile the person's designation has."""
	_access, tiles = my_tiles()
	if tile not in tiles or tile not in TILE_LISTS:
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	title, items = TILE_LISTS[tile](frappe.session.user)
	return {"title": title, "items": items}


@frappe.whitelist()
def step_board():
	"""2026-12-14: COO / coordinator - how many sites wait at each step, and how many are late."""
	if not can_view_sites():
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	sites = simple_sites()
	board = []
	for key, label, owner, *_rest in STEPS:
		at = [x for x in sites if x["next"] and x["next"]["key"] == key]
		board.append({"key": key, "label": _(label), "owner": _(owner), "count": len(at), "late": sum(1 for x in at if x["late"])})
	return {"total": len(sites), "late": sum(1 for x in sites if x["late"]), "done": sum(1 for x in sites if not x["next"]), "steps": board}
