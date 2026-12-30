# Last edited: 2026-12-30  (SLD / Chainage fields removed - see 2026-12-30 comments; survey photos never checked on the phone - the PM is told instead; 2026-12-24: survey photo distance check on the phone only with UG Settings -> Refuse Survey Photos Far From the KMZ; 2026-12-19: SLD upload fills the SLD upload date; vendor_home: PO, KMZ and the Project Manager per site; app forms mask money like the desk - UG Settings -> See Money; site detail without po_amount; 2026-12-17  (vendor_home: Work Order per node row; 2026-12-16: vendor_home / work_order_link - the vendor sees only Job ID, Work Order and DPRs; punch point verify roles from UG Settings (PM / FF1 team); my_sites: empty list for people with no site access; survey: Site Feasibility / reason sent from the app; DPR T&D no longer taken from the app - the server counts it; My Work: Material Requests to approve (material team) / to send; site detail sends the KMZ points for the DPR photo check; My Work: no site list for people without site access; survey approval: the site's PM, then the COO; survey screen: KMZ points + photo distance for the on-phone photo check; survey screen: choice lists from the dropdown masters, survey details read-only for the PM once assigned; My Work sends the ROW approvals / releases / budgets to send; alerts: a daily digest sends its lines and each line's site, so a tap opens something); 2026-12-14  (boot says if the full site opens in the app; home location alerts open the approvals / home page; leave alerts open the leave screens); 2026-12-12  (ROW Application removed from the app lists and map; 2026-12-12: boot sends how often the phone checks new alerts; 2026-12-11: DPR detail sends the photo history; 2026-12-04: alerts / pushes say which screen to open when the site is still hidden)
# Copyright (c) 2026, huda and contributors
"""2026-11-28: read helpers and a few thin write wrappers for the UG Field mobile app (React Native / Expo,
source in the "DPR APP" project; logs in with the Frappe user, session cookie).

No business rule lives here: every list goes through frappe.get_list (the same permission_query_conditions as
the desk), every write is doc.save() / insert() of the existing doctypes, so their validations, rollups, vendor
billing and notifications run exactly as for a desk entry."""

import base64
import json
import re  # 2026-12-15: reading the lines of a daily digest alert

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, today

from underground.utils import can, get_setting  # 2026-12-16: + get_setting (photo distance for the app)
from underground.underground.doctype.ug_site.ug_site import is_site_pm  # 2026-12-16: survey PM step

SITE_LIST_FIELDS = ["name", "node_id", "node_name", "job_id", "work_type", "zone", "district", "route",
                    "current_stage", "stage_overdue", "site_ageing", "stage_sla_end_day", "final_ug_status",
                    "execution_vendor", "execution_release_date", "td_scope_km", "td_cumulative_km",
                    "td_balance_km", "cable_blowing_cumulative_km", "ibd_included", "pm_user", "vendor_user",
                    "pm_approval_status", "open_pp", "on_hold"]

SITE_DETAIL_FIELDS = SITE_LIST_FIELDS + [
	"po_number", "po_civil_length",  # 2026-12-19: po_amount left out - not shown in the app, and vendors must not get it "po_optical_length", "survey_length", "recommended_length",
	"kmz_start_latitude", "kmz_start_longitude", "kmz_latitude", "kmz_longitude", "kmz_route_length",
	"survey_status", "row_required", "row_overall_status", "project_manager", "supervisor",
	"execution_vendor_contact", "execution_start_date", "current_execution_stage", "otdr_status",
	"ff1_submission_status", "atc_status", "pp_closure_status", "total_pp", "current_blocker", "next_action",
	"material_received_qty", "material_consumed_qty", "material_balance_qty",
]

DPR_FIELDS = ["name", "ug_site", "node_id", "progress_date", "td_km", "cable_blowing_km", "ibd_m", "chambers",
              "section_chainage", "remarks", "approval_status", "rejection_reason", "vendor", "owner", "modified"]

# the DPR fields the app may set (all others come from the site / the controller)
# 2026-12-16: td_km left out - the server works it out from the Start / End photo GPS (ug_daily_progress)
DPR_INPUT = ("cable_blowing_km", "ibd_m", "chambers", "remarks")  # 2026-12-30: Section / Chainage removed (user)

# 2026-11-30: the UG Site survey fields (Survey / ROW tab) the app may set - the PM / supervisor fills the survey from
# the phone; field permlevels and the UG Site validations decide the rest, as on the desk
SURVEY_INPUT = ("survey_planned_date", "survey_spoc", "survey_status", "survey_actual_date", "survey_length",
                "survey_tapping_point", "survey_start_latitude", "survey_start_longitude", "survey_latitude",
                "survey_longitude", "survey_remarks", "length_extension_recommendation", "length_extension_reason",
                "recommended_length",
                # 2026-12-01: SLD (the PM prepares it); Survey Photos Received is set by the server from the photos
                "sld_prepared", "airtel_sld_signature", "rkbg_sld_signature",
                # 2026-12-01: Assign Survey - the PM gives the survey to a Site Team user (ug_site alerts them)
                "survey_assigned_to",
                # 2026-12-16: test run - "Done" needs the feasibility, which the app could not send (survey stuck)
                "site_feasibility", "non_feasibility_reason")


@frappe.whitelist()
def boot():
	"""Who is logged in and what they may do (+ the session's CSRF token for the app's POST calls)."""
	from underground.employee import full_site_in_app, site_desk_path  # 2026-12-14: full site in app or on the desk

	user = frappe.session.user
	roles = set(frappe.get_roles(user))
	vendor = frappe.db.get_value("UG Vendor", {"user": user}, "name")
	return {
		"user": user,
		"full_name": frappe.utils.get_fullname(user),
		"language": frappe.db.get_value("User", user, "language") or "en",
		"csrf_token": frappe.sessions.get_csrf_token(),
		# 2026-11-28: the app opens only for users whose roles can read UG Site (else a clear message, not an error)
		"allowed": bool(frappe.has_permission("UG Site", "select")),
		"vendor": vendor,
		"is_vendor": bool("UG Vendor" in roles or vendor),
		"is_pm": "UG Project Manager" in roles or can("roles_dpr_approve"),
		# 2026-12-16: user - a vendor sees only its sites' Job ID, its Work Order and DPRs (vendor_home), nothing else
		"vendor_only": _vendor_only(user),
		"can": {
			"dpr_approve": can("roles_dpr_approve"),
			# 2026-12-16: the COO, or a PM (step 1 on own sites)
			"survey_approve": bool(can("roles_survey_approve") or is_site_pm()),
			"coo_decide": coo_can(),  # 2026-12-01: PM allocation approval (MIS -> COO -> PM)
			"rate_send": can("roles_vendor_rate_send"),
			"dpr_create": frappe.has_permission("UG Daily Progress", "create"),
		},
		# 2026-12-01: the field records this user may open / create in the app (Role Permissions)
		"docs": {dt: {"read": bool(frappe.has_permission(dt, "read")), "create": bool(frappe.has_permission(dt, "create"))}
		         for dt in APP_DOCTYPES},
		# 2026-12-12: the phone checks the bell alerts this often and shows new ones as phone notifications (0 = off)
		"alert_check_seconds": cint(frappe.db.get_single_value("UG Settings", "mobile_alert_check_seconds")),
		# 2026-12-15: ... and every this many minutes while the app is closed (background task, no Firebase; 0 = off)
		"background_check_minutes": cint(frappe.db.get_single_value("UG Settings", "mobile_background_check_minutes")),
		# 2026-12-14: user's ask - the full site opens in the app only for its designation (else the Frappe desk page)
		"full_site_in_app": full_site_in_app(user),
		"site_desk_path": site_desk_path(),
	}


def _vendor_only(user):
	from underground.permission import _vendor_only as vendor_only  # 2026-12-16: one rule for desk and app

	return vendor_only(user)


@frappe.whitelist()
def vendor_home():
	"""2026-12-16: the vendor's app home - per site: Job ID, node, its approved Work Order (open the PDF with
	work_order_link) and its latest DPRs; the vendor adds DPRs from here too.
	2026-12-19: user - the vendor sees only these site details: the PO (number, dates, lengths, line items - no rates or
	amounts), the KMZ (route length, tapping point; the route map opens in the app) and the Project Manager who
	assigned him (name, phone). Everything else of the site stays hidden."""
	sites = frappe.get_list("UG Site", fields=["name", "node_id", "node_name", "job_id", "district", "current_stage",
	                                           # 2026-12-19: PO + KMZ (no money fields: po_amount is never sent)
	                                           "po_number", "po_start_date", "po_end_date", "po_civil_length",
	                                           "po_optical_length", "kmz_received", "kmz_route_length", "kmz_tapping_point",
	                                           "pm_user"],
	                        filters={"final_ug_status": ["!=", "Truncated"]}, order_by="modified desc", limit_page_length=0)
	names = [s.name for s in sites] or [""]
	# 2026-12-19: PO line items of these sites - what is to be done, without rate / amount
	po_lines = {}
	for line in frappe.get_all("UG PO Line", filters={"parenttype": "UG Site", "parentfield": "po_lines", "parent": ["in", names]},
	                           fields=["parent", "line_item", "description", "qty", "uom"], order_by="parent, idx"):
		po_lines.setdefault(line.parent, []).append(line)
	# 2026-12-19: the Project Manager's name and phone (the vendor has no User read right: read straight from the table)
	pms = {u.name: u for u in frappe.get_all("User", filters={"name": ["in", list({s.pm_user for s in sites if s.pm_user}) or [""]]},
	                                         fields=["name", "full_name", "mobile_no", "phone"])}
	# 2026-12-17: a Work Order has several nodes now - per site: its node row (length / rate / amount) + the order's dates, total
	orders = {w.name: w for w in frappe.get_list("UG Vendor Work Order", filters={"docstatus": 1},
	                                              fields=["name", "wo_date", "period_from", "period_to", "total_amount"])}
	wos = {}
	for r in frappe.get_all("UG Vendor Work Order Line", filters={"parent": ["in", list(orders) or [""]], "ug_site": ["in", names]},
	                        fields=["parent", "ug_site", "length_m", "rate_per_m", "amount"]):
		wos[r.ug_site] = frappe._dict(orders[r.parent], length_m=r.length_m, rate_per_m=r.rate_per_m, amount=r.amount)
	dprs = {}
	for d in frappe.get_list("UG Daily Progress", fields=["name", "ug_site", "progress_date", "approval_status", "td_km"],
	                         filters={"ug_site": ["in", names]}, order_by="progress_date desc", limit_page_length=300):
		dprs.setdefault(d.ug_site, [])
		if len(dprs[d.ug_site]) < 5:  # 2026-12-16: last 5 per site
			dprs[d.ug_site].append(d)
	for s in sites:
		s.work_order, s.dprs = wos.get(s.name), dprs.get(s.name, [])
		s.po_lines = po_lines.get(s.name, [])  # 2026-12-19: PO items, no money
		pm = pms.get(s.pop("pm_user", None))  # 2026-12-19: the user id itself is not sent
		s.pm = {"name": pm.full_name, "phone": pm.mobile_no or pm.phone} if pm else None
	return sites


@frappe.whitelist()
def work_order_link(name):
	"""2026-12-16: a short-lived link to the Work Order PDF for the phone's browser."""
	from underground.underground.doctype.ug_vendor_work_order.ug_vendor_work_order import pdf_link

	return pdf_link(name)


@frappe.whitelist()
def my_sites():
	"""The user's sites (desk permission rules) with today's DPR status."""
	if not frappe.has_permission("UG Site", "read"):  # 2026-12-16: test run - no site access (e.g. HR-only) = empty list, not an error
		return []
	sites = frappe.get_list("UG Site", fields=SITE_LIST_FIELDS, filters={"final_ug_status": ["!=", "Truncated"]},
	                        order_by="stage_overdue desc, modified desc", limit_page_length=0)
	# 2026-12-02: roles without Daily Progress access (e.g. Survey Team) get the sites without today's DPR
	todays = {d.ug_site: d for d in frappe.get_list("UG Daily Progress", fields=["name", "ug_site", "approval_status"],
	                                                 filters={"progress_date": today()}, limit_page_length=0)
	          } if frappe.has_permission("UG Daily Progress", "read") else {}
	for s in sites:
		d = todays.get(s.name)
		s.today_dpr = d.name if d else None
		s.today_dpr_status = d.approval_status if d else None
	return sites


@frappe.whitelist()
def site_detail(site):
	doc = frappe.get_doc("UG Site", site)
	doc.check_permission("read")
	out = {f: doc.get(f) for f in SITE_DETAIL_FIELDS}
	# 2026-12-02: no Daily Progress access (e.g. Survey Team) = no DPR history, the rest of the site still opens
	out["dprs"] = frappe.get_list("UG Daily Progress", fields=DPR_FIELDS, filters={"ug_site": site},
	                              order_by="progress_date desc", limit_page_length=30) \
		if frappe.has_permission("UG Daily Progress", "read") else []
	out["can_assign_vendor"] = bool(doc.has_permission("write") and doc.has_permlevel_access_to("execution_vendor", permission_type="write"))
	out["can_survey"] = can_survey(doc)  # 2026-11-30
	out["survey_actual_date"] = doc.get("survey_actual_date")  # 2026-11-30
	out["survey_approval_status"] = doc.get("survey_approval_status")  # 2026-12-01
	# 2026-11-30: the survey photos (desk or app) on the site screen for the PM
	out["survey_photos"] = [{"photo": r.photo, "caption": r.caption, "latitude": r.latitude, "longitude": r.longitude,
	                         "taken_on": r.get("taken_on")} for r in doc.get("survey_photos") or [] if r.photo]
	out["photo_check"] = photo_check(doc)  # 2026-12-16: the DPR screen checks each photo's distance on the phone too
	out["commercial"] = None
	if frappe.has_permission("UG Vendor Commercial", "read"):
		rows = frappe.get_list("UG Vendor Commercial", filters={"site": site},
		                       fields=["name", "vendor", "vendor_rate", "approved_rate", "approval_status", "survey_length",
		                               "extn_length", "total_length", "projected_cost", "rejection_reason"], limit_page_length=1)
		out["commercial"] = rows[0] if rows else None
	return out


@frappe.whitelist()
def site_map(site):
	"""2026-11-30: what the desk KMZ map shows (UG Site form, render_kmz_map): Pre / Post-Survey KMZ (GeoJSON kept on the
	site), the survey track (survey start / end + geo-tagged survey photos) (2026-12-12: ROW stretches gone with the ROW Application)."""
	doc = frappe.get_doc("UG Site", site)
	doc.check_permission("read")
	return {
		"name": doc.name, "node_id": doc.node_id, "node_name": doc.node_name,
		"kmz_map": doc.get("kmz_map"), "post_survey_kmz_map": doc.get("post_survey_kmz_map"),
		"kmz_route_length": doc.get("kmz_route_length"), "kmz_existing_route_length": doc.get("kmz_existing_route_length"),
		"survey_length": doc.get("survey_length"),
		"survey_start": [doc.get("survey_start_latitude"), doc.get("survey_start_longitude")],
		"survey_end": [doc.get("survey_latitude"), doc.get("survey_longitude")],
		"survey_photos": [{"lat": r.latitude, "lon": r.longitude, "caption": r.caption} for r in (doc.get("survey_photos") or [])
		                  if flt(r.latitude) and flt(r.longitude)],
		"row": [],  # 2026-12-12: ROW Application (and its map stretches) removed
	}


@frappe.whitelist()
def vendors():
	"""Active vendors for the PM's Assign Vendor list."""
	return frappe.get_list("UG Vendor", filters={"is_active": 1}, fields=["name", "vendor_type", "contact_no"],
	                       order_by="name asc", limit_page_length=0)


@frappe.whitelist()
def pm_pending():
	"""The PM's actions for today: DPRs to approve, vendor rates to send, assignments to accept, late sites."""
	out = {"dprs": [], "rates": [], "assignments": [], "late": [], "punch_points": []}
	if can("roles_dpr_approve"):
		out["dprs"] = frappe.get_list("UG Daily Progress", fields=DPR_FIELDS, filters={"approval_status": "Pending"},
		                              order_by="progress_date asc", limit_page_length=100)
	if can("roles_vendor_rate_send") and frappe.has_permission("UG Vendor Commercial", "read"):
		out["rates"] = frappe.get_list("UG Vendor Commercial", filters={"approval_status": ["in", ["Draft", "Rejected"]]},
		                               fields=["name", "site", "job_id", "node_name", "vendor", "vendor_rate",
		                                       "approval_status", "rejection_reason", "total_length"],
		                               limit_page_length=100)
	user = frappe.session.user
	# 2026-12-02: the person's own assignments waiting for their acceptance (PM, Supervisor). The site itself is hidden
	# from them until they accept (permission.HIDDEN_ASSIGNMENT), so this reads only their own rows, few fields
	from underground.underground.doctype.ug_site.ug_site import ASSIGNMENTS

	out["assignments"] = []
	for kind, a in ASSIGNMENTS.items():
		p = a["prefix"]
		for r in frappe.get_all("UG Site", filters={a["user_field"]: user, f"{p}_approval_status": "Pending"},
		                        fields=["name", "node_id", "node_name", "zone", "work_type", f"{p}_request_date as request_date"],
		                        limit_page_length=100):
			r.update({"kind": kind, "pm_request_date": r.request_date})
			out["assignments"].append(r)
	# 2026-12-16: only for people who may see sites (HR-only employees have no UG Site access - it errored)
	out["late"] = frappe.get_list("UG Site", fields=["name", "node_id", "node_name", "current_stage", "site_ageing",
	                                                "stage_sla_end_day"],
	                              filters={"stage_overdue": 1, "final_ug_status": "Active"},
	                              limit_page_length=100) if frappe.has_permission("UG Site", "read") else []
	# 2026-12-01: surveys waiting for the PM's approval
	# 2026-12-16: PM first (own sites), then the COO
	from underground.underground.doctype.ug_site.ug_site import surveys_waiting

	out["surveys"] = sorted(surveys_waiting(["node_id", "node_name", "survey_actual_date", "survey_done_by", "survey_length"]),
	                        key=lambda r: str(r.survey_actual_date or ""))
	# 2026-12-01: COO - PM allocations waiting for approval (MIS assigned, COO approves, then the PM is asked)
	out["coo"] = frappe.get_list("UG Site", fields=["name", "node_id", "node_name", "project_manager", "pm_request_date",
	                                               "zone", "work_type"],
	                             filters={"pm_approval_status": "With COO"}, order_by="modified asc",
	                             limit_page_length=100) if coo_can() else []
	# 2026-12-01: COO - deployment plans sent for approval (ug_site.decide_deployment_plan)
	from underground.underground.doctype.ug_site import ug_site
	from underground.underground.doctype.ug_punch_point import ug_punch_point

	roles = set(frappe.get_roles())
	out["plans"] = frappe.get_list("UG Site", fields=["name", "node_id", "node_name", "project_manager"],
	                               filters={"deployment_plan_status": "Pending COO"}, order_by="modified asc",
	                               limit_page_length=100) if getattr(ug_site, "DEPLOY_APPROVERS", set()) & roles else []
	# 2026-12-01: cleared punch points to verify (ug_punch_point.verify_punch_point) - 2026-12-16: PM / FF1 team
	out["pp_verify"] = frappe.get_list("UG Punch Point", fields=["name", "ug_site", "node_id", "pp_category", "issue_description",
	                                                            "nc_resolved_date"],
	                                   filters={"status": "Closed", "verification_status": "Pending Verification"},
	                                   order_by="modified asc", limit_page_length=100) \
		if can(ug_punch_point.VERIFY_KEY) else []  # 2026-12-16: roles from UG Settings
	# 2026-12-02: DPRs the PM sent back for correction (the team corrects and saves; it goes back to the PM)
	# 2026-12-02: + Rejected (user's rule: anything rejected is corrected and sent again)
	out["corrections"] = frappe.get_list("UG Daily Progress", fields=DPR_FIELDS,
	                                     filters={"approval_status": ["in", ["Needs Correction", "Rejected"]]},
	                                     order_by="progress_date asc", limit_page_length=100) \
		if frappe.has_permission("UG Daily Progress", "write") else []
	# 2026-12-02: everything else that was rejected / returned to this person, with the reason and where to correct it
	out["rejected"] = rejected_for(user)
	# 2026-12-01: surveys given to me (Assign Survey) and not done yet
	# 2026-12-02: lists filtered on fields of a level the role cannot read (e.g. UG Accounts: survey / execution) are
	# refused by Frappe v16 - such a role simply gets an empty list
	out["my_surveys"] = safe_list("UG Site", fields=["name", "node_id", "node_name", "survey_planned_date"],
	                              filters={"survey_assigned_to": user, "survey_status": ["!=", "Done"]},
	                              limit_page_length=100)
	# 2026-12-01: open punch points on me or on my sites
	if frappe.has_permission("UG Punch Point", "read"):
		out["punch_points"] = frappe.get_list("UG Punch Point", fields=["name", "ug_site", "node_id", "pp_category", "status",
		                                                               "issue_description", "date_assigned", "current_ageing"],
		                                      filters={"status": ["!=", "Closed"]},
		                                      or_filters={"responsible_person": user, "pm_user": user},
		                                      order_by="date_assigned asc", limit_page_length=100)
	# 2026-11-30: the PM's own active sites that still have no execution vendor (PM assigns it from the app)
	out["no_vendor"] = safe_list("UG Site", fields=["name", "node_id", "node_name", "current_stage", "pm_approval_status"],
	                             filters={"pm_user": user, "final_ug_status": "Active", "execution_vendor": ["is", "not set"]},
	                             limit_page_length=100)
	from underground.row_money import app_work

	out["row"] = app_work(user)  # 2026-12-15: ROW budget / payment work (COO, CFO, Accounts, ROW Manager)
	from underground import material_approval

	out["material"] = material_approval.app_work(user)  # 2026-12-16: Material Requests to approve / to send
	return out


def safe_list(doctype, **kwargs):
	"""2026-12-02: frappe.get_list, but [] when the user's role may not filter on those fields (permission level)."""
	try:
		return frappe.get_list(doctype, **kwargs)
	except frappe.PermissionError:
		# drop the "not permitted" message the query left for this request
		if getattr(frappe.local, "message_log", None):
			frappe.local.message_log = []
		return []


@frappe.whitelist(methods=["POST"])
def save_dpr(ug_site, progress_date, values=None):
	"""Make or update the one DPR of a site and day (an offline retry finds the same record, no duplicate).
	Runs the DPR controller as the desk does."""
	values = frappe.parse_json(values) or {}
	name = frappe.db.get_value("UG Daily Progress", {"ug_site": ug_site, "progress_date": getdate(progress_date)})
	doc = frappe.get_doc("UG Daily Progress", name) if name else frappe.new_doc("UG Daily Progress")
	if not name:
		doc.update({"ug_site": ug_site, "progress_date": getdate(progress_date)})
	for f in DPR_INPUT:
		if f in values:
			doc.set(f, values[f])
	doc.save()
	return {"name": doc.name, "approval_status": doc.approval_status}


@frappe.whitelist(methods=["POST"])
def add_dpr_photo(dpr, client_id, data, latitude=None, longitude=None, taken_on=None, accuracy=None, caption=None):
	"""One camera photo for a DPR: a private Frappe File attached to the DPR and a row in its Photos table with
	GPS + time. client_id makes a retry safe (the same photo is not added twice)."""
	doc = frappe.get_doc("UG Daily Progress", dpr)
	doc.check_permission("write")
	fname = f"{frappe.scrub(client_id)}.jpg"
	existing = frappe.db.get_value("File", {"file_name": fname, "attached_to_doctype": doc.doctype,
	                                        "attached_to_name": doc.name}, "file_url")
	if existing and any(r.photo == existing for r in doc.photos):
		return {"file_url": existing, "duplicate": 1}
	if not existing:
		existing = attach_photo(doc, "photos", fname, data)  # 2026-11-30: shared with add_survey_photo
	row = {"photo": existing, "caption": caption, "latitude": flt(latitude), "longitude": flt(longitude),
	       "taken_on": taken_on, "gps_accuracy": flt(accuracy)}
	# 2026-11-30: a named photo (e.g. "Start port" / "End port") is one per DPR - a retake replaces the old row
	same = [r for r in doc.photos if caption and (r.caption or "").strip().lower() == caption.strip().lower()]
	if same:
		same[0].update(row)
	else:
		doc.append("photos", row)
	doc.save()
	return {"file_url": existing}


@frappe.whitelist()
def dpr_detail(name):
	doc = frappe.get_doc("UG Daily Progress", name)
	doc.check_permission("read")
	out = {f: doc.get(f) for f in DPR_FIELDS}
	out["photos"] = [{"photo": r.photo, "caption": r.caption, "latitude": r.latitude, "longitude": r.longitude,
	                  "taken_on": r.taken_on, "gps_accuracy": r.gps_accuracy} for r in doc.photos]
	# 2026-12-11: replaced / removed photos (after a reject and retake), newest first
	out["photo_history"] = [{"photo": r.photo, "caption": r.caption, "replaced_on": r.replaced_on, "status_then": r.status_then,
	                         "pm_remarks": r.pm_remarks} for r in reversed(doc.get("photo_history") or [])]
	return out


def attach_photo(doc, fieldname, fname, data):
	"""2026-11-30: a camera photo (base64) as a private File attached to doc's photo table; returns its file_url."""
	if "," in (data or ""):
		data = data.split(",", 1)[1]
	f = frappe.get_doc({"doctype": "File", "file_name": fname, "attached_to_doctype": doc.doctype,
	                    "attached_to_name": doc.name, "attached_to_field": fieldname, "is_private": 1,
	                    "content": base64.b64decode(data)})
	f.insert()
	return f.file_url


def coo_can():
	"""2026-12-01: may this user decide PM allocations (the same roles ug_site.coo_decide_assignment accepts)."""
	from underground.underground.doctype.ug_site.ug_site import COO_ROLE

	return bool({COO_ROLE, "UG Admin", "System Manager"} & set(frappe.get_roles()))


def lock_levels():
	"""2026-12-02: the sections that can be saved permanently (ug_site.SECTIONS)."""
	from underground.underground.doctype.ug_site.ug_site import SECTIONS

	return set(SECTIONS)


def unlock_allowed():
	"""2026-12-02: COO / ERP admin / MIS (ug_site.can_unlock)."""
	from underground.underground.doctype.ug_site import ug_site

	return bool(ug_site.can_unlock()) if hasattr(ug_site, "can_unlock") else False


@frappe.whitelist(methods=["POST"])
def lock_site_section(site, fieldname):
	"""2026-12-02: "Save permanently" of the section that holds fieldname - used by the app after a survey and its
	photos are sent (the desk's section_lock_request; the UG Site lock rules decide)."""
	doc = frappe.get_doc("UG Site", site)
	doc.check_permission("write")
	df = doc.meta.get_field(fieldname)
	if not df or cint(df.permlevel) not in lock_levels():
		frappe.throw(_("{0} cannot be saved permanently.").format(fieldname))
	# 2026-12-02: a survey waiting for approval (or rejected) is not locked - MIS could not approve it, nor the team correct it
	if cint(df.permlevel) == cint(doc.meta.get_field("survey_approval_status").permlevel) \
			and doc.get("survey_approval_status") in ("Pending", "Pending COO", "Rejected"):  # 2026-12-16: + Pending COO
		frappe.throw(_("The survey is waiting for approval: it can be saved permanently after it is approved."))
	doc.section_lock_request = json.dumps([cint(df.permlevel)])
	doc.save()
	return {"locked_sections": doc.get("locked_sections")}


def survey_locked(doc):
	"""2026-12-01: is the section holding the survey fields locked (ug_site section lock; section = field permlevel)."""
	from underground.underground.doctype.ug_site.ug_site import section_list

	return cint(doc.meta.get_field("survey_status").permlevel) in section_list(doc.get("locked_sections"))


def can_survey(doc):
	"""2026-11-30: may this user fill the site's survey (write on the site + the survey fields' permlevel)."""
	return bool(doc.has_permission("write") and doc.has_permlevel_access_to("survey_status", permission_type="write"))


@frappe.whitelist()
def survey_detail(site):
	"""2026-11-30: a site's survey (UG Site, Survey / ROW tab) for the app's Survey screen."""
	from underground.underground.doctype.ug_site.ug_site import survey_decider  # 2026-12-16

	doc = frappe.get_doc("UG Site", site)
	doc.check_permission("read")
	out = {f: doc.get(f) for f in SURVEY_INPUT}
	out.update({
		"name": doc.name, "node_id": doc.node_id, "node_name": doc.node_name, "po_civil_length": doc.po_civil_length,
		"kmz_route_length": doc.get("kmz_route_length"), "post_survey_kmz": doc.get("post_survey_kmz"),
		"survey_authorities": [r.authority_type for r in doc.get("survey_authorities") or []],
		# the master list (ROW Authority Type) is the choice list, as in the desk MultiSelect
		"authority_types": frappe.get_all("ROW Authority Type", pluck="name", order_by="name asc"),
		"photos": [{"photo": r.photo, "caption": r.caption, "latitude": r.latitude, "longitude": r.longitude,
		            "taken_on": r.get("taken_on")} for r in doc.get("survey_photos") or []],
		"can_edit": can_survey(doc),
		# 2026-12-01: approval, photos received (server-set), SLD file
		"survey_approval_status": doc.get("survey_approval_status"), "survey_done_by": doc.get("survey_done_by"),
		"survey_approved_by": doc.get("survey_approved_by"), "survey_approved_on": doc.get("survey_approved_on"),
		"survey_rejection_reason": doc.get("survey_rejection_reason"), "survey_photos_received": doc.get("survey_photos_received"),
		"sld_file": doc.get("sld_file"), "kmz_type": doc.get("kmz_type"),
		"can_approve": bool(survey_decider(doc)),  # 2026-12-16: the PM's step, then the COO's
		# 2026-12-02: the approver's own survey is approved at once, so the app may offer "Save permanently" to them
		"can_approve_role": bool(can("roles_survey_approve") and doc.pm_user in (None, "", frappe.session.user)),  # 2026-12-16
		"can_sld": bool(doc.has_permission("write") and doc.has_permlevel_access_to("sld_file", permission_type="write")),
		# 2026-12-01: the Survey & SLD section saved permanently (UG Site section lock) - the app shows it read-only
		"locked": survey_locked(doc),
		# 2026-12-02: the survey section (its permission level) for "Save permanently?" and Unlock
		"level": cint(doc.meta.get_field("survey_status").permlevel), "can_unlock": survey_locked(doc) and unlock_allowed(),
		# 2026-12-16: the choice lists from the UG Dropdown masters (the app has none of its own)
		"choices": {f: [o for o in (doc.meta.get_options(f) or "").split("\n") if o]
		            for f in SURVEY_INPUT if (doc.meta.get_field(f) or frappe._dict()).fieldtype == "Select"},
		# 2026-12-16: a survey given to someone else - its details are theirs (the PM plans and assigns only)
		"team_only": doc.survey_owner_only(),
		# 2026-12-16: the phone checks each new photo against the KMZ (points + route) and the limit, before it is kept
		"photo_check": photo_check(doc, survey=True),  # 2026-12-24: survey screen
	})
	return out


def photo_check(doc, survey=False):
	"""2026-12-16: KMZ points (lon, lat) and the Photo Max Distance in metres, for the app's on-the-spot photo check."""
	from underground.utils import site_points

	points = [(flt(doc.get(f"{p}_longitude")), flt(doc.get(f"{p}_latitude"))) for p in ("kmz", "kmz_start")]
	points = [p for p in points + site_points(doc.name) if p[0] and p[1]]
	# 2026-12-26: user - survey photos are never refused (max_m 0 = no check on the phone; the PM is told); DPR photos keep it
	check = not survey
	return {"points": points, "max_m": flt(get_setting("photo_max_distance_km")) * 1000 if check else 0}


@frappe.whitelist(methods=["POST"])
def save_survey(site, values=None):
	"""2026-11-30: the survey fields from the app = UG Site doc.save(), so the desk rules run (Done needs the actual date,
	length over the PO length needs Length Extension, Survey Authorities make the ROW rows ...)."""
	values = frappe.parse_json(values) or {}
	doc = frappe.get_doc("UG Site", site)
	# 2026-12-02: a survey saved permanently is not changed (nor sent again) from the app
	if survey_locked(doc):
		frappe.throw(_("Survey & SLD is saved permanently. Only the COO, Admin or MIS can unlock it."), title=_("Section Locked"))
	for f in SURVEY_INPUT:
		if f in values:
			doc.set(f, values[f])
	if "survey_authorities" in values:
		wanted = [a for a in (values.get("survey_authorities") or []) if a]
		if wanted != [r.authority_type for r in doc.survey_authorities]:
			doc.set("survey_authorities", [{"authority_type": a} for a in wanted])
	doc.flags.survey_resubmit = True  # 2026-12-02: a rejected survey saved here goes back for approval (ug_site)
	doc.save()
	return {"name": doc.name, "survey_status": doc.survey_status}


@frappe.whitelist(methods=["POST"])
def add_survey_photo(site, client_id, data, latitude=None, longitude=None, taken_on=None, accuracy=None, caption=None):
	"""2026-11-30: one geo-tagged survey photo from the app camera = a row in the site's Survey Photos (GPS + time).
	client_id makes a retry safe."""
	doc = frappe.get_doc("UG Site", site)
	doc.check_permission("write")
	fname = f"{frappe.scrub(client_id)}.jpg"
	existing = frappe.db.get_value("File", {"file_name": fname, "attached_to_doctype": doc.doctype,
	                                        "attached_to_name": doc.name}, "file_url")
	if existing and any(r.photo == existing for r in doc.survey_photos):
		return {"file_url": existing, "duplicate": 1}
	if not existing:
		existing = attach_photo(doc, "survey_photos", fname, data)
	doc.append("survey_photos", {"photo": existing, "caption": caption, "latitude": flt(latitude),
	                             "longitude": flt(longitude), "taken_on": taken_on, "gps_accuracy": flt(accuracy)})
	doc.save()
	return {"file_url": existing}


@frappe.whitelist(methods=["POST"])
def upload_sld(site, filename, data):
	"""2026-12-01: the SLD (PDF / photo) picked on the phone = a private File attached to the site's SLD field, then
	UG Site doc.save() (SLD Prepared ticked, as the desk shows the SLD only when it is)."""
	doc = frappe.get_doc("UG Site", site)
	doc.check_permission("write")
	if "," in (data or ""):
		data = data.split(",", 1)[1]
	f = frappe.get_doc({"doctype": "File", "file_name": filename, "attached_to_doctype": doc.doctype,
	                    "attached_to_name": doc.name, "attached_to_field": "sld_file", "is_private": 1,
	                    "content": base64.b64decode(data)})
	f.insert()
	doc.sld_file = f.file_url
	doc.sld_prepared = 1
	doc.sld_upload_date = doc.sld_upload_date or today()  # 2026-12-19: SLD ticked needs its date (field checks)
	doc.save()
	return {"sld_file": doc.sld_file}


@frappe.whitelist(methods=["POST"])
def set_vendor_rate(commercial, vendor_rate, extn_length=None, send=0):
	"""PM: vendor rate on the Site Commercial (doc.save), then the same Send for Approval as the desk button."""
	from underground.vendor_billing import send_for_approval

	doc = frappe.get_doc("UG Vendor Commercial", commercial)
	doc.vendor_rate = flt(vendor_rate)
	if extn_length is not None and extn_length != "":
		doc.extn_length = flt(extn_length)
	doc.save()
	if cint(send):
		send_for_approval(doc.name)
	return frappe.db.get_value("UG Vendor Commercial", doc.name, ["name", "approval_status", "vendor_rate"], as_dict=True)


@frappe.whitelist(methods=["POST"])
def assign_vendor(site, vendor):
	"""PM: the site's execution vendor (UG Site save: field permission, the assignment flow and the Draft
	Site Commercial run as on the desk)."""
	doc = frappe.get_doc("UG Site", site)
	doc.execution_vendor = vendor
	doc.save()
	return {"execution_vendor": doc.execution_vendor, "vendor_user": doc.vendor_user}


@frappe.whitelist()
def vendor_billing(site):
	"""2026-11-30: a site's vendor billing for the app - today's slab eligibility (the same vendor_billing.fill_commercial
	as the desk form, worked out in memory, nothing saved) and its payment requests."""
	from underground.vendor_billing import fill_commercial

	name = frappe.db.get_value("UG Vendor Commercial", {"site": site})
	if not name:
		return None
	doc = frappe.get_doc("UG Vendor Commercial", name)
	doc.check_permission("read")
	fill_commercial(doc)
	keys = ("slab", "percent", "basis", "amount", "eligible", "requested", "paid", "can_request", "condition")
	return {
		"name": doc.name, "vendor": doc.vendor, "approval_status": doc.approval_status,
		"rate": doc.approved_rate if doc.approval_status == "Approved" else doc.vendor_rate,
		"total_length": doc.total_length, "projected_cost": doc.projected_cost, "total_requested": doc.total_requested,
		"total_paid": doc.total_paid, "balance_amount": doc.balance_amount, "can_request_now": doc.can_request_now,
		"slabs": [{k: r.get(k) for k in keys} for r in doc.slabs],
		"payments": frappe.get_list("UG Vendor Payment", filters={"site": site, "docstatus": ["<", 2]},
		                            fields=["name", "slab", "amount", "request_date", "docstatus", "payment_status", "paid_on",
		                                    "tds_amount", "net_paid", "payment_ref"], order_by="creation desc",
		                            limit_page_length=50),
		"can_raise": bool(frappe.has_permission("UG Vendor Payment", "create")),
	}


@frappe.whitelist(methods=["POST"])
def raise_payment(site, slab, amount, remarks=None):
	"""2026-11-30: PM's Vendor Payment Request from the app = a submitted UG Vendor Payment, as on the desk. Its own
	validate blocks a request over what the slab allows today (rate not approved, slab not reached, already taken)."""
	doc = frappe.new_doc("UG Vendor Payment")
	doc.update({"site": site, "slab": slab, "amount": flt(amount), "remarks": remarks})
	doc.insert()
	doc.submit()
	return {"name": doc.name, "amount": doc.amount}


@frappe.whitelist(methods=["POST"])
def register_push(token, platform=None, device_name=None, app_version=None):
	"""2026-11-30: the phone's push token for the logged-in user (one UG Push Device per token; a phone that changes
	hands moves to the new user)."""
	if not token or frappe.session.user == "Guest":
		return
	values = {"user": frappe.session.user, "enabled": 1, "platform": platform, "device_name": device_name,
	          "app_version": app_version, "last_seen": frappe.utils.now_datetime()}
	name = frappe.db.get_value("UG Push Device", {"token": token})
	doc = frappe.get_doc("UG Push Device", name) if name else frappe.new_doc("UG Push Device")
	doc.update({"token": token, **values})
	doc.flags.ignore_permissions = True
	doc.save()
	return doc.name


@frappe.whitelist(methods=["POST"])
def unregister_push(token):
	"""2026-11-30: logout - no more pushes to this phone for this user."""
	name = frappe.db.get_value("UG Push Device", {"token": token, "user": frappe.session.user})
	if name:
		frappe.db.set_value("UG Push Device", name, "enabled", 0)


@frappe.whitelist()
def notifications(limit=50):
	rows = frappe.get_list("Notification Log", filters={"for_user": frappe.session.user},
	                       fields=["name", "subject", "document_type", "document_name", "read", "creation",
	                               "email_content"],  # 2026-12-15: + email_content - the lines of a daily digest
	                       order_by="creation desc", limit_page_length=cint(limit) or 50)
	from underground.push import site_of

	for r in rows:
		r.screen = open_screen(frappe.session.user, r.document_type, r.document_name)  # 2026-12-04
		# 2026-12-12: the site to open when the app shows this alert as a phone notification and it is tapped
		r.site = None if r.screen else site_of(r.document_type, r.document_name)
		# 2026-12-15: fix - a daily digest ("UG alerts: ...") has no record, so a tap opened nothing; the app now shows its
		# lines, and a tap on a line opens that line's site
		r.lines = digest_lines(r.email_content) if not r.document_type else []
		r.pop("email_content", None)  # 2026-12-15: the app gets the lines, not the HTML
	return rows


DIGEST_LINK = re.compile(r'href="[^"]*/(?:app|desk)/([^/"]+)/([^/"?#]+)')  # 2026-12-15: a record link in a digest line


def digest_lines(html):
	"""2026-12-15: a digest's lines (tasks.Digest: <h4>alert (n)</h4><ul><li>line</li>...</ul>) as
	[{"title", "text", "site"}] - "site" is the UG Site the line's link points to (directly or through its record)."""
	from urllib.parse import unquote

	from frappe.utils import strip_html

	from underground.push import site_of

	slugs = {}  # 2026-12-15: "ug-punch-point" -> "UG Punch Point", for the record types in the links
	out = []
	for title, body in re.findall(r"<h4>(.*?)</h4>\s*<ul>(.*?)</ul>", html or "", re.S):  # 2026-12-15: one block per alert
		for item in re.findall(r"<li>(.*?)</li>", body, re.S):  # 2026-12-15: one line per record
			site = None
			m = DIGEST_LINK.search(item)
			if m:
				slug, name = m.group(1), unquote(m.group(2))
				if slug not in slugs:  # 2026-12-15: the doctype whose URL slug this is
					slugs[slug] = frappe.db.get_value("DocType", {"name": ["like", slug.replace("-", " ")]}, "name")
				doctype = slugs[slug]
				site = site_of(doctype, name) if doctype and frappe.db.exists(doctype, name) else None
			out.append({"title": strip_html(title), "text": strip_html(item), "site": site})
	return out


def open_screen(user, doctype, name):
	"""2026-12-04: a site assigned to the user is hidden from them until they accept it, and a site they were taken off
	is no longer theirs - a tap on such an alert opens My Work ("approvals": Accept / Reject there) or stays on Alerts,
	instead of a site that cannot open. None = open the record as usual."""
	if doctype == "Leave Application":  # 2026-12-14: leave alert - approver opens his dashboard, the employee his leaves
		from underground.hr_leave import is_approver

		return "leaveApprovals" if is_approver(user) else "hrLeave"
	if doctype == "Employee Home Location":  # 2026-12-14: home alert - approver opens his dashboard, the employee home
		from underground.hr_leave import is_home_approver

		return "leaveApprovals" if is_home_approver(user) else "hrPunch"
	from underground.row_money import DOCTYPES as ROW_MONEY

	if doctype in ROW_MONEY:  # 2026-12-15: ROW budget / payment alert - My Work has its Approve / Release / Send buttons
		return "approvals"
	if doctype != "UG Site" or not name or not frappe.db.exists("UG Site", name):
		return None
	from underground.underground.doctype.ug_site.ug_site import ASSIGNMENTS

	fields = [f for a in ASSIGNMENTS.values() for f in (a["user_field"], f"{a['prefix']}_approval_status")]
	site = frappe.db.get_value("UG Site", name, fields, as_dict=True) or {}
	for a in ASSIGNMENTS.values():
		if site.get(a["user_field"]) == user and site.get(f"{a['prefix']}_approval_status") == "Pending":
			return "approvals"
	if not frappe.has_permission("UG Site", "read", name, user=user):
		return "alerts"
	return None


# ---------------------------------------------------------------- 2026-12-01: UG Site sections (role sheet)
# The app shows each UG Site section (one permission level, ug_site.SECTIONS) as the user's roles allow: hidden when the
# user cannot read that level, editable when they can write it and the section is not saved permanently (locked).
# Nothing about roles is written here - Role Permissions on UG Site decide, as on the desk.
INPUT_TYPES = ("Data", "Small Text", "Long Text", "Text", "Int", "Float", "Currency", "Percent", "Date", "Select", "Check")
SHOW_TYPES = INPUT_TYPES + ("Link", "Datetime", "Attach", "Attach Image", "Table", "Table MultiSelect", "Read Only")


PLAN_FIELD = "deployment_plan"  # 2026-12-01: UG Site deployment plan (MIS / PM fill it, the COO approves it)
SITE_PATH = "underground.underground.doctype.ug_site.ug_site"


def site_access(doc):
	from underground.underground.doctype.ug_site.ug_site import SECTIONS, locked_levels

	doc.check_permission("read")
	read = set(doc.get_permlevel_access("read") or []) | {0}
	write = set(doc.get_permlevel_access("write") or []) if doc.has_permission("write") else set()
	sections = dict(SECTIONS)
	# 2026-12-01: the deployment plan and the management remarks (COO / Management Rep / Advisor) sit on the site's
	# general level; the app shows them as one section (the server's role guards decide who fills what)
	plan = doc.meta.get_field(PLAN_FIELD)
	if plan and cint(plan.permlevel) not in sections:
		sections = {cint(plan.permlevel): "Deployment Plan & Management", **sections}
	return sections, read, write, locked_levels(doc)  # 2026-12-02: PO / KMZ lock separately on the desk


def mask_out(doctype, fields, values):
	"""2026-12-19: role test - the app sent real PO value / rates / ROW money to field roles: its forms are built from the
	document, which Frappe does not mask (only the desk form and lists are). Same rule as the desk: fields marked Mask,
	for roles not in UG Settings -> See Money, go out as XXXXXXXX - in the field values, the show-condition values and
	child table rows. Only the answer is masked; the document (and so saving) keeps the real figures."""
	from frappe.model.db_query import mask_field_value  # 2026-12-19: Frappe's own XXXXXXXX

	hidden = {df.fieldname: df for df in frappe.get_meta(doctype).get_masked_fields()}  # 2026-12-19: masked for this user
	for key in [k for k in values if k in hidden]:
		values[key] = mask_field_value(hidden[key], values[key])
	for f in fields:
		if f.get("fieldname") in hidden and not isinstance(f.get("value"), list):
			f["value"] = mask_field_value(hidden[f["fieldname"]], f.get("value"))
		elif f.get("fieldtype") in ("Table", "Table MultiSelect") and isinstance(f.get("value"), list) and f.get("options"):
			child = {df.fieldname: df for df in frappe.get_meta(f["options"]).get_masked_fields(parenttype=doctype)}
			for row in f["value"]:  # 2026-12-19: e.g. PO line rate / amount
				for key in [k for k in row if k in child]:
					row[key] = mask_field_value(child[key], row[key])
	return fields, values


def drop_masked(doctype, values):
	"""2026-12-19: a value the user only sees as XXXXXXXX is never written back from the app (it would save as 0)."""
	hidden = {df.fieldname for df in frappe.get_meta(doctype).get_masked_fields()}  # 2026-12-19: masked for this user
	return {k: v for k, v in (values or {}).items() if k not in hidden}


def table_field(doc, df, f):
	"""2026-12-01: a child table for the app - photo tables as photos, others as rows with their input columns."""
	if df.options == "UG Photo":
		f["fieldtype"] = "Photos"
		f["value"] = [{"photo": r.photo, "caption": r.caption, "latitude": r.latitude, "longitude": r.longitude,
		               "taken_on": r.get("taken_on")} for r in doc.get(df.fieldname) or [] if r.photo]
		return f
	child = frappe.get_meta(df.options)
	cols = [c for c in child.fields if c.fieldtype in CHILD_INPUT and not c.hidden]
	f["columns"] = [{"fieldname": c.fieldname, "label": _(c.label or c.fieldname), "fieldtype": c.fieldtype,
	                 "options": c.options, "reqd": c.reqd, "editable": bool(f["editable"] and not c.read_only)} for c in cols]
	f["value"] = [dict({c.fieldname: r.get(c.fieldname) for c in cols}, name=r.name) for r in doc.get(df.fieldname) or []]
	return f


def set_child_rows(doc, df, value):
	"""2026-12-01: child rows from the app - kept rows edited in place (their read-only figures stay), new rows added,
	removed rows dropped."""
	child = frappe.get_meta(df.options)
	inputs = [c.fieldname for c in child.fields if c.fieldtype in CHILD_INPUT and not c.read_only]
	old = {r.name: r for r in doc.get(df.fieldname) or []}
	rows = []
	for r in value or []:
		row = old.get(r.get("name")) or frappe.new_doc(df.options, parent_doc=doc, parentfield=df.fieldname)
		row.update({k: r.get(k) for k in inputs if k in r})
		rows.append(row)
	doc.set(df.fieldname, [])
	for i, row in enumerate(rows, 1):
		row.idx = i  # 2026-12-02: the app's order (append keeps an old idx, which gave duplicates after a delete)
		doc.append(df.fieldname, row)


def site_actions(doc, level, editable):
	"""2026-12-01: desk buttons of a site section that the app shows too (same server methods)."""
	from underground.underground.doctype.ug_site import ug_site

	plan = doc.meta.get_field(PLAN_FIELD)
	roles = set(frappe.get_roles())
	if plan and cint(plan.permlevel) == level and getattr(ug_site, "DEPLOY_SENDERS", set()) & roles \
			and doc.get(PLAN_FIELD) and doc.get("deployment_plan_status") != "Pending COO" \
			and doc.get("deployment_plan_status") != "Approved":
		return [{"label": _("Send to COO"), "method": f"{SITE_PATH}.send_deployment_plan", "args": {"site": doc.name}}]
	return []


@frappe.whitelist()
def site_sections(site):
	"""2026-12-01: the sections of a site this user may see, and whether they may fill them."""
	doc = frappe.get_doc("UG Site", site)
	sections, read, write, locked = site_access(doc)
	return [{"level": level, "title": _(title), "can_write": level in write and level not in locked, "locked": level in locked}
	        for level, title in sections.items() if level in read]


@frappe.whitelist()
def site_section(site, level):
	"""2026-12-01: one section's fields (in form order, with their sub-headings and show conditions) and values."""
	doc = frappe.get_doc("UG Site", site)
	sections, read, write, locked = site_access(doc)
	level = cint(level)
	if level not in sections or level not in read:
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	editable = level in write and level not in locked
	fields, heading, conds = [], None, {"tab": None, "section": None}
	for df in doc.meta.fields:
		if df.fieldtype == "Tab Break":
			conds = {"tab": df.depends_on, "section": None}
			heading = None
			continue
		if df.fieldtype == "Section Break":
			conds["section"] = df.depends_on
			heading = _(df.label) if df.label else None
			continue
		if cint(df.permlevel) != level or df.fieldtype not in SHOW_TYPES or df.hidden:
			continue
		f = {"fieldname": df.fieldname, "label": _(df.label or df.fieldname), "fieldtype": df.fieldtype,
		     "options": df.options, "reqd": df.reqd, "heading": heading,
		     "show": [c for c in (conds["tab"], conds["section"], df.depends_on) if c],
		     "mandatory_depends_on": df.mandatory_depends_on,
		     "editable": bool(editable and df.fieldtype in INPUT_TYPES + ("Attach", "Attach Image", "Table") and not df.read_only)}
		if df.fieldtype in ("Table", "Table MultiSelect"):
			if df.fieldtype == "Table MultiSelect":
				f["editable"] = False
			table_field(doc, df, f)  # 2026-12-01: rows can be filled in the app
		else:
			f["value"] = doc.get(df.fieldname)
		fields.append(f)
	# values for the show conditions (fields of other levels the user may read)
	values = {df.fieldname: doc.get(df.fieldname) for df in doc.meta.fields
	          if cint(df.permlevel) in read and df.fieldtype in INPUT_TYPES + ("Link", "Attach", "Data", "Read Only")}
	fields, values = mask_out(doc.doctype, fields, values)  # 2026-12-19: money masked like the desk
	return {"name": doc.name, "node_id": doc.node_id, "level": level, "title": _(sections[level]), "can_write": editable,
	        "locked": level in locked, "fields": fields, "doc": values, "actions": site_actions(doc, level, editable),
	        # 2026-12-02: "Save permanently?" only for the real sections; Unlock for the COO / Admin / MIS
	        "lockable": level in lock_levels(), "can_unlock": level in locked and unlock_allowed(),
	        # 2026-12-02: the COO's decision on the deployment plan, shown on top of its section
	        "decision": decision(doc) if (doc.meta.get_field(PLAN_FIELD) and level == cint(doc.meta.get_field(PLAN_FIELD).permlevel))
	        else None}


def section_field(doc, level, fieldname, types):
	df = doc.meta.get_field(fieldname)
	if not df or cint(df.permlevel) != cint(level) or df.read_only or df.fieldtype not in types:
		frappe.throw(_("{0} cannot be set from the app.").format(fieldname))
	return df


@frappe.whitelist(methods=["POST"])
def save_site_section(site, level, values=None, lock=0):
	"""2026-12-01: the section's changed fields = UG Site doc.save(), so every desk rule (gates, section lock, rollups,
	notifications) runs. Only input fields of this section, and only when the user may write it.
	2026-12-02: lock=1 = "Save permanently" (the same section_lock_request as the desk's "Save Permanently?" box)."""
	values = drop_masked("UG Site", frappe.parse_json(values) or {})  # 2026-12-19: masked money never written back
	doc = frappe.get_doc("UG Site", site)
	if cint(lock):
		# 2026-12-02: the app's section = a permission level; it locks all its parts (PO + KMZ for level 1)
		from underground.underground.doctype.ug_site.ug_site import level_parts

		doc.section_lock_request = json.dumps(level_parts(level))
	_s, _read, write, _locked = site_access(doc)
	if cint(level) not in write:
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	for fieldname, value in values.items():
		df = section_field(doc, level, fieldname, INPUT_TYPES + ("Table",))
		if df.fieldtype == "Table":  # 2026-12-01: child rows (e.g. deployment plan activities)
			if df.options == "UG Photo":
				frappe.throw(_("{0} cannot be set from the app.").format(fieldname))
			set_child_rows(doc, df, value)
		else:
			doc.set(fieldname, value)
	doc.save()
	return {"name": doc.name, "modified": doc.modified}


@frappe.whitelist(methods=["POST"])
def upload_site_file(site, level, fieldname, filename, data):
	"""2026-12-01: a file (PDF / photo) from the phone into an Attach field of a section the user may write."""
	doc = frappe.get_doc("UG Site", site)
	_s, _read, write, _locked = site_access(doc)
	if cint(level) not in write:
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	section_field(doc, level, fieldname, ("Attach", "Attach Image"))
	if "," in (data or ""):
		data = data.split(",", 1)[1]
	f = frappe.get_doc({"doctype": "File", "file_name": filename, "attached_to_doctype": doc.doctype,
	                    "attached_to_name": doc.name, "attached_to_field": fieldname, "is_private": 1,
	                    "content": base64.b64decode(data)})
	f.insert()
	doc.set(fieldname, f.file_url)
	doc.save()
	return {fieldname: f.file_url}


# ---------------------------------------------------------------- 2026-12-01: field records (Word file "Roles visibility")
# Punch Points, Material Requests and ROW Applications from the app, on their own doctypes: lists through frappe.get_list,
# forms built from the doctype (fields, permission levels, show conditions), saved with insert() / save() so every desk
# rule runs. What a user may see / fill comes from Role Permissions, not from this file.
APP_DOCTYPES = ("UG Punch Point", "UG Material Request",  # 2026-12-12: ROW Application removed
                "UG ROW Payment Request", "UG ROW Budget Extension")  # 2026-12-15: ROW Manager corrects a sent-back one
CHILD_INPUT = INPUT_TYPES + ("Link",)
NO_VALUE = ("Section Break", "Column Break", "Tab Break", "HTML", "Button", "Heading", "Fold")


MR_PATH = "underground.underground.doctype.ug_material_request.ug_material_request"


# 2026-12-02: where each doctype keeps its approval: (status field, {status: tone}, reason, by, on). Tone: ok / bad / wait.
DECISIONS = {
	"UG Material Request": [("status", {"Rejected": "bad", "Requested": "wait", "Ordered": "ok", "Dispatched": "ok"},
	                         # 2026-12-02: the request has no "rejected by / on" fields - no name shown rather than the requester's
	                         "rejection_reason", None, None)],
	"UG Punch Point": [("verification_status", {"Returned": "bad", "Pending Verification": "wait", "Verified": "ok"},
	                    "verification_remarks", "verified_by", "verified_on")],
	"UG Site": [("deployment_plan_status", {"Rejected": "bad", "Pending COO": "wait", "Approved": "ok"},
	             "deployment_coo_remarks", "deployment_approved_by", "deployment_approved_on")],
}


def decision(doc):
	"""2026-12-02: the record's last approval decision for the app's banner (None when there is none)."""
	for status_f, tones, reason_f, by_f, on_f in DECISIONS.get(doc.doctype, []):
		status = doc.get(status_f)
		if status in tones:
			return {"status": status, "tone": tones[status], "reason": doc.get(reason_f) if tones[status] == "bad" else None,
			        "by": frappe.utils.get_fullname(doc.get(by_f)) if by_f and doc.get(by_f) else None,
			        "on": doc.get(on_f) if on_f else None}
	return None


def rejected_for(user):
	"""2026-12-02: rejected / returned items this person corrects and sends again (their own sites by permission)."""
	out = []

	def add(rows, kind, doctype, reason_f, screen):
		for r in rows:
			out.append({"kind": kind, "doctype": doctype, "name": r.name, "site": r.get("ug_site") or r.name,
			            "node_id": r.get("node_id"), "reason": r.get(reason_f), "screen": screen})

	# survey rejected by MIS -> the surveyor / the site's PM
	add(safe_list("UG Site", fields=["name", "node_id", "survey_rejection_reason"],
	                    filters={"survey_approval_status": "Rejected"},
	                    or_filters={"survey_done_by": user, "survey_assigned_to": user, "pm_user": user}, limit_page_length=100),
	    "Survey", "UG Site", "survey_rejection_reason", "survey")
	# deployment plan rejected by the COO -> PM (own sites) / MIS
	from underground.underground.doctype.ug_site import ug_site

	if getattr(ug_site, "DEPLOY_SENDERS", set()) & set(frappe.get_roles()):
		add(safe_list("UG Site", fields=["name", "node_id", "deployment_coo_remarks"],
		                    filters={"deployment_plan_status": "Rejected"}, limit_page_length=100),
		    "Deployment Plan", "UG Site", "deployment_coo_remarks", "plan")
	# material request rejected by the Material Team
	if frappe.has_permission("UG Material Request", "write"):
		add(safe_list("UG Material Request", fields=["name", "ug_site", "node_id", "rejection_reason"],
		                    filters={"status": "Rejected"}, limit_page_length=100),
		    "Material Request", "UG Material Request", "rejection_reason", "record")
	# punch point returned by ROW & ATC
	if frappe.has_permission("UG Punch Point", "write"):
		add(safe_list("UG Punch Point", fields=["name", "ug_site", "node_id", "verification_remarks"],
		                    filters={"verification_status": "Returned", "status": ["!=", "Closed"]}, limit_page_length=100),
		    "Punch Point", "UG Punch Point", "verification_remarks", "record")
	return out


def record_actions(doc, write):
	"""2026-12-01: the desk buttons of a record that the app shows too (same server methods)."""
	out = []
	if doc.doctype == "UG Material Request" and write and not doc.is_new():
		from underground.underground.doctype.ug_material_request.ug_material_request import EDITABLE

		if doc.status in EDITABLE:
			out.append({"label": _("Send to Material Team"), "method": f"{MR_PATH}.send_request"})
	# 2026-12-01: verify a cleared punch point, or return it (open again) with remarks - 2026-12-16: PM / FF1 team
	if doc.doctype == "UG Punch Point" and not doc.is_new():
		from underground.underground.doctype.ug_punch_point import ug_punch_point

		if can(ug_punch_point.VERIFY_KEY) and doc.status == "Closed" \
				and doc.get("verification_status") == "Pending Verification":
			path = "underground.underground.doctype.ug_punch_point.ug_punch_point.verify_punch_point"
			out.append({"label": _("Verify"), "method": path, "args": {"ok": 1}})
			out.append({"label": _("Return"), "method": path, "args": {"ok": 0}, "reason": "remarks"})
	return out


def app_doctype(doctype):
	if doctype not in APP_DOCTYPES:
		frappe.throw(_("{0} is not used in the app.").format(doctype), frappe.PermissionError)
	return frappe.get_meta(doctype)


def record_levels(doc, is_new):
	read = set(doc.get_permlevel_access("read") or []) | {0}
	allowed = frappe.has_permission(doc.doctype, "create") if is_new else doc.has_permission("write")
	write = set(doc.get_permlevel_access("write") or []) if allowed and cint(doc.docstatus) == 0 else set()
	return read, write


@frappe.whitelist()
def records(doctype, site=None):
	"""2026-12-01: a list of an app doctype (the user's permission rules), newest first, for one site or all."""
	meta = app_doctype(doctype)
	cols = [df for df in meta.fields if df.in_list_view and df.fieldtype not in NO_VALUE + ("Table", "Table MultiSelect")][:4]
	fields = list(dict.fromkeys(["name", "modified", "ug_site", "node_id"] + [df.fieldname for df in cols]
	                            + (["status"] if meta.has_field("status") else [])))
	return {
		"title": _(doctype), "can_create": bool(frappe.has_permission(doctype, "create")),
		"columns": [{"fieldname": df.fieldname, "label": _(df.label), "fieldtype": df.fieldtype} for df in cols],
		"rows": frappe.get_list(doctype, fields=fields, filters={"ug_site": site} if site else {}, order_by="modified desc",
		                        limit_page_length=200),
	}


@frappe.whitelist()
def record(doctype, name=None, site=None):
	"""2026-12-01: one record as a form - its fields in form order (sub-headings, show conditions), what this user may
	fill, child tables (photo tables apart) and values. A new one starts with the doctype defaults (+ the site)."""
	meta = app_doctype(doctype)
	if name:
		doc = frappe.get_doc(doctype, name)
		doc.check_permission("read")
	else:
		if not frappe.has_permission(doctype, "create"):
			frappe.throw(_("Not permitted"), frappe.PermissionError)
		doc = frappe.new_doc(doctype)
		if site and meta.has_field("ug_site"):
			doc.ug_site = site
		# a new Material Request starts with the site's PO rows, as on the desk
		if doctype == "UG Material Request" and site and not doc.get("items"):
			from underground.underground.doctype.ug_material_request.ug_material_request import get_default_items

			for row in get_default_items(site):
				doc.append("items", row)
	read, write = record_levels(doc, not name)
	fields, heading, conds = [], None, {"tab": None, "section": None}
	for df in meta.fields:
		if df.fieldtype == "Tab Break":
			conds, heading = {"tab": df.depends_on, "section": None}, None
			continue
		if df.fieldtype == "Section Break":
			conds["section"], heading = df.depends_on, (_(df.label) if df.label else None)
			continue
		if df.fieldtype not in SHOW_TYPES or df.hidden or cint(df.permlevel) not in read or df.fieldname == "naming_series":
			continue
		can = bool(cint(df.permlevel) in write and not df.read_only and not (df.set_only_once and name))
		f = {"fieldname": df.fieldname, "label": _(df.label or df.fieldname), "fieldtype": df.fieldtype, "options": df.options,
		     "reqd": df.reqd, "heading": heading, "mandatory_depends_on": df.mandatory_depends_on,
		     "show": [c for c in (conds["tab"], conds["section"], df.depends_on) if c],
		     "editable": can and df.fieldtype in INPUT_TYPES + ("Link", "Attach", "Attach Image", "Table")}
		if df.fieldtype in ("Table", "Table MultiSelect"):
			child = frappe.get_meta(df.options)
			if df.options == "UG Photo":
				f["fieldtype"] = "Photos"
				f["value"] = [{"photo": r.photo, "caption": r.caption, "latitude": r.latitude, "longitude": r.longitude,
				               "taken_on": r.get("taken_on")} for r in doc.get(df.fieldname) or [] if r.photo]
			else:
				cols = [c for c in child.fields if c.fieldtype in CHILD_INPUT and not c.hidden]
				f["columns"] = [{"fieldname": c.fieldname, "label": _(c.label or c.fieldname), "fieldtype": c.fieldtype,
				                 "options": c.options, "reqd": c.reqd, "editable": bool(f["editable"] and not c.read_only)}
				                for c in cols]
				f["value"] = [dict({c.fieldname: r.get(c.fieldname) for c in cols}, name=r.name) for r in doc.get(df.fieldname) or []]
		else:
			f["value"] = doc.get(df.fieldname)
		fields.append(f)
	values = {df.fieldname: doc.get(df.fieldname) for df in meta.fields
	          if cint(df.permlevel) in read and df.fieldtype not in NO_VALUE + ("Table", "Table MultiSelect")}
	fields, values = mask_out(doctype, fields, values)  # 2026-12-19: money masked like the desk
	return {"doctype": doctype, "title": _(doctype), "name": doc.name if name else None, "is_new": not name,
	        "can_write": bool(write), "docstatus": doc.docstatus, "fields": fields, "doc": values,
	        "actions": record_actions(doc, bool(write)),
	        "decision": decision(doc)}  # 2026-12-02: approved / rejected, with the reason, shown on top


@frappe.whitelist(methods=["POST"])
def save_record(doctype, name=None, values=None, site=None):
	"""2026-12-01: new record = insert(), existing = save(); only the fields (and child rows) this user may fill."""
	meta = app_doctype(doctype)
	values = drop_masked(doctype, frappe.parse_json(values) or {})  # 2026-12-19: masked money never written back
	doc = frappe.get_doc(doctype, name) if name else frappe.new_doc(doctype)
	if not name and site and meta.has_field("ug_site") and "ug_site" not in values:
		doc.ug_site = site
	_read, write = record_levels(doc, not name)
	if not write:
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	for fieldname, value in values.items():
		df = meta.get_field(fieldname)
		settable = df and not df.read_only and cint(df.permlevel) in write and df.options != "UG Photo" \
			and df.fieldtype in INPUT_TYPES + ("Link", "Table")
		if not settable:
			frappe.throw(_("{0} cannot be set from the app.").format(fieldname))
		if df.fieldtype != "Table":
			doc.set(fieldname, value)
			continue
		set_child_rows(doc, df, value)  # 2026-12-02: one shared helper (keeps the row order)
	if name:
		doc.save()
	else:
		doc.insert()
	return {"name": doc.name}


def record_field(doctype, name, fieldname, types):
	app_doctype(doctype)
	doc = frappe.get_doc(doctype, name)
	doc.check_permission("write")
	df = doc.meta.get_field(fieldname)
	_read, write = record_levels(doc, False)
	if not df or df.read_only or df.fieldtype not in types or cint(df.permlevel) not in write:
		frappe.throw(_("{0} cannot be set from the app.").format(fieldname))
	return doc, df


@frappe.whitelist(methods=["POST"])
def record_file(doctype, name, fieldname, filename, data):
	"""2026-12-01: a PDF / photo from the phone into an Attach field of the record."""
	doc, _df = record_field(doctype, name, fieldname, ("Attach", "Attach Image"))
	doc.set(fieldname, attach_photo(doc, fieldname, filename, data))
	doc.save()
	return {fieldname: doc.get(fieldname)}


@frappe.whitelist(methods=["POST"])
def record_photo(doctype, name, fieldname, client_id, data, latitude=None, longitude=None, taken_on=None, accuracy=None,
                 caption=None):
	"""2026-12-01: a geo-tagged camera photo into a photo table (UG Photo) of the record; client_id makes a retry safe."""
	doc, df = record_field(doctype, name, fieldname, ("Table",))
	if df.options != "UG Photo":
		frappe.throw(_("{0} is not a photo table.").format(fieldname))
	fname = f"{frappe.scrub(client_id)}.jpg"
	existing = frappe.db.get_value("File", {"file_name": fname, "attached_to_doctype": doctype, "attached_to_name": name},
	                               "file_url")
	if existing and any(r.photo == existing for r in doc.get(fieldname)):
		return {"file_url": existing, "duplicate": 1}
	existing = existing or attach_photo(doc, fieldname, fname, data)
	doc.append(fieldname, {"photo": existing, "caption": caption, "latitude": flt(latitude), "longitude": flt(longitude),
	                       "taken_on": taken_on, "gps_accuracy": flt(accuracy)})
	doc.save()
	return {"file_url": existing}
