# Last edited: 2026-11-30
# Copyright (c) 2026, huda and contributors
"""2026-11-28: read helpers and a few thin write wrappers for the UG Field mobile app (React Native / Expo,
source in the "DPR APP" project; logs in with the Frappe user, session cookie).

No business rule lives here: every list goes through frappe.get_list (the same permission_query_conditions as
the desk), every write is doc.save() / insert() of the existing doctypes, so their validations, rollups, vendor
billing and notifications run exactly as for a desk entry."""

import base64

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, today

from underground.utils import can

SITE_LIST_FIELDS = ["name", "node_id", "node_name", "job_id", "work_type", "zone", "district", "route",
                    "current_stage", "stage_overdue", "site_ageing", "stage_sla_end_day", "final_ug_status",
                    "execution_vendor", "execution_release_date", "td_scope_km", "td_cumulative_km",
                    "td_balance_km", "cable_blowing_cumulative_km", "ibd_included", "pm_user", "vendor_user",
                    "pm_approval_status", "open_pp", "on_hold"]

SITE_DETAIL_FIELDS = SITE_LIST_FIELDS + [
	"po_number", "po_amount", "po_civil_length", "po_optical_length", "survey_length", "recommended_length",
	"kmz_start_latitude", "kmz_start_longitude", "kmz_latitude", "kmz_longitude", "kmz_route_length",
	"survey_status", "row_required", "row_overall_status", "project_manager", "supervisor",
	"execution_vendor_contact", "execution_start_date", "current_execution_stage", "otdr_status",
	"ff1_submission_status", "atc_status", "pp_closure_status", "total_pp", "current_blocker", "next_action",
	"material_received_qty", "material_consumed_qty", "material_balance_qty",
]

DPR_FIELDS = ["name", "ug_site", "node_id", "progress_date", "td_km", "cable_blowing_km", "ibd_m", "chambers",
              "section_chainage", "remarks", "approval_status", "rejection_reason", "vendor", "owner", "modified"]

# the DPR fields the app may set (all others come from the site / the controller)
DPR_INPUT = ("td_km", "cable_blowing_km", "ibd_m", "chambers", "section_chainage", "remarks")


@frappe.whitelist()
def boot():
	"""Who is logged in and what they may do (+ the session's CSRF token for the app's POST calls)."""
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
		"can": {
			"dpr_approve": can("roles_dpr_approve"),
			"rate_send": can("roles_vendor_rate_send"),
			"dpr_create": frappe.has_permission("UG Daily Progress", "create"),
		},
	}


@frappe.whitelist()
def my_sites():
	"""The user's sites (desk permission rules) with today's DPR status."""
	sites = frappe.get_list("UG Site", fields=SITE_LIST_FIELDS, filters={"final_ug_status": ["!=", "Truncated"]},
	                        order_by="stage_overdue desc, modified desc", limit_page_length=0)
	todays = {d.ug_site: d for d in frappe.get_list("UG Daily Progress", fields=["name", "ug_site", "approval_status"],
	                                                 filters={"progress_date": today()}, limit_page_length=0)}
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
	out["dprs"] = frappe.get_list("UG Daily Progress", fields=DPR_FIELDS, filters={"ug_site": site},
	                              order_by="progress_date desc", limit_page_length=30)
	out["can_assign_vendor"] = bool(doc.has_permission("write") and doc.has_permlevel_access_to("execution_vendor", permission_type="write"))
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
	site), the survey track (survey start / end + geo-tagged survey photos) and the ROW Application stretches."""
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
		"row": frappe.get_list("ROW Application", filters={"ug_site": site, "start_latitude": ["!=", 0], "end_latitude": ["!=", 0]},
		                       fields=["name", "row_authority", "ulb_name", "permission_status", "duct_length_m", "start_latitude",
		                               "start_longitude", "end_latitude", "end_longitude"], limit_page_length=100)
		if frappe.has_permission("ROW Application", "read") else [],
	}


@frappe.whitelist()
def vendors():
	"""Active vendors for the PM's Assign Vendor list."""
	return frappe.get_list("UG Vendor", filters={"is_active": 1}, fields=["name", "vendor_type", "contact_no"],
	                       order_by="name asc", limit_page_length=0)


@frappe.whitelist()
def pm_pending():
	"""The PM's actions for today: DPRs to approve, vendor rates to send, assignments to accept, late sites."""
	out = {"dprs": [], "rates": [], "assignments": [], "late": []}
	if can("roles_dpr_approve"):
		out["dprs"] = frappe.get_list("UG Daily Progress", fields=DPR_FIELDS, filters={"approval_status": "Pending"},
		                              order_by="progress_date asc", limit_page_length=100)
	if can("roles_vendor_rate_send") and frappe.has_permission("UG Vendor Commercial", "read"):
		out["rates"] = frappe.get_list("UG Vendor Commercial", filters={"approval_status": ["in", ["Draft", "Rejected"]]},
		                               fields=["name", "site", "job_id", "node_name", "vendor", "vendor_rate",
		                                       "approval_status", "rejection_reason", "total_length"],
		                               limit_page_length=100)
	user = frappe.session.user
	out["assignments"] = frappe.get_list("UG Site", fields=["name", "node_id", "node_name", "pm_request_date"],
	                                     filters={"pm_user": user, "pm_approval_status": "Pending"}, limit_page_length=100)
	out["late"] = frappe.get_list("UG Site", fields=["name", "node_id", "node_name", "current_stage", "site_ageing",
	                                                "stage_sla_end_day"],
	                              filters={"stage_overdue": 1, "final_ug_status": "Active"}, limit_page_length=100)
	# 2026-11-30: the PM's own active sites that still have no execution vendor (PM assigns it from the app)
	out["no_vendor"] = frappe.get_list("UG Site", fields=["name", "node_id", "node_name", "current_stage", "pm_approval_status"],
	                                   filters={"pm_user": user, "final_ug_status": "Active", "execution_vendor": ["is", "not set"]},
	                                   limit_page_length=100)
	return out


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
		if "," in (data or ""):
			data = data.split(",", 1)[1]
		f = frappe.get_doc({"doctype": "File", "file_name": fname, "attached_to_doctype": doc.doctype,
		                    "attached_to_name": doc.name, "attached_to_field": "photos", "is_private": 1,
		                    "content": base64.b64decode(data)})
		f.insert()
		existing = f.file_url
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
	return out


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
	return frappe.get_list("Notification Log", filters={"for_user": frappe.session.user},
	                       fields=["name", "subject", "document_type", "document_name", "read", "creation"],
	                       order_by="creation desc", limit_page_length=cint(limit) or 50)
