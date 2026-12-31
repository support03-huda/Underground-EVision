# Last edited: 2026-12-31  (roles_manager_sites - Execution Team sees the sites of the PM it reports to (user: no supervisor in UG); 2026-12-30: bb_route_site_prefix default; 2026-12-29: chamber_length_fields default; 2026-12-28: fin_closed_list_colour default; 2026-12-26: vendor payment slab colours; survey photos never refused - Refuse setting removed, PM mail switch; Final Amount colour; Ring tapping point distance; PO End Date days (180); BB PO defaults - nodes in one line, work type; 2026-12-24: survey photos far from the KMZ refused only with UG Settings -> Refuse Survey Photos Far From the KMZ; 2026-12-21: allow_work_while_stage_on_hold default; roles_reassign - Rejected tab in Pending Approvals; po_file_types default + check_file_type - a PO is attached only as PDF / Word; 2026-12-19: einvoice_document_type default - the tax invoice row read for IRN / Ack; roles_approve_everything - UG Admin approves / rejects every step; check_not_own_entry - nobody approves their own entry; roles_receivable_report; ROW tab without FF1 - user's table; dashboard tabs by role, roles_see_money, roles_erp_view, ROLE_HOME_DEFAULTS; roles_dashboard_money / roles_dashboard_row_money / roles_setup_menu; 2026-12-18: report_fit_columns / report_col_max_width / report_column_search defaults; 2026-12-17: wo_max_nodes default 6; roles_airtel_material_order - told to order material from Airtel; 2026-12-16: roles_punch_point_verify (PM / FF1 team); Approve Material Request role list; DPR photos too far from the site are refused, like survey photos; survey photos farther than Photo Max Distance (now 200 m) from the KMZ route are refused; route measured along the line; UG ROW Manager sees all sites; ROW money role lists: ROW Manager / COO / CFO / Accounts); 2026-12-12  (survey approved by the COO by default (user); Stop All Emails: mails held back; 2026-12-10: photo rows show their distance from the KMZ with a red flag when too far; distance helper for the survey start / end photos)
# Copyright (c) 2026, huda and contributors
"""Shared helpers for the UG Fiber ERP: settings, stage SLA and alert recipients."""

import frappe
from frappe.utils import cint, flt

SETTINGS_DEFAULTS = {
	"chamber_length_fields": "final_civil_length, survey_length, kmz_route_length, po_civil_length",  # 2026-12-29: Route Spec chambers - first filled length
	"standard_trench_depth": 1.2,
	"kmz_due_day": 7,
	"photo_max_distance_km": 0.2,  # 2026-12-16: 200 m (was 5 km) - starting value only; UG Settings decides
	"approval_overdue_days": 2,  # 2026-12-04: Approval Inbox - waiting longer than this shows as Overdue (UG Settings decides)
	"feasibility_due_day": 21,
	"cwip_due_day": 25,
	"site_overdue_day": 150,
	"site_limit_day": 180,
	"airtel_reply_days": 5,
	"pp_ageing_alert_days": 15,
	"bg_expiry_alert_days": 30,
	"retention_percent": 10,
	"return_due_days": 7,
	"send_emails": 1,
	# 2026-11-28: were fixed in code
	"approval_due_days": 2,
	"row_default_sla_days": 40,
	"billing_40_after_days": 180,
	"po_file_types": ".pdf, .doc, .docx",
	"bb_min_nodes": 2,  # 2026-12-26: a PO line naming this many nodes or more is a BB (route) PO - one site, nodes picked
	"bb_work_type": "BB",  # 2026-12-26: work type given to a BB PO's site
	"bb_route_site_prefix": "ROUTE-",  # 2026-12-30: the BB route site's Node ID = this + the route name
	"fin_closed_list_colour": "cyan",  # 2026-12-28: UG Site list - pill colour of a financially closed site
	"po_end_days": 180,  # 2026-12-26: user - PO End Date = PO Date + 180 days
	"ring_tap_distance_m": 10,  # 2026-12-26: BB sites whose tapping points are this close are a Ring
	"le_hold_from_stage": "7 - Execution",  # 2026-12-26: an unapproved length extension holds the stage only from here
	"allow_work_while_stage_on_hold": 0,  # 2026-12-21
	"mail_far_survey_photos": 0,  # 2026-12-26: far survey photos - bell alert to the PM; mail off for now (user)
	"final_amount_colour": "#FFF4CC",  # 2026-12-26: background of the LA Final Amount on the PO tab (+ Execution slabs)
	"slab_colour_mobilisation": "#E3F2FD",  # 2026-12-26: vendor payment slab colours - each part its own
	"slab_colour_route_offer": "#E8F5E9",  # 2026-12-26
	"slab_colour_atc": "#F3E5F5",  # 2026-12-26
	"approve_each_level_separately": 0,  # 2026-12-21: 0 = one Approve click does every level the same user may approve  # 2026-12-21: user - "PO should only get attached as PDF or Word"
	"einvoice_document_type": "Final Invoice / E-Invoice",  # 2026-12-19: invoice Documents row whose file gives IRN / Ack No / Ack Date
	"airtel_vendor_name": "RKBG Infratech",  # 2026-12-01: was Evisions Teleinfra Pvt. Ltd.
	"reco_customer_division": "TRANSPORT NETWORK GROUP",
	# 2026-11-30: where the mobile app's push notifications are sent (Expo push service), used until UG Settings has a value
	"push_service_url": "https://exp.host/--/api/v2/push/send",
	# 2026-12-16: Vendor Work Order - GST %, WO period (days from the order date), app PDF link life (minutes)
	"wo_gst_percent": 18,
	"wo_period_days": 30,
	"wo_link_minutes": 10,
	"wo_max_nodes": 6,  # 2026-12-17: user - nodes in one Vendor Work Order (0 = no limit)
	# 2026-12-18: user - "make the reports easy": columns fit their text up to this width; column search row hidden at start
	"report_fit_columns": 1,
	"report_col_max_width": 280,
	"report_column_search": 0,
	"report_column_totals": 0,  # 2026-12-18: user - "remove the column totals of all reports"
	"setup_menu_section": "Setup",  # 2026-12-19: the side menu section shown only to UG Settings -> See Setup in the Side Menu
	"allow_self_approval": 0,  # 2026-12-19: off = nobody approves their own entry (UG Settings -> Allow Approving Own Entry)
}

# Roles that see every site. Anyone else (UG Project Manager, UG Survey / Execution Team, UG Vendor) sees
# only the sites assigned to them: see SITE_USER_FIELDS.
# 2026-12-01: the roles of the client's role sheet; Site Team (field staff) sees only its own sites, like the PM
ALL_SITE_ROLES = {
	"System Manager",
	"UG Admin",
	"UG COO",
	"UG Management Representative",
	"UG Billing Invoicing",
	"UG MIS",
	"UG FF1 ATC",
	"UG ROW Manager",  # 2026-12-15: ROW Manager works on every site's ROW tab
	"UG Material",
	"UG CFO",
	"UG Accounts",
	"UG Group Director",  # 2026-12-01
	"UG Group Advisor",
}

# Role -> the user field on a site (and its linked records) that assigns the site to that user.
SITE_USER_FIELDS = {
	"UG Project Manager": "pm_user",
	"UG Execution Team": "supervisor_user",  # 2026-12-01: execution team = the site's Supervisor
	"UG Survey Team": "survey_assigned_to",  # 2026-12-01: survey team = the survey assigned to them
	"UG Vendor": "vendor_user",
}


def photo_location(file_url):
	"""{latitude, longitude, note} of a site photo (see underground.photo_reader), kept a day in
	the cache so a photo is read once, not on every save."""
	from underground.photo_reader import read_photo

	key = f"ug_photo_location:{file_url}"
	found = frappe.cache.get_value(key)
	if found is None:
		file_doc = frappe.get_doc("File", {"file_url": file_url})
		found = read_photo(file_doc.get_content())
		# 2026-12-03: only a found location is kept - a miss (before the reader learnt a format) is read again next time
		if found.get("latitude") is not None:
			frappe.cache.set_value(key, found, expires_in_sec=86400)
	return found


def fill_photo_locations(doc, method=None):
	"""Latitude / longitude of each new photo row (UG Photo tables) from the photo itself: its
	GPS tags, or the location a geo-tag camera app printed on it (and its note as the caption)."""
	for df in doc.meta.get_table_fields():
		if df.options != "UG Photo":
			continue
		for row in doc.get(df.fieldname):
			if not row.photo or (flt(row.latitude) and flt(row.longitude)):
				continue
			try:
				found = photo_location(row.photo)
			except Exception:
				frappe.log_error(title="UG Photo: could not read location")
				continue
			if found.get("latitude") is not None:
				row.latitude, row.longitude = found["latitude"], found["longitude"]
				row.caption = row.caption or found.get("note")
			elif row.get("__islocal"):
				frappe.msgprint(frappe._("Row {0} of {1}: no location found on the photo. Enter latitude and longitude by hand.").format(
					row.idx, frappe._(df.label)), indicator="orange", alert=True)
		check_photo_distance(doc, df)


def site_points(site):
	"""2026-12-04: (lon, lat) points of a site: KMZ site and start points and the KMZ route."""
	s = frappe.db.get_value("UG Site", site, ["kmz_latitude", "kmz_longitude", "kmz_start_latitude", "kmz_start_longitude",
	                                          "survey_latitude", "survey_longitude", "kmz_map"], as_dict=True) or {}
	points = [(flt(s.get(f"{p}_longitude")), flt(s.get(f"{p}_latitude"))) for p in ("kmz", "kmz_start", "survey")]
	try:
		for feature in (frappe.parse_json(s.get("kmz_map") or "{}") or {}).get("features", []):
			geometry = feature.get("geometry") or {}
			coords = geometry.get("coordinates") or []
			coords = [coords] if geometry.get("type") == "Point" else coords
			coords = [(flt(c[0]), flt(c[1])) for c in coords if isinstance(c, (list, tuple)) and len(c) >= 2]
			points += densify(coords) if geometry.get("type") == "LineString" else coords  # 2026-12-16
	except Exception:
		pass
	return [p for p in points if p[0] and p[1]]


def densify(coords):
	"""2026-12-16: a route line as points close together (a quarter of the photo distance apart), so a photo taken
	beside a long straight stretch is measured to the line, not only to its bend points."""
	from underground.kmz_reader import haversine

	step = flt(get_setting("photo_max_distance_km")) * 1000 / 4
	if not step or len(coords) < 2:
		return coords
	out = [coords[0]]
	for (x1, y1), (x2, y2) in zip(coords, coords[1:]):
		parts = max(1, int(haversine(x1, y1, x2, y2) // step))
		out += [(x1 + (x2 - x1) * k / parts, y1 + (y2 - y1) * k / parts) for k in range(1, parts + 1)]
	return out


def distance_text(km):
	"""2026-12-16: "850 m" under a km, else "12.4 km"."""
	return f"{int(round(flt(km) * 1000))} m" if flt(km) < 1 else f"{flt(km, 1)} km"


# 2026-12-16: photo tables whose new photos must be taken within UG Settings -> Photo Max Distance of the site
PHOTOS_AT_SITE = {("UG Site", "survey_photos"), ("UG Daily Progress", "photos")}


def check_photo_distance(doc, df):
	"""2026-12-04: test run 3 - a photo taken ~200 km from the site went in with no word. A new photo farther than
	UG Settings -> Photo Max Distance (km) from the site's KMZ points / route is warned about."""
	from underground.kmz_reader import haversine

	# 2026-12-10: every photo row with a location gets its distance and a flag (red when farther than the setting);
	# the popup is still only for new rows
	rows = [r for r in doc.get(df.fieldname) if flt(r.latitude) and flt(r.longitude)]
	site = doc.name if doc.doctype == "UG Site" else doc.get("ug_site")
	limit = flt(get_setting("photo_max_distance_km"))
	if not rows or not site or not limit:
		return
	points = site_points(site) if doc.doctype != "UG Site" or not doc.is_new() else []
	if doc.doctype == "UG Site":
		points = [(flt(doc.get(f"{p}_longitude")), flt(doc.get(f"{p}_latitude"))) for p in ("kmz", "kmz_start")] + points
		points = [p for p in points if p[0] and p[1]]
	if not points:
		return
	for row in rows:
		km = min(haversine(row.longitude, row.latitude, lon, lat) for lon, lat in points) / 1000
		row.site_distance_km = flt(km, 2)  # 2026-12-10
		row.location_flag = distance_flag(km, limit)  # 2026-12-10
		# 2026-12-16: user's rule - a survey photo must be taken at the site: a new one too far away is refused
		# 2026-12-16: same for the Daily Progress photos (user: "same should happen with DPR photos")
		# 2026-12-24: client - survey photos only when UG Settings -> Refuse Survey Photos Far From the KMZ is ticked
		# 2026-12-26: user - survey photos never refused (the PM is told instead); DPR photos still refused
		refuse = (doc.doctype, df.fieldname) in PHOTOS_AT_SITE and doc.doctype != "UG Site"
		if km > limit and row.get("__islocal") and refuse:
			frappe.throw(frappe._("{0} (row {1}) was taken {2} from the KMZ route. Take the photo within {3} of the "
			                      "route and attach it again.").format(frappe._(df.label), row.idx, distance_text(km),
			                                                          distance_text(limit)),
			             title=frappe._("Photo Too Far From Site"))
		if km > limit and row.get("__islocal"):
			frappe.msgprint(frappe._("Row {0} of {1}: the photo was taken {2} km from the site (more than {3} km). "
			                         "Is it the right photo?").format(row.idx, frappe._(df.label), flt(km, 1), flt(limit, 1)),
			                indicator="orange", title=frappe._("Photo Far From Site"))


def hold_email(doc, method=None):
	"""2026-12-11: user's ask - no mail to anyone for now. With UG Settings -> Stop All Emails ticked, every mail put in
	the Email Queue (app alerts, bell notifications, ERPNext) is marked not sent at once, so nothing goes out now and
	nothing old goes out later when the switch is turned off."""
	if cint(frappe.db.get_single_value("UG Settings", "stop_all_emails")):
		doc.status = "Error"
		doc.error = "Not sent: UG Settings -> Stop All Emails is on."


def distance_flag(km, limit=None):
	"""2026-12-10: "🔴 Far (12.4 km)" when farther than UG Settings -> Photo Max Distance (km), else "🟢 OK (0.3 km)"."""
	limit = flt(limit if limit is not None else get_setting("photo_max_distance_km"))
	if not limit:
		return None
	far = flt(km) > limit
	return ("🔴 " + frappe._("Far") if far else "🟢 " + frappe._("OK")) + f" ({distance_text(km)})"  # 2026-12-16: m under a km


def nearest_km(lon, lat, points):
	"""2026-12-10: km from (lon, lat) to the nearest of the (lon, lat) points, None without points."""
	from underground.kmz_reader import haversine

	points = [p for p in points or [] if flt(p[0]) and flt(p[1])]
	if not points or not flt(lon) or not flt(lat):
		return None
	return min(haversine(lon, lat, x, y) for x, y in points) / 1000


# 2026-11-28: who may do what - UG Settings "Who Can Do What" (Role lists). These defaults are only the starting
# values that setup_role_settings stores once; after that the lists on the screen decide.
ROLE_DEFAULTS = {
	# 2026-12-01: per the client's role sheet - E = does it, A (CFO) = approves
	"roles_vendor_rate_send": ["UG Project Manager", "UG Admin"],
	"roles_dpr_approve": ["UG Project Manager", "UG Admin"],  # 2026-11-28: approve Daily Progress (mobile app + desk)
	"roles_survey_approve": ["UG COO", "UG Admin"],  # 2026-12-12: survey approval = COO (user; was MIS, process sheet step 04)
	"roles_vendor_rate_approve": ["UG CFO", "UG Admin"],
	"roles_vendor_payment": ["UG Accounts", "UG Admin"],
	"roles_invoice_create": ["UG Billing Invoicing", "UG Accounts", "UG Admin"],
	"roles_invoice_approver": ["UG CFO", "UG Admin"],
	"roles_grn_approver": ["UG Material", "UG MIS", "UG Admin"],
	"roles_material_reco": ["UG Material", "UG MIS", "UG Project Manager", "UG Admin"],
	"roles_material_request_approve": ["UG Material", "UG Admin"],
	# 2026-12-16: user - punch points are verified by the PM and the FF1 team (was the ATC team only)
	"roles_punch_point_verify": ["UG Project Manager", "UG FF1 ATC", "UG Admin"],
	# 2026-12-16: user - Vendor Work Order: the PM makes it, the COO approves it
	"roles_vendor_wo_create": ["UG Project Manager", "UG Admin"],
	"roles_vendor_wo_approve": ["UG COO", "UG Admin"],  # 2026-12-16: user - the material team approves requests, not the COO
	# 2026-12-17: client - when the Job ID comes, these users are told to order the site's material from Airtel
	"roles_airtel_material_order": ["UG Material", "UG Admin"],
	# 2026-12-15: ROW money (ROW_update.docx): ROW Manager -> COO -> CFO -> Accounts
	"roles_row_manager": ["UG ROW Manager", "UG Admin"],
	"roles_row_coo": ["UG COO", "UG Admin"],
	"roles_row_cfo": ["UG CFO", "UG Admin"],
	"roles_row_accounts": ["UG Accounts", "UG Admin"],
	# 2026-12-19: role test - who sees money on the UG Dashboard (PO value, billing, Finance tab) and ROW money
	"roles_dashboard_money": ["UG Admin", "UG COO", "UG CFO", "UG Group Director", "UG Group Advisor",
	                          "UG Management Representative", "UG Accounts", "UG Billing Invoicing"],
	"roles_dashboard_row_money": ["UG Admin", "UG COO", "UG CFO", "UG Group Director", "UG Group Advisor",
	                              "UG Management Representative", "UG Accounts", "UG ROW Manager"],
	# 2026-12-19: role test - who sees the Setup part of the Underground side menu (UG Settings, masters)
	"roles_setup_menu": ["UG Admin", "UG MIS"],
	# 2026-12-19: user - role-based dashboard: who sees each UG Dashboard tab (Finance also needs UG Invoice read)
	"roles_dash_overview": ["UG Admin", "UG COO", "UG CFO", "UG Group Director", "UG Group Advisor",
	                        "UG Management Representative", "UG MIS", "UG Project Manager", "UG ROW Manager", "UG Accounts",
	                        "UG Billing Invoicing", "UG Material", "UG Execution Team", "UG Survey Team", "UG FF1 ATC",
	                        "UG Vendor"],
	"roles_dash_map": ["UG Admin", "UG COO", "UG CFO", "UG Group Director", "UG Group Advisor",
	                   "UG Management Representative", "UG MIS", "UG Project Manager", "UG ROW Manager", "UG Material",
	                   "UG Execution Team", "UG Survey Team", "UG FF1 ATC", "UG Vendor"],
	# 2026-12-19: user's "who should see what" table - FF1 has no ROW tab (ROW Manager / PM / management do)
	"roles_dash_row": ["UG Admin", "UG COO", "UG CFO", "UG Group Director", "UG Group Advisor",
	                   "UG Management Representative", "UG MIS", "UG Project Manager", "UG ROW Manager"],
	"roles_dash_finance": ["UG Admin", "UG COO", "UG CFO", "UG Group Director", "UG Group Advisor",
	                       "UG Management Representative", "UG Accounts", "UG Billing Invoicing"],
	"roles_dash_areas": ["UG Admin", "UG COO", "UG CFO", "UG Group Director", "UG Group Advisor",
	                     "UG Management Representative", "UG Accounts", "UG Billing Invoicing", "UG MIS"],
	# 2026-12-19: user - "hide money from field roles everywhere": roles NOT here see XXXXXXXX in money fields (the fields
	# marked Mask: PO value, rates, ROW money, Airtel PO, certificate penalties). FF1 stays: it types ROW money / penalties
	"roles_see_money": ["UG Admin", "UG COO", "UG CFO", "UG Group Director", "UG Group Advisor",
	                    "UG Management Representative", "UG MIS", "UG Project Manager", "UG ROW Manager", "UG Accounts",
	                    "UG Billing Invoicing", "UG FF1 ATC"],
	# 2026-12-19: user - view-only ERPNext (Sales Invoice, Payment Entry, Stock Balance ... of the Underground menu)
	"roles_erp_view": ["UG COO", "UG CFO", "UG Group Director"],
	# 2026-12-19: user - Accounts gets the ERPNext Accounts Receivable report (role_access.REPORT_LISTS)
	"roles_receivable_report": ["UG Accounts"],
	# 2026-12-19: user - "admin can do everything, approve / reject, every step": these roles pass every list above, every
	# person-bound step (site PM's survey step, leave / home approver, punch point closing, "entered by X only" fields)
	# and are not stopped by the own-entry rule
	"roles_approve_everything": ["UG Admin"],
	# 2026-12-21: user - Pending Approvals' Rejected tab (ask again / assign another) only for these (Every Step roles too)
	"roles_reassign": ["UG MIS", "UG COO"],
	# 2026-12-31: user - no supervisor in UG: these roles see the sites of the PM they report to (HR Employee -> Reports To)
	"roles_manager_sites": ["UG Execution Team"],
}
SUPER_KEY = "roles_approve_everything"  # 2026-12-19: the list above
MANAGER_SITES_KEY = "roles_manager_sites"  # 2026-12-31: the list above - see the sites of their reporting manager
MANAGER_SITE_FIELD = "pm_user"  # 2026-12-31: the site field (and its records' field) holding the PM login those roles follow

# 2026-12-19: user - "each role gets its own home": first page after login, by role. Only the starting rows of
# UG Settings -> Home Page by Role (stored once by access.seed_role_homes); the first row matching a user's role wins.
ROLE_HOME_DEFAULTS = [
	("UG Admin", "/app/ug-dashboard"),
	("UG COO", "/app/ug-dashboard"),
	("UG CFO", "/app/ug-dashboard"),
	("UG Group Director", "/app/ug-dashboard"),
	("UG Group Advisor", "/app/ug-dashboard"),
	("UG Management Representative", "/app/ug-dashboard"),
	("UG MIS", "/app/ug-dashboard"),
	("UG Accounts", "/app/ug-dashboard?tab=finance"),
	("UG Billing Invoicing", "/app/ug-dashboard?tab=finance"),
	("UG ROW Manager", "/app/ug-dashboard?tab=row"),
	("UG Material", "/app/ug-inventory"),
	("UG Project Manager", "/app/ug-site"),
	("UG Execution Team", "/app/ug-site"),
	("UG Survey Team", "/app/ug-site"),
	("UG FF1 ATC", "/app/ug-site"),
	("UG Vendor", "/app/ug-vendor-work-order"),
]


def roles_for(key):
	"""2026-11-28: the roles of one "Who Can Do What" list (System Manager is always allowed)."""
	rows = frappe.get_all("UG Role Item", filters={"parent": "UG Settings", "parenttype": "UG Settings", "parentfield": key},
	                      pluck="role")
	return set(rows or ROLE_DEFAULTS.get(key, [])) | {"System Manager"}


def check_not_own_entry(makers, what):
	"""2026-12-19: approval safety - the person who made / sent an entry may not approve it (vendor rate, ROW money,
	work order, invoice). Off only when UG Settings -> Allow Approving Own Entry is ticked. Administrator is exempt
	(the system login, used for set-up and tests)."""
	from frappe import _

	user = frappe.session.user  # 2026-12-19: the approver
	if is_super(user) or cint(get_setting("allow_self_approval")):  # 2026-12-19: + Can Approve / Reject Every Step
		return
	if user in {m for m in makers if m}:  # 2026-12-19: maker / sender / earlier approver
		frappe.throw(_("You made or sent this {0}, so someone else must approve it.").format(what), frappe.PermissionError)


def is_super(user=None):
	"""2026-12-19: the user may approve / reject / do every step (UG Settings -> Can Approve / Reject Every Step)."""
	user = user or frappe.session.user
	return user == "Administrator" or bool(roles_for(SUPER_KEY) & set(frappe.get_roles(user)))


def can(key, user=None):
	"""2026-11-28: True when the user has a role of that "Who Can Do What" list.
	2026-12-19: or is in Can Approve / Reject Every Step."""
	user = user or frappe.session.user
	return is_super(user) or bool(roles_for(key) & set(frappe.get_roles(user)))


def role_settings():
	"""2026-11-28: all lists, for the browser (boot). 2026-12-19: each list also carries the Every Step roles, so the
	forms' buttons (which read these lists) show for them too."""
	every = roles_for(SUPER_KEY)  # 2026-12-19: Can Approve / Reject Every Step
	return {key: sorted(roles_for(key) | every) for key in ROLE_DEFAULTS}


def setup_role_settings():
	"""2026-11-28 (after_migrate): store the starting role lists once, so UG Settings shows them."""
	# 2026-11-28: rows written straight to the table - saving the whole UG Settings here stored 0 / blank into every
	# setting never saved before (route name from map, retention with ATC, map URLs, send emails ...)
	meta = frappe.get_meta("UG Settings")
	for key, roles in ROLE_DEFAULTS.items():
		if not meta.has_field(key) or frappe.db.exists("UG Role Item", {"parent": "UG Settings", "parentfield": key}):
			continue
		for i, role in enumerate([r for r in roles if frappe.db.exists("Role", r)], 1):
			frappe.get_doc({"doctype": "UG Role Item", "parent": "UG Settings", "parenttype": "UG Settings",
			                "parentfield": key, "idx": i, "role": role}).db_insert()


def setup_print_options():
	"""2026-11-28 (after_migrate): "Signature" tick box in the print view (below Letter Head). Frappe's own way:
	a Print Settings field that a doctype lists in get_print_settings() (see UG Invoice)."""
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	create_custom_fields({"Print Settings": [{"fieldname": "ug_print_signature", "fieldtype": "Check", "label": "Signature",
	                                          "default": "1", "insert_after": "with_letterhead"}]}, update=True)
	if not frappe.db.exists("Singles", {"doctype": "Print Settings", "field": "ug_print_signature"}):
		frappe.db.set_single_value("Print Settings", "ug_print_signature", 1)


def file_types(setting):
	"""2026-12-21: the file extensions listed in a UG Settings field (".pdf, .doc, .docx" -> [".pdf", ".doc", ".docx"])."""
	import re

	return [(t if t.startswith(".") else "." + t).lower() for t in re.split(r"[,;\s]+", get_setting(setting) or "") if t]


def check_file_type(file_url, setting, label):
	"""2026-12-21: stops a file whose type is not in the UG Settings list (e.g. PO File Types) - the upload window already
	offers only those; this catches a file attached any other way."""
	import os
	from urllib.parse import urlparse

	from frappe import _

	allowed = file_types(setting)
	ext = os.path.splitext(urlparse(file_url or "").path)[1].lower()
	if file_url and allowed and ext not in allowed:
		frappe.throw(_("{0} can only be a {1} file.").format(label, " / ".join(t.lstrip(".").upper() for t in allowed)),
		             title=_("Wrong file type"))


def get_setting(fieldname):
	"""UG Settings value, falling back to the documented default when never set."""
	value = frappe.db.get_single_value("UG Settings", fieldname)
	if value in (None, "", 0) and fieldname in SETTINGS_DEFAULTS and fieldname != "send_emails":
		return SETTINGS_DEFAULTS[fieldname]
	if value is None:
		return SETTINGS_DEFAULTS.get(fieldname)
	return value


def get_stage_sla(stage):
	"""(end_day, owner_role) for a stage from the UG Stage SLA master, or (None, None)."""
	if not stage or not frappe.db.exists("UG Stage SLA", stage):
		return None, None
	sla = frappe.db.get_value("UG Stage SLA", stage, ["end_day", "owner_role"], as_dict=True)
	return sla.end_day, sla.owner_role


def get_role_users(*roles):
	"""Enabled users holding any of `roles`."""
	if not roles:
		return []
	has_role = frappe.qb.DocType("Has Role")
	user = frappe.qb.DocType("User")
	rows = (
		frappe.qb.from_(has_role)
		.join(user)
		.on(user.name == has_role.parent)
		.select(user.name)
		.distinct()
		.where(
			(has_role.parenttype == "User")
			& (has_role.role.isin(list(roles)))
			& (user.enabled == 1)
			& (user.name.notin(["Administrator", "Guest"]))
		)
		.run(pluck=True)
	)
	return rows


SITE_FILTER_FIELDS = ("zone", "district", "project_manager", "work_type", "current_stage")


def site_filters(filters):
	"""The common report filters (zone, district, PM, work type, stage) as UG Site filters."""
	return {field: filters.get(field) for field in SITE_FILTER_FIELDS if filters.get(field)}


def filtered_sites(filters):
	"""Names of the UG Sites matching the common report filters, or None when none is set."""
	conditions = site_filters(filters)
	if not conditions:
		return None
	return frappe.get_list("UG Site", filters=conditions, pluck="name")


def sees_all_sites(user=None):
	user = user or frappe.session.user
	return user == "Administrator" or bool(ALL_SITE_ROLES & set(frappe.get_roles(user)))
