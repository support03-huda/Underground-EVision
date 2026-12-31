# Last edited: 2026-12-31  (final optical length over the PO no longer holds the stage - its green / red logic removed (user); 2026-12-30: New Site for Another Job: same PO, KMZ and Node ID, its own Job ID, metres taken from this site - Extra Job of Site; BB PO: one more site - the route site (last node back to the tapping point), Node ID = prefix + route, own Job ID, a share of the T&D metres, no IBD - UG Settings switch; PO End Date left blank - not worked out; Material tab: Order ID / Move Order No tick Booked; Route Spec editable - filled again only when the item code changes; SLD: attaching the file is enough - SLD Prepared and SLD Uploaded Date follow it; 2026-12-29: Route Spec from the PO item code: ducts, cable, chamber spacing and chambers for the distance - UG Settings -> Route Specs; chambers done from approved DPRs; orange warning when the length is outside the item code's range; 2026-12-28: Old Site (data entry) ticked: every step order / lock / approval rule off - data typed anywhere; approval cards name the PM / Supervisor / COO, not the employee ID; length extension: only a warning - nothing refused, no stage hold; auto tick (editable) only once a PO is attached; a new PO attached (Revised / Length Extension) restarts the ageing from Day 0 when the user continues the pop-up; site ageing: Day 0 = KMZ Received Date, 0 until the KMZ comes - the KMZ wait still from the PO date; Job ID Received Date: today when the Job ID is entered (Old Site: typed); 2026-12-26: Quality Patch PO with a CWIP ID per line: one UG Site per CWIP (pop-up with the Node ID typed), the site found on revised / Mobilization POs by its Node ID or CWIP ID; Job ID Approval Status removed - a Job ID entered is done; survey photos far from the KMZ never stop the survey (setting removed): the PM gets a bell alert and sees them in Pending Approvals; LA: Old PO + LA PO = Final Amount on the PO tab; BB IBD line naming the nodes = their IBD: shared out between the node sites like T&D, IBD Included ticked; BB = one UG Site per node like LM: same PO and same KMZ - a KMZ attached on one BB site goes to all the sites of that PO, each takes its node's LM Path + an equal share of the main route (PO metres too), same tapping point = Ring; single-site Node Points removed; PO End Date = PO Date + UG Settings -> PO End Date: Days After PO Date (180); BB Post-Survey KMZ: the route survey length from its main route, each node's survey length from its LM Path; BB Node Points: one survey row per node of a BB route site - KMZ tapping / tower points, tapping and tower photos with GPS, node survey length; site survey length = route + nodes; Survey Done needs every node; a node's survey length becomes its PO line metres, the Route line takes the rest; length extension holds the stage only from UG Settings -> Length Extension Holds From (default Execution) - the LA PO comes after the survey; BB route PO: one site named after the route, the nodes of its lines picked with metres - one PO line per node, the rest of each PO line on a Route line; node metres from the KMZ LM Paths; 2026-12-24: Post-Survey KMZ longer than the PO: saved, then Length Extension asked on the form - the form could not show it before; Cable Laid section removed from the Material tab - consumed comes from the Material Reco / stock entries only; vendor assignment needs no approval: not locked, not on the Assignments board, its status fields hidden; 2026-12-26: Old Site (data entry): no date filled with today - the real dates are typed, so the ageing is the real one; 2026-12-24: survey photos far from the KMZ no longer refused / hold the survey unless UG Settings says so; Survey SPOC (Airtel), Airtel Project Engineer, Airtel Node Type dropdown; Job ID Mapping Status and Airtel Compliance Status removed; Add Punch Points takes the Sub-Category; Length Extension PO attached on its own (PO tab), it resets the T&D scope to the new PO length; Revised PO button no longer takes a length change; Length Extension Required editable: the system ticks it when the route goes over the PO, a hand tick / untick is kept; 2026-12-22: ROW Required set to Yes when the survey lists ROW authorities; KMZ Received read-only: ticked when a KMZ is attached, unticked when it is removed; 2026-12-21: release / FF1 refused while the stage is on hold; execution start date from the first approved DPR; Admin sees every survey's PM step in Pending Approvals; PO / Mobilization PO / revised PO only as the UG Settings -> PO File Types (PDF / Word); 2026-12-19: Every Step roles: survey PM step and 'entered by X only' fields; Material tab takes the submitted reco's consumed / wastage / recover per item; punch point FF1 status removed; ROW length / rate / amount once per site; survey approval in two steps: the site's PM, then the COO; survey photo too far from the KMZ: refused, and the survey cannot be marked Done; survey details only by the assigned survey person - the PM plans and assigns; PM / Supervisor / Vendor locked once sent for approval - changeable only after a rejection; Total Projected ROW Cost and Budget Status from the ROW tab; ROW flow: ROW table rules in underground.row, ROW Budget & Payments totals, ROW status Rejected; 2026-12-14: PM / Supervisor are Employees; FTV removed - not in the UG flow; stage waits while approvals / alerts are open; ROW Application removed: the ROW table holds the documents - permission letter ticks Permission Received, demand note fills its received date; survey approval by the COO without edit rights on the survey; stage waits for the approved survey; survey Start / End Point Photo with GPS and KMZ distance flag; survey marked Done when length, end point and photos are in; final photo needed for OTDR Passed and may be added to a locked Execution; PO number on the PO lines as soon as the PO is read; PM assignment: Send for COO approval? on save, Not Sent status, COO assigning approves at once, rejection reason popup + Rejected list)
# Copyright (c) 2026, huda and contributors
"""UG Site — one Airtel underground fiber site (node), from KMZ received (Day 0, 2026-12-28) to handover.

Calculated fields are rebuilt on every save, and by `refresh_site` whenever a linked ROW
Application, Daily Progress, Material Order / Dispatch or Punch Point changes (and nightly,
for ageing). `validate` refuses steps taken out of order (the process gates)."""

import json
import re

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.query_builder.functions import Min, Sum  # 2026-12-21: + Min - first approved DPR date
from frappe.utils import add_days, cint, date_diff, flt, getdate, today

from underground.po_reader import guess_work_type, short_po_no
from underground.utils import can, get_setting, get_stage_sla, is_super  # 2026-12-19: + is_super

STAGES = [
	"1 - PO Receipt",
	"2 - KMZ and Team",
	"3 - Survey and Feasibility",
	"4 - SLD and Exceptions",
	"5 - CWIP, ROW, Job ID, VLC",
	"6 - Material",
	"7 - Execution",
	"8 - FF1, PP, ATC",
	"9 - Closure and Billing",
]
# 2026-12-21: the PO attachments - only the file types in UG Settings -> PO File Types
PO_ATTACH_FIELDS = ("po_copy", "mo_po_copy", "revised_po_copy")
PO_LINE_FIELDS = ("line_item", "description", "qty", "uom", "civil_length", "optical_length", "rate", "amount")
# Fields the site-linked records fetch and keep in step with the site.
PROPAGATED_FIELDS = ("pm_user", "supervisor_user", "vendor_user", "node_id", "node_name")
LINKED_DOCTYPES = ("UG Daily Progress", "UG Punch Point", "UG Material Request")  # 2026-12-12: ROW Application removed
# 2026-12-01: survey approval - who approves (UG Settings "Who Can Do What"), and the survey fields whose change after
# an approval / rejection asks for approval again
SURVEY_APPROVE_KEY = "roles_survey_approve"
# 2026-12-16: user's rule - a survey is approved by the site's PM first, then the COO (Approve Survey roles)
SURVEY_PM_STEP = "Pending"  # waiting for the site's PM
SURVEY_COO_STEP = "Pending COO"  # the PM approved, waiting for the COO
SURVEY_WORK_FIELDS = ("survey_status", "survey_actual_date", "survey_length", "survey_tapping_point", "survey_start_latitude",
                      "survey_start_longitude", "survey_latitude", "survey_longitude", "survey_remarks",
                      "length_extension_recommendation", "length_extension_reason", "recommended_length")
# 2026-12-16: user's rule - the PM only plans the survey and picks who does it; these are filled by the assigned person
SURVEY_TEAM_FIELDS = SURVEY_WORK_FIELDS + ("site_feasibility", "non_feasibility_reason")
SURVEY_TEAM_TABLES = {"survey_photos": "photo", "survey_authorities": "authority_type"}  # table: the column(s) compared
SURVEY_APPROVAL_FIELDS = ("survey_approval_status", "survey_done_by", "survey_approved_by", "survey_approved_on",
                          "survey_rejection_reason")
# People assigned to a site who must approve it: site field, approval field prefix, their master
# record, and the site field holding their login.
ASSIGNMENTS = {
	# 2026-12-14: PM / Supervisor are Employees (UG Employee retired); user_col / email_col = their login and email fields
	"Project Manager": {"field": "project_manager", "prefix": "pm", "doctype": "Employee", "name_field": "employee_name",
	                    "user_field": "pm_user", "user_col": "user_id", "email_col": "company_email"},
	"Supervisor": {"field": "supervisor", "prefix": "sup", "doctype": "Employee", "name_field": "employee_name",
	               "user_field": "supervisor_user", "user_col": "user_id", "email_col": "company_email"},
	# 2026-12-24: no_approval - the vendor approves nothing (user: "vendor ka koi approval nhi hota"); kept here only so the
	# vendor login still opens its sites
	"Vendor": {"field": "execution_vendor", "prefix": "vendor", "doctype": "UG Vendor",
	           "name_field": "vendor_name", "user_field": "vendor_user", "user_col": "user", "email_col": "email",
	           "no_approval": 1},
}

# 2026-12-16: assignment statuses in which the person may still be changed: not sent yet, or rejected
REASSIGN_OPEN = (None, "", "Not Sent", "Rejected", "Rejected by COO")


def make_project_id(on_date=None, work_type=None, district=None):
	"""STATE-SERVICE-YYYY-MM-#### (e.g. MH-UG-2026-11-0001); the counter runs per month prefix. SERVICE is the
	Work Type's Project ID Code (e.g. TL for transmission), else the one in UG Settings.
	2026-12-01: with a District that has an Area Code, the code replaces the state: MH12-UG-2026-12-0001 (Pune)."""
	from frappe.model.naming import getseries

	code = district and frappe.db.get_value("UG District", district, "area_code")
	state = (code or get_setting("state_code") or "MH").strip().upper()
	service = ((work_type and frappe.db.get_value("UG Work Type", work_type, "service_code"))
	           or get_setting("service_code") or "UG").strip().upper()
	prefix = f"{state}-{service}-{getdate(on_date or today()).strftime('%Y-%m')}-"
	return prefix + getseries(prefix, 4)


class UGSite(Document):
	def autoname(self):
		# The site's ID is its Project ID, e.g. MH-UG-2026-11-0001.
		self.name = make_project_id(work_type=self.work_type, district=self.district)  # 2026-12-01: + district code

	def _validate_links(self):
		"""2026-12-10: a PO line may name a PO that is filed in the PO list only by this save (register_airtel_po, after
		saving); Frappe checks links before validate, so that PO is left off here and set on the lines once filed."""
		for row in self.get("po_lines") or []:
			if row.airtel_po and not frappe.db.exists("Airtel PO", row.airtel_po):
				row.airtel_po = None
		super()._validate_links()

	def validate(self):
		self.check_section_locks()  # 2026-12-01: first, before anything below changes a field
		from underground.utils import check_file_type

		for field in PO_ATTACH_FIELDS:  # 2026-12-21: user - "PO should only get attached as PDF or Word"
			if self.get(field) and self.changed(field):
				check_file_type(self.get(field), "po_file_types", _(self.meta.get_label(field)))
		self.check_survey_owner()  # 2026-12-16: survey details only by the assigned survey person
		# 2026-11-27: a removed KMZ / PO takes the details read from it (underground.cleanup)
		from underground.cleanup import site_attachments

		site_attachments(self)
		self.fill_from_kmz()
		self.fill_from_post_survey_kmz()
		self.set_photos_received()
		self.set_sld()  # 2026-12-30: SLD Prepared / Uploaded Date from the SLD file
		self.fill_survey_point_photos()  # 2026-12-10
		self.auto_survey_done()  # 2026-12-10
		self.set_booking_lines()  # 2026-12-01
		self.reset_deployment_plan()  # 2026-12-01
		self.check_survey_approval()  # 2026-12-01
		self.assign_zone()
		self.check_assignment_locks()  # 2026-12-16: no reassigning while it waits for / has approval
		self.request_approvals()
		self.check_cable_ids()
		self.node_id = (self.node_id or "").strip() or None
		# 2026-11-27: Node ID is the site's only name; Node Name (kept for old records / reports) follows it
		self.node_name = self.node_id
		# 2026-11-27: a Route picked by hand is no longer the KMZ one
		if self.has_value_changed("route") and not self.flags.route_from_kmz:
			self.route_from_kmz = 0
		self.validate_node_id()
		self.po_number = short_po_no(self.po_number)
		self.track_po_revision()
		self.fill_from_mo_po()
		self.standard_trench_depth = flt(get_setting("standard_trench_depth"))
		self.update_rollups()
		self.set_route_spec()  # 2026-12-29: ducts / cable / chambers from the PO item code
		self.validate_gates()
		self.check_length_extension()
		self.sync_row_authorities()

	def on_trash(self):
		# 2026-11-27: the site's own records (Airtel PO, ROW, progress, drafts ...) go with it
		from underground.cleanup import site_on_trash

		site_on_trash(self)

	def on_update(self):
		for text in self.flags.lock_comments or []:  # 2026-12-01: sections saved permanently
			self.add_comment("Info", text)
		self.make_material_request()
		self.register_airtel_po()
		self.share_bb_kmz()  # 2026-12-26: BB - one KMZ for all the sites of the PO
		self.notify_far_survey_photos()  # 2026-12-26: far survey photos told to the PM, not refused
		for kind in self.flags.approval_requests or []:
			send_assignment_request(self, kind)
		for kind in self.flags.coo_requests or []:  # 2026-12-01: PM assignment waits for the COO
			notify_coo(self, kind)
		for kind in self.flags.coo_self or []:  # 2026-12-10: the COO assigned the PM - approved by the COO at once
			coo_self_approved(self, kind)
		if self.flags.get("vendor_assigned"):  # 2026-11-30
			notify_vendor_assigned(self)
		notify_unassigned(self)  # 2026-12-04
		if self.flags.get("survey_approval_request"):  # 2026-12-01
			notify_survey_approval(self)
		if self.flags.get("row_all_applied"):  # 2026-12-12: was on the ROW Application
			notify_row_applied(self)
		changed = {f: self.get(f) for f in PROPAGATED_FIELDS if self.has_value_changed(f)}
		if changed and not self.flags.in_insert:
			for doctype in LINKED_DOCTYPES:
				frappe.db.set_value(doctype, {"ug_site": self.name}, changed, update_modified=False)

	def make_material_request(self):
		"""Draft Material Request from the PO lengths once the site may ask for material."""
		if self.flags.in_insert or self.is_mobilization:
			return
		try:
			from underground.underground.doctype.ug_material_request.ug_material_request import auto_material_request

			auto_material_request(self.name)
		except Exception:
			frappe.log_error(title=f"Auto material request failed for {self.name}")

	def fill_from_kmz(self):
		"""Read a newly attached KMZ here: the Attach field saves the form right after upload,
		so values filled in the browser would be overwritten by that save."""
		if not self.kmz_file and self.kmz_received:  # 2026-12-22: user - KMZ Received is set by the system only
			self.kmz_received = 0  # 2026-12-22: the KMZ file was removed, so it is no longer received
		if not self.kmz_file or (self.kmz_map and not self.has_value_changed("kmz_file")):
			return
		if not self.kmz_file.lower().endswith(".kmz"):
			# 2026-12-01: only a KMZ file is taken (refused when it is newly attached)
			if self.has_value_changed("kmz_file"):
				frappe.throw(_("Pre-Survey KMZ: attach the KMZ file (.kmz) only."))
			return
		try:
			data = parse_kmz_file(self.kmz_file, self.node_id)
		except frappe.ValidationError as e:
			frappe.msgprint(str(e), title=_("KMZ not read"), indicator="orange")
			return
		self.bb_kmz_length(data)  # 2026-12-26: BB site - the main route + its nodes' LM Paths, not one node's spur
		self.update({
			"kmz_type": data["kmz_type"],
			"kmz_start_latitude": data["start_latitude"],
			"kmz_start_longitude": data["start_longitude"],
			"kmz_latitude": data["latitude"],
			"kmz_longitude": data["longitude"],
			"kmz_tapping_point": data["tapping_point"],
			"kmz_tapping_distance": data["tapping_distance"],
			"kmz_route_length": data["proposed_length"],
			"kmz_existing_route_length": data["existing_length"],
			"kmz_map": data["map"],
			"kmz_received": 1,
			"kmz_received_date": self.kmz_received_date or self.auto_today(),  # 2026-12-26: old site - typed by hand
		})
		notes = list(data["warnings"])
		if data["node_id"] and not self.node_id:
			self.node_id = data["node_id"]
		# 2026-11-23: a node that is one part of the site's node ("PATAS" of "PATAS/KHADKIGAON") is the same site
		elif data["node_id"] and data["node_id"] != (self.node_id or "").strip() \
				and data["node_id"].upper() not in re.split(r"[/,\s]+", (self.node_id or "").upper()):
			notes.append(_("This KMZ is for node {0}, but the site is node {1}. Check the file.").format(
				data["node_id"], self.node_id))
		if flt(self.po_civil_length) and data["proposed_length"] > flt(self.po_civil_length):
			notes.append(_("KMZ route {0} m is more than the PO civil length {1} m: a length extension of about {2} m is needed.").format(
				data["proposed_length"], flt(self.po_civil_length), round(data["proposed_length"] - flt(self.po_civil_length))))
		frappe.msgprint(
			_("Read KMZ: proposed route {0} m, tapping point {1} m from site.").format(
				data["proposed_length"], data["tapping_distance"] or "?") + (" " + " ".join(notes) if notes else ""),
			indicator="orange" if notes else "green",
			alert=True,
		)
		# 2026-11-27: Route Name from the places along the KMZ route (underground.route_namer)
		try:
			from underground.route_namer import site_route

			site_route(self)
		except Exception:
			frappe.log_error(title=f"Route name from KMZ failed for {self.name}")

	def is_bb_site(self):
		"""2026-12-26: a BB site - its Work Type is UG Settings -> BB PO: Work Type."""
		return bool(self.work_type) and self.work_type == get_setting("bb_work_type")

	def bb_kmz_length(self, data, kmz_file=None):
		"""2026-12-26: user - "BB: same PO and same KMZ for all its sites". On a BB site the length read from the shared
		route KMZ is the node's own LM Path + an equal share of the main route (main route / the PO's BB sites); the
		tapping / tower points are the ends of the node's LM Path."""
		if not self.is_bb_site() or self.parent_site:  # 2026-12-30: an extra job keeps the metres it was made with
			return
		parts = bb_route_parts(kmz_file or self.kmz_file)
		if not parts or not (parts["route_length"] or parts["nodes"].get(self.node_id)):
			return  # 2026-12-26: not a route KMZ - the reader's own length stays
		count = max(len(bb_group(self)), 1)  # 2026-12-26: the BB sites of this PO (this one counted when new)
		data["proposed_length"] = round(flt(parts["nodes"].get(self.node_id)) + flt(parts["route_length"]) / count, 1)
		point = parts["points"].get(self.node_id) or {}
		if point.get("tap"):
			data["start_longitude"], data["start_latitude"] = point["tap"]  # 2026-12-26: where the node leaves the route
		if point.get("tower"):
			data["longitude"], data["latitude"] = point["tower"]

	def share_bb_kmz(self):
		"""2026-12-26: user - "if we attach the KMZ for one BB site, that KMZ should be attached to all the sites of that BB
		PO". The Pre / Post-Survey KMZ newly attached here goes on every other BB site of the PO (each reads its own node
		from it); then the PO metres are shared out again and the Rings marked."""
		if self.flags.from_bb_group or self.parent_site or not self.is_bb_site() or not self.po_number:
			return  # 2026-12-30: + an extra job site - shares nothing back to the PO's sites
		fields = [f for f in ("kmz_file", "post_survey_kmz") if self.get(f) and self.has_value_changed(f)]
		if not fields:
			return
		done, failed = [], []
		for name in bb_group(self):
			if name == self.name:
				continue
			doc = frappe.get_doc("UG Site", name)
			todo = [f for f in fields if doc.get(f) != self.get(f)]
			if not todo:
				continue
			try:
				for f in todo:
					doc.set(f, self.get(f))
					attach_file_copy(self.get(f), doc.name)  # 2026-12-26: the file opens from that site too
				doc.flags.from_bb_group = True  # 2026-12-26: no sharing back from it
				doc.flags.ignore_mandatory = True
				doc.save(ignore_permissions=True)
				done.append(doc.node_id or doc.name)
			except Exception as e:
				frappe.clear_last_message()
				failed.append(f"{doc.node_id or doc.name} ({e})")
		if "kmz_file" in fields:
			bb_share_metres(self)  # 2026-12-26: PO metres = LM Path + equal share of the rest
		bb_mark_rings(self)
		if done or failed:
			frappe.msgprint(_("KMZ attached to the other BB sites of PO {0}: {1}.").format(self.po_number, ", ".join(done) or "-")
			                + (" " + _("Not attached: {0}").format("; ".join(failed)) if failed else ""),
			                indicator="orange" if failed else "green", alert=True)

	def fill_from_post_survey_kmz(self):
		"""The revised KMZ after the survey: START (tapping) and END (tower) points, and the survey
		length when a route is drawn. The END is the point nearest the tower of the pre-survey KMZ."""
		if not self.post_survey_kmz or not self.has_value_changed("post_survey_kmz"):
			return
		if not self.post_survey_kmz.lower().endswith(".kmz"):  # 2026-12-01: KMZ only
			frappe.throw(_("Post-Survey KMZ: attach the KMZ file (.kmz) only."))
		tower = {"lat": flt(self.kmz_latitude), "lon": flt(self.kmz_longitude)} if flt(self.kmz_latitude) else None
		try:
			data = parse_kmz_file(self.post_survey_kmz, self.node_id, near=tower)
		except frappe.ValidationError as e:
			frappe.msgprint(str(e), title=_("Post-Survey KMZ not read"), indicator="orange")
			return
		if not data["start_latitude"]:
			frappe.msgprint(_("The Post-Survey KMZ has only one point: it needs the Start (tapping) and End (tower)."),
			                indicator="orange", alert=True)
		self.update({
			"survey_start_latitude": data["start_latitude"],
			"survey_start_longitude": data["start_longitude"],
			"survey_latitude": data["latitude"],
			"survey_longitude": data["longitude"],
			"survey_tapping_point": self.survey_tapping_point or data["tapping_point"],
			"kmz_post_survey": "Yes",
			"post_survey_kmz_map": data["map"],
		})
		if not flt(self.kmz_start_latitude) and data["start_latitude"]:
			# A Single Point pre-survey KMZ had no start: the survey found it.
			self.kmz_start_latitude, self.kmz_start_longitude = data["start_latitude"], data["start_longitude"]
		self.bb_kmz_length(data, self.post_survey_kmz)  # 2026-12-26: BB site - its LM Path + its share of the main route
		notes = []
		if data["proposed_length"]:
			self.survey_length = data["proposed_length"]
			self.flags.length_from_post_kmz = True  # 2026-12-24: the form did not know this length - Length Extension asked after save
			notes.append(_("survey length {0} m").format(data["proposed_length"]))
		else:
			notes.append(_("no route line, so enter the Survey Length by hand (Start to End is {0} m in a straight line)").format(
				data["tapping_distance"] or "?"))
		if tower and data["latitude"]:
			from underground.kmz_reader import distance

			moved = distance(tower, {"lat": data["latitude"], "lon": data["longitude"]})
			if moved > 100:
				notes.append(_("the End point is {0} m from the tower in the pre-survey KMZ: check it").format(round(moved)))
		frappe.msgprint(_("Read Post-Survey KMZ: {0}.").format("; ".join(notes)),
		                indicator="orange" if len(notes) > 1 or not data["proposed_length"] else "green", alert=True)

	def assign_zone(self):
		"""Give the site its area from its location (survey, else KMZ) when it has none yet."""
		from underground.underground.doctype.ug_zone.ug_zone import find_zone

		lat = flt(self.survey_latitude) or flt(self.kmz_latitude)
		lon = flt(self.survey_longitude) or flt(self.kmz_longitude)
		moved = any(
			self.has_value_changed(f)
			for f in ("survey_latitude", "survey_longitude", "kmz_latitude", "kmz_longitude")
		)
		if not (lat and lon) or (self.zone and not moved):
			return
		zone, how = find_zone(lat, lon)
		if zone and not self.zone:
			self.zone = zone
			frappe.msgprint(_("Area {0} set from the site location.").format(zone), indicator="green", alert=True)
		elif zone and zone != self.zone:
			frappe.msgprint(
				_("The site location is in area {0} ({1}), but the site's area is {2}.").format(zone, how, self.zone),
				indicator="orange",
				alert=True,
			)
		# 2026-12-04: test run 2 - this came on every save of a site with no area; now only when the location is new / moved
		elif not zone and not self.zone and (moved or self.is_new()):
			frappe.msgprint(
				_("No area found for this location. Add the area boundary or centre in UG Zone, or pick the area by hand."),
				indicator="orange",
				alert=True,
			)

	def check_cable_ids(self):
		"""Warn about a cable ID laid on the site that was never dispatched to it."""
		ids = {(row.cable_id or "").strip() for row in (self.get("cable_logs") or [])} - {""}  # 2026-12-24: Cable Laid removed - none
		if not ids or self.is_new():
			return
		from underground.erp_stock import stock_enabled

		if stock_enabled():
			# 2026-11-23: drums sent into the site's ERPNext warehouse
			dispatched = frappe.db.sql_list(
				"""select distinct d.ug_cable_id from `tabStock Entry Detail` d join `tabStock Entry` e on e.name = d.parent
				where e.docstatus = 1 and e.purpose = 'Material Transfer' and d.t_warehouse = %s and ifnull(d.ug_cable_id, '') != ''""",
				self.get("erp_warehouse") or "",
			)
			dispatched = [p for c in dispatched for p in re.split(r"[,;\n]+", c or "")]
		else:
			dispatch_item = frappe.qb.DocType("UG Material Dispatch Item")
			dispatched = (
				frappe.qb.from_(dispatch_item)
				.select(dispatch_item.cable_id)
				.distinct()
				.where((dispatch_item.ug_site == self.name) & dispatch_item.cable_id.isnotnull())
				.run(pluck=True)
			)
		unknown = sorted(ids - {(c or "").strip() for c in dispatched})
		if unknown:
			frappe.msgprint(
				_("Cable ID {0} was not dispatched to this site. Check the ID, or the Material Dispatch.").format(
					", ".join(unknown)),
				indicator="orange",
				alert=True,
			)

	def onload(self):
		# 2026-12-16: the form shows each assignment field read-only while it is locked (check_assignment_locks)
		self.set_onload("assign_locked", {a["field"]: int(bool(self.get(a["field"])) and not self.old_site  # 2026-12-28: old site - never locked
		                                                  and self.get(f"{a['prefix']}_approval_status") not in REASSIGN_OPEN)
		                                   for a in ASSIGNMENTS.values() if not a.get("no_approval")})  # 2026-12-24: vendor never locked
		# 2026-12-16: survey details read-only for everyone but the assigned survey person
		self.set_onload("survey_team_fields", [*SURVEY_TEAM_FIELDS, *SURVEY_TEAM_TABLES] if self.survey_owner_only() else [])
		self.set_onload("survey_decider", survey_decider(self))  # 2026-12-16: Approve / Reject Survey buttons for this step
		self.set_onload("people", self.people_names())  # 2026-12-28: names (not employee IDs) for the approval cards

	def people_names(self):
		"""2026-12-28: employee names of the assigned PM / Supervisor and the COO users' full names, for the form."""
		names = {f: frappe.db.get_value("Employee", self.get(f), "employee_name") or self.get(f)  # 2026-12-28: ID if no name
		         for f in ("project_manager", "supervisor") if self.get(f)}  # 2026-12-28: only fields that are filled
		coo = frappe.get_all("Has Role", filters={"role": COO_ROLE, "parenttype": "User",  # 2026-12-28: users holding the COO role
		                                          "parent": ["not in", ["Administrator", "Guest"]]}, pluck="parent")
		coo = [frappe.db.get_value("User", u, "full_name") or u  # 2026-12-28: full name, else the user ID
		       for u in coo if frappe.db.get_value("User", u, "enabled")]  # 2026-12-28: enabled users only
		if coo:
			names["coo"] = " / ".join(sorted(set(coo)))  # 2026-12-28: more than one COO -> all names
		return names

	def survey_owner_only(self):
		"""2026-12-16: True when a survey person is assigned and someone else has the form."""
		owner = self.survey_assigned_to
		return (bool(owner) and frappe.session.user not in (owner, "Administrator") and not self.flags.ignore_survey_owner
		        and not self.old_site)  # 2026-12-28: old site (data entry) - no step / lock rule, anything typed anywhere (user)

	def check_survey_owner(self):
		"""2026-12-16: test run - the PM gave the survey to the survey team, then was asked for the length, lat / long and
		photos. The survey details are now the assigned person's only; the PM keeps the planned date and the assignment."""
		before = self.get_doc_before_save()
		if self.is_new() or not before or not self.survey_owner_only():
			return
		col = lambda doc, table: [[r.get(c) for c in SURVEY_TEAM_TABLES[table].split()] for r in doc.get(table) or []]  # 2026-12-26: several columns
		if any(self.changed(f) for f in SURVEY_TEAM_FIELDS) or any(col(self, t) != col(before, t) for t in SURVEY_TEAM_TABLES):
			name = frappe.db.get_value("User", self.survey_assigned_to, "full_name") or self.survey_assigned_to
			frappe.throw(_("The survey details are filled by {0}, who is assigned the survey. You can change the planned date "
			               "and who does the survey.").format(frappe.bold(name)), title=_("Survey Team's Part"))

	def check_assignment_locks(self):
		"""2026-12-16: user's rule - once a PM / Supervisor / Vendor is sent for approval it cannot be changed or removed
		(waiting, accepted or closed); only after it is rejected may the person who assigns it pick someone else."""
		if self.is_new() or self.flags.allow_reassign or self.old_site:  # 2026-12-28: old site (data entry) - no step / lock rule, anything typed anywhere (user)
			return
		before = self.get_doc_before_save()
		if not before:
			return
		for kind, a in ASSIGNMENTS.items():
			if a.get("no_approval"):
				continue  # 2026-12-24: the vendor can be changed any time - nothing to approve
			old = before.get(a["field"])
			status = before.get(f"{a['prefix']}_approval_status")
			if old and old != self.get(a["field"]) and status not in REASSIGN_OPEN:
				msg = _("{0} {1} is {2}: it can be changed only after it is rejected.")
				name = frappe.db.get_value(a["doctype"], old, a["name_field"]) or old  # 2026-12-16: the person's name, not the ID
				frappe.throw(msg.format(_(kind), frappe.bold(name), _(status)), title=_("Assignment Locked"))

	def request_approvals(self):
		"""A newly assigned Project Manager, Supervisor or Vendor, or a new KMZ on a site they hold, needs their
		approval: mark it pending and send the request (with the KMZ) after saving."""
		self.flags.approval_requests = []
		for kind, a in ASSIGNMENTS.items():
			p = a["prefix"]
			if not self.get(a["field"]):
				self.update({f"{p}_approval_status": None, f"{p}_request_date": None, f"{p}_approved_on": None,
				             f"{p}_closed_on": None, f"{p}_approval_remarks": None})
				continue
			# 2026-11-25: the vendor approves nothing - the vendor the PM assigns is fixed at once (In Progress)
			if kind == "Vendor":
				# 2026-11-30: a newly assigned vendor is told (bell alert + phone push) after the save
				if self.has_value_changed(a["field"]):
					self.flags.vendor_assigned = True
				if self.has_value_changed(a["field"]) or self.get(f"{p}_approval_status") == "Pending":
					self.update({f"{p}_approval_status": "In Progress", f"{p}_request_date": self.get(f"{p}_request_date") or today(),
					             f"{p}_approved_on": today(), f"{p}_closed_on": None, f"{p}_approval_remarks": None})
				continue
			if self.old_site:  # 2026-12-28: old site (data entry) - no step / lock rule, anything typed anywhere (user): no COO / PM approval asked, nothing sent
				if self.has_value_changed(a["field"]) or self.get(f"{p}_approval_status") in (None, "", "Not Sent", "With COO", "Pending"):
					self.update({f"{p}_approval_status": "In Progress", f"{p}_request_date": self.get(f"{p}_request_date"),
					             f"{p}_closed_on": None, f"{p}_approval_remarks": None})  # 2026-12-28: accepted as it stands
				continue
			open_ = self.get(f"{p}_approval_status") in ("Pending", "In Progress")
			new_kmz = self.kmz_file and self.has_value_changed("kmz_file") and open_
			if kind in COO_FIRST and self.has_value_changed(a["field"]):
				# 2026-12-01: a newly assigned PM goes to the COO first; the PM is asked only after the COO's Yes
				# 2026-12-10: user's ask - the form asks "Send for COO approval?" on save; "Save only" (ug_hold_request)
				# keeps it Not Sent until Send for COO Approval; the COO assigning a PM approves it at once
				status = first_request_status(kind, hold=cint(self.get("ug_hold_request")))
				self.update({f"{p}_approval_status": status, f"{p}_request_date": today(),
				             f"{p}_approved_on": None, f"{p}_closed_on": None, f"{p}_approval_remarks": None})
				if status == "With COO":
					self.flags.coo_requests = [*(self.flags.coo_requests or []), kind]
				elif status == "Pending":
					self.flags.approval_requests.append(kind)
					self.flags.coo_self = [*(self.flags.coo_self or []), kind]
			elif self.has_value_changed(a["field"]) or new_kmz:
				self.update({f"{p}_approval_status": "Pending", f"{p}_request_date": today(),
				             f"{p}_approved_on": None, f"{p}_closed_on": None, f"{p}_approval_remarks": None})
				self.flags.approval_requests.append(kind)

	# ------------------------------------------------------------ identity and PO
	def register_airtel_po(self):
		"""File the PO PDFs attached here in the PO list (view only there): the first PO when it is
		attached, a revised PO when Attach Revised PO saves it."""
		revised = self.flags.revised_po
		if revised:
			self.file_po(revised.file_url, revised.po_type, revised.replaces)
		elif self.po_lines and (self.flags.in_insert or self.has_value_changed("po_copy")):
			self.file_po(self.po_copy)
		if self.flags.mo_po_changed:
			self.file_po(self.mo_po_copy, "Mobilization", link_lines=False)

	def file_po(self, file_url, po_type=None, replaces=None, link_lines=True):
		"""One PO PDF in the PO list, with this site on its own lines. A PO already filed from another
		node's site gets this site on this node's lines."""
		if not (file_url or "").lower().endswith(".pdf"):
			return
		from underground.underground.doctype.airtel_po.airtel_po import LINE_FIELDS, parse_file

		try:
			data = parse_file(file_url)
		except Exception:
			frappe.clear_last_message()
			return
		if not po_type and self.po_number not in (data.get("po_number"), data["po_no"]):
			return
		nodes = {line.get("node_id") for line in data["lines"]}
		# A single-node PO is all this site's; on a multi-node PO only the lines naming this node are.
		own = lambda node_id: len(nodes) == 1 or bool(node_id and same_node(node_id, site_keys(self)))  # 2026-12-26: or CWIP
		if frappe.db.exists("Airtel PO", data["po_no"]):
			po = frappe.get_doc("Airtel PO", data["po_no"])
			if po_type == "Revised PO" and cint(data.get("rev_no")) > cint(po.rev_no):
				# The new revision takes the PO's place in the list; each site keeps the earlier PDF in
				# PO History, and the other nodes' lines stay linked to their sites.
				linked = {line.node_id: line.ug_site for line in po.lines if line.ug_site}
				po.update({f: data.get(f) for f in ("po_date", "rev_no", "rev_date", "total_value", "payment_terms")})
				po.update({"po_file": file_url, "po_type": "Revised PO"})
				po.set("lines", [
					{**{f: line.get(f) for f in LINE_FIELDS},
					 "ug_site": self.name if own(line.get("node_id")) else linked.get(line.get("node_id"))}
					for line in data["lines"]
				])
				po.flags.ignore_permissions = True
				po.save()
			else:
				for line in po.lines:
					if not line.ug_site and own(line.node_id):
						line.db_set("ug_site", self.name, update_modified=False)
		else:
			frappe.get_doc(
				{
					"doctype": "Airtel PO",
					"po_file": file_url,
					"status": "Applied",
					"po_receipt_date": (self.flags.revised_po or {}).get("received_on") or self.po_receipt_date,
					"po_type": po_type or data["po_type"],
					"replaces_po": replaces if frappe.db.exists("Airtel PO", replaces or "") else None,
					**{f: data.get(f) for f in ("po_number", "po_no", "po_date", "rev_no", "rev_date",
					                           "internal_ref", "buyer_name", "old_po_ref", "total_value", "payment_terms")},
					"lines": [
						{**{f: line.get(f) for f in LINE_FIELDS}, "ug_site": self.name if own(line.get("node_id")) else None}
						for line in data["lines"]
					],
				}
			).insert(ignore_permissions=True)
		for row in self.po_lines if link_lines else []:
			if not row.airtel_po and not row.superseded:
				row.db_set("airtel_po", data["po_no"], update_modified=False)

	# ---------------------------------------------------------------- 2026-12-01: sections saved permanently
	def check_section_locks(self):
		"""A section (one permission level of the client's role sheet) saved permanently cannot be edited from the form
		or the app any more; only the COO unlocks it (unlock_section). "Save permanently?" on the form sends the
		sections to lock in section_lock_request."""
		before = self.get_doc_before_save()
		if before:
			self.locked_sections = before.get("locked_sections")  # set only here and by unlock_section
		locked = section_list(self.locked_sections)
		request, self.section_lock_request = section_list(self.section_lock_request), None
		if not is_user_edit(self) or self.old_site:  # 2026-12-28: old site (data entry) - no step / lock rule, anything typed anywhere (user)
			return
		changed = changed_sections(self, before)
		roles = set(frappe.get_roles())
		for fields, allowed, who in FIELD_GUARDS:
			if not allowed & roles and not is_super() and any(field_changed(self, before, f) for f in fields):  # 2026-12-19: + Every Step
				label = _(self.meta.get_label(fields[0]))
				frappe.throw(_("{0} is entered by {1} only.").format(label, _(who)), frappe.PermissionError)
		blocked = sorted(changed & locked)
		if blocked:
			frappe.throw(_("{0} is saved permanently and cannot be changed. Ask the COO to unlock it.").format(
				", ".join(_(LOCK_PARTS[s]) for s in blocked)), title=_("Section Locked"))
		writable = set(self.get_permlevel_access("write") or [])
		# 2026-12-02: a lock part (PO / KMZ / ...) may be locked by those who write its permission level
		new = sorted({s for s in request if s in LOCK_PARTS and part_level(s) in writable} - locked)
		if new:
			self.locked_sections = json.dumps(sorted(locked | set(new)))
			self.flags.lock_comments = [_("{0} saved permanently by {1}.").format(_(LOCK_PARTS[s]), frappe.session.user) for s in new]

	def validate_node_id(self):
		if self.parent_site:
			return  # 2026-12-30: an extra job of a site keeps that site's Node ID (user)
		if self.node_id and frappe.db.exists("UG Site", {"node_id": self.node_id, "name": ("!=", self.name),
		                                                 "parent_site": ["is", "not set"]}):  # 2026-12-30: extra jobs share it
			other = frappe.db.get_value("UG Site", {"node_id": self.node_id}, "name")
			frappe.throw(_("Node ID {0} is already used by site {1}.").format(frappe.bold(self.node_id), other))

	def track_po_revision(self):
		"""PO History logs every PO of the site with its PDF: the first PO from the field above,
		each revised PO from the Attach Revised PO button (attach_revised_po)."""
		self.original_po_number = short_po_no(self.original_po_number) or self.po_number
		if not (self.po_number and self.po_copy):
			return
		previous = self.get_doc_before_save()
		earlier_copy = previous.po_copy if previous else None
		if cint(self.revised_po_count):
			if earlier_copy and self.po_copy != earlier_copy and not self.old_site:  # 2026-12-28: old site (data entry) - no step / lock rule, anything typed anywhere (user)
				frappe.throw(_("The first PO stays on the site. Attach a revised PO with the Attach Revised PO button."))
			return
		# The first row is the one with this PDF. Until a revised PO comes, it follows the PO
		# attached above, which may be corrected.
		first = next((row for row in self.po_history if row.po_copy == self.po_copy), None)
		if first and first.po_number == self.po_number:
			return
		replaced = first or next((row for row in self.po_history if earlier_copy and row.po_copy == earlier_copy), None)
		if replaced:
			self.remove(replaced)
		lines = [line for line in self.po_lines if not line.superseded]
		self.log_po(next((line.po_type for line in lines if line.po_type), "Original"), self.po_number,
		            self.po_copy, self.po_receipt_date, lines, rev_no=self.po_rev_no, po_date=self.po_start_date)


	def fill_from_mo_po(self):
		"""The Mobilization PO attached above: its number, date, qty, rate and amounts, a PO History
		row (an earlier MO PO gets Replaced On), and on save the PO list."""
		if not self.mo_po_copy or not self.has_value_changed("mo_po_copy"):
			return
		values = mobilization_values(self.mo_po_copy, site_keys(self))  # 2026-12-26: Node ID or CWIP ID (Quality Patch)
		self.update({field: values[field] for field in MO_FIELDS})
		for row in self.po_history:
			if row.po_type == "Mobilization" and not row.replaced_on:
				row.replaced_on = today()
		self.log_po("Mobilization", values["mo_po_number"], self.mo_po_copy, values["mo_po_date"] or today(),
		            values["lines"], po_date=values["mo_po_date"])
		self.flags.mo_po_changed = True

	def log_po(self, po_type, po_number, po_copy, received_on, lines, rev_no=0, po_date=None):
		"""One PO History row: the PO, its PDF, and the totals of its own lines."""
		lines = [frappe._dict(line.as_dict() if hasattr(line, "as_dict") else line) for line in lines]
		work = [line for line in lines if line.scope != "Mobilization"]
		self.append(
			"po_history",
			{
				"po_type": po_type,
				"po_number": po_number,
				"rev_no": rev_no,
				"po_date": po_date,
				"po_copy": po_copy,
				"received_on": received_on,
				"po_amount": sum(flt(line.qty) * flt(line.rate) for line in lines),
				"civil_length": sum(flt(line.civil_length) for line in work),
				"optical_length": sum(flt(line.optical_length) for line in work),
				"attached_by": frappe.session.user,
				"lines": json.dumps([{k: line.get(k) for k in PO_LINE_FIELDS} for line in lines], default=str),
			},
		)

	# ------------------------------------------------------------ calculated fields
	def update_rollups(self):
		self.set_job_id_date()  # 2026-12-28: Job ID Received Date
		self.set_po_totals()
		self.set_ageing()
		self.set_survey_flags()
		self.set_final_length()
		self.set_row_rollup()
		self.set_progress_rollup()
		self.set_material_rollup()
		self.set_pp_rollup()
		self.set_billing()
		self.set_stage()

	def set_route_spec(self, warn=True):
		"""2026-12-29: user - "read the item code and display the number of ducts ... and number of chambers as per the
		distance". The UG Settings -> Route Specs row naming a PO item code of this site gives the town category, ducts,
		cable and chamber spacing; a row For Work Type of this site (Quality Capex) gives its ducts / cable instead, the
		spacing staying as per the town category. Chambers = distance / spacing, rounded up; the distance is the first
		filled of UG Settings -> Chambers Counted On. Chambers done = approved DPRs. 2026-12-30: user - "PO spec editable":
		town category, type, range, ducts, cable and spacing are typed over and kept; filled again from the row only when
		the item code changes (or the field is empty); chambers follow the spacing on the form. A distance outside the row's range
		(e.g. an LM item on a 5 km route) is shown in Range Check and, when it newly goes outside, as an orange warning."""
		import math

		def codes(text):  # 2026-12-29: "A/B, C" -> {"A", "B", "C"}
			return {c.strip().upper() for c in re.split(r"[,/\s]+", text or "") if c.strip()}

		specs = [r for r in frappe.get_cached_doc("UG Settings").get("route_specs") or [] if not r.disabled]
		mine = [(line.item_code or "").strip().upper() for line in self.po_lines
		        if line.item_code and not line.superseded and line.scope != "Mobilization"]  # 2026-12-29: work lines
		row, code = next(((r, c) for c in mine for r in specs if c in codes(r.item_codes)), (None, None))
		extra = next((r for r in specs if r.work_type and r.work_type == self.work_type), None)  # 2026-12-29: Quality Capex
		before_check = self.spec_range_check  # 2026-12-29: warn only when it newly goes outside the range
		for f in ("distance", "chambers", "chambers_done", "range_check"):
			self.set("spec_" + f, None)  # 2026-12-29: worked out again below
		auto = {  # 2026-12-30: the row's values - typed values are kept unless the item code changed
			"town_category": row.town_category, "route_type": row.route_type, "range": row.range_km,
			"ducts": cint(extra.ducts if extra and extra.ducts else row.ducts),
			"cable_type": extra.cable_type if extra and extra.cable_type else row.cable_type,
			"chamber_spacing": cint(row.chamber_spacing),
		} if row else {f: None for f in ("town_category", "route_type", "range", "ducts", "cable_type", "chamber_spacing")}
		refill = (code or None) != (self.spec_item_code or None)  # 2026-12-30: a new / changed item code - the row again
		self.spec_item_code = code
		for f, value in auto.items():
			if refill and (row or not self.is_new()) or (row and self.get("spec_" + f) in (None, "")):
				self.set("spec_" + f, value)  # 2026-12-30: an empty field also takes the row's value
		fields = [f.strip() for f in (get_setting("chamber_length_fields") or "").split(",") if f.strip()]
		self.spec_distance = next((flt(self.get(f)) for f in fields if self.meta.get_field(f) and flt(self.get(f))), 0)
		if self.spec_chamber_spacing and self.spec_distance:
			self.spec_chambers = math.ceil(self.spec_distance / self.spec_chamber_spacing)  # 2026-12-29: rounded up
		if not self.is_new():  # 2026-12-29: chambers the site team finished, approved by the PM
			self.spec_chambers_done = cint(sum(cint(c) for c in frappe.get_all(
				"UG Daily Progress", filters={"ug_site": self.name, "approval_status": "Approved"}, pluck="chambers")))
		if not row:
			return  # 2026-12-30: no item code row - the typed spec stays, no range to check
		km = flt(self.spec_distance) / 1000  # 2026-12-29: the row's range is in km
		if self.work_type == get_setting("bb_work_type") and self.po_number:  # 2026-12-29: BB - the whole route of the PO
			km += sum(flt(x) for x in frappe.get_all("UG Site", filters={"po_number": self.po_number, "name": ("!=", self.name),
			          "work_type": self.work_type}, pluck="spec_distance")) / 1000  # 2026-12-29: the other node sites' share
		low, high = flt(row.range_from_km), flt(row.range_to_km)  # 2026-12-29: 0 = no limit on that side
		if km and (low and km < low or high and km > high):
			self.spec_range_check = _("Outside range: {0} km, {1} {2} is {3} km").format(
				flt(km, 2), row.town_category, row.route_type or "", row.range_km)
			if warn and self.spec_range_check != before_check:
				frappe.msgprint(_("{0}. Check the PO item code, or whether a Length Extension is needed.").format(
					self.spec_range_check), indicator="orange", title=_("Length Outside the Item Code's Range"))
		elif km:
			self.spec_range_check = _("Within range")

	def set_sld(self):
		"""2026-12-30: user - "no SLD signature fields, just the option to attach the SLD; add SLD Uploaded Date". SLD
		Prepared (hidden, used by the stage and the mobile app) is ticked by the SLD file; the date is today when the file
		is attached and the date is empty (Old Site: typed by hand)."""
		self.sld_prepared = 1 if self.sld_file else 0
		if self.sld_file and self.has_value_changed("sld_file") and not self.sld_upload_date and not self.old_site:
			self.sld_upload_date = today()

	def set_po_totals(self):
		"""Superseded lines (replaced by a later PO) are left out; Mobilization lines make the MO amount."""
		for line in self.po_lines:
			line.amount = flt(line.qty) * flt(line.rate)
		active = [line for line in self.po_lines if not line.superseded]
		work = [line for line in active if line.scope != "Mobilization"]
		mobilization = [line for line in active if line.scope == "Mobilization"]
		self.po_amount = sum(flt(line.amount) for line in work)
		self.po_civil_length = sum(flt(line.civil_length) for line in work)
		self.po_optical_length = sum(flt(line.optical_length) for line in work)
		if mobilization and not self.mo_po_copy:
			self.mo_po_amount = sum(flt(line.amount) for line in mobilization)
		if not flt(self.td_scope_km) and self.po_civil_length:
			self.td_scope_km = self.po_civil_length / 1000
		# 2026-12-26: user - "when LA comes, LA + old PO = final amount": shown on the PO tab (Length Extension PO section)
		la = sum(flt(line.amount) for line in work if line.po_type == "Length Amendment")
		self.le_po_amount = la if self.le_po_number else 0
		self.le_old_po_amount = flt(self.po_amount) - la if self.le_po_number else 0
		self.le_final_amount = flt(self.po_amount) if self.le_po_number else 0
		# 2026-12-30: user - "PO end date blank": no longer PO Date + 180 days; typed by hand when needed

	def check_survey_approval(self):
		"""2026-12-01: a survey marked Done goes to the PM for approval (Pending). The approval fields change only through
		Approve / Reject. A survey entered by someone who may approve it is approved at once; a change to an approved or
		rejected survey (fields or photos) asks again. Survey back to Pending clears the approval."""
		before = self.get_doc_before_save()
		old = (before and before.survey_approval_status) or ""
		if (self.survey_approval_status or "") != old and not self.flags.survey_approval_action and not self.old_site:  # 2026-12-28: old site (data entry) - no step / lock rule, anything typed anywhere (user)
			frappe.throw(_("Survey Approval changes only with the Approve / Reject buttons."))
		if self.flags.survey_approval_action:
			return
		if self.survey_status != "Done":
			self.update({f: None for f in SURVEY_APPROVAL_FIELDS})
			return
		photos = lambda d: len([r for r in d.get("survey_photos") or [] if r.photo])
		# 2026-12-02: a rejected survey saved again from the survey screen (app: flags.survey_resubmit) goes back for
		# approval even with no field changed
		changed = (not before or before.survey_status != "Done" or not self.survey_approval_status
		           or (before.survey_approval_status == "Rejected" and self.flags.get("survey_resubmit"))
		           or any(self.has_value_changed(f) for f in SURVEY_WORK_FIELDS) or photos(self) != photos(before))
		if not changed:
			return
		user = frappe.session.user
		self.survey_done_by = user
		if self.old_site:  # 2026-12-28: old site (data entry) - no step / lock rule, anything typed anywhere (user): no PM / COO approval asked - approved at once
			self.update({"survey_approval_status": "Approved", "survey_approved_by": user,  # 2026-12-28: approved by who typed it
			             "survey_approved_on": frappe.utils.now_datetime(), "survey_rejection_reason": None})
			return
		# 2026-12-16: PM first, then the COO. A survey the site's PM sent himself (or a site with no PM) starts at the COO;
		# the PM who also holds the COO's approval is approved at once
		pm_done = user == self.pm_user or not self.pm_user
		if pm_done and can(SURVEY_APPROVE_KEY):
			self.update({"survey_approval_status": "Approved", "survey_approved_by": user,
			             "survey_approved_on": frappe.utils.now_datetime(), "survey_rejection_reason": None})
		else:
			self.update({"survey_approval_status": SURVEY_COO_STEP if pm_done else SURVEY_PM_STEP, "survey_approved_by": None,
			             "survey_approved_on": None, "survey_rejection_reason": None})
			self.flags.survey_approval_request = True

	def set_booking_lines(self):
		"""2026-12-01: pending quantity and delivery status of each Airtel portal order."""
		for row in self.get("airtel_bookings") or []:
			row.pending_qty = max(flt(row.ordered_qty) - flt(row.delivered_qty), 0)
			row.delivery_status = ("Delivered" if flt(row.ordered_qty) and not row.pending_qty
			                       else "Partly Delivered" if flt(row.delivered_qty) else "Pending")
		if any(r.order_no for r in self.get("airtel_bookings") or []) and not self.airtel_booking_status:
			self.airtel_booking_status = "Booked"
		if self.airtel_order_id or self.airtel_booking_ref:  # 2026-12-30: Order ID / Move Order No typed = booked (status hidden)
			self.airtel_booking_status = "Booked"

	def reset_deployment_plan(self):
		"""2026-12-01: a plan changed after the COO's decision goes back to Draft (send it to the COO again)."""
		if self.flags.deployment_action:
			return
		before = self.get_doc_before_save()
		if self.get("deployment_plan") and not self.deployment_plan_status:
			self.deployment_plan_status = "Draft"
		if before and before.deployment_plan_status in ("Approved", "Rejected", "Pending COO") \
				and field_changed(self, before, "deployment_plan"):
			self.deployment_plan_status = "Draft"

	def set_photos_received(self):
		"""2026-12-01: "Survey Photos Received" and "Final Geo-tagged Photos" follow their photo tables:
		a photo in the table means received."""
		has = lambda table: any(row.photo for row in self.get(table) or [])
		self.survey_photos_received = "Yes" if has("survey_photos") else "No"
		self.final_photos_status = "Received" if has("final_photos") else "Pending"

	def fill_survey_point_photos(self):
		"""2026-12-10: Start / End Point Photo of the survey: the start and end latitude / longitude are read from the
		photo (GPS tags or the geo-tag stamp), and each is checked against the KMZ (red when farther than
		UG Settings -> Photo Max Distance (km))."""
		from underground.utils import distance_flag, distance_text, get_setting, nearest_km, photo_location, site_points

		checks = []
		for photo, lat, lon, label, kmz in (
			("survey_start_photo", "survey_start_latitude", "survey_start_longitude", _("Start"), "kmz_start"),
			("survey_end_photo", "survey_latitude", "survey_longitude", _("End"), "kmz"),
		):
			if not self.get(photo):
				continue
			if self.has_value_changed(photo):
				try:
					found = photo_location(self.get(photo))
				except Exception:
					frappe.log_error(title="UG Site: could not read the survey photo location")
					found = {}
				if found.get("latitude") is not None:
					self.set(lat, found["latitude"])
					self.set(lon, found["longitude"])
				else:
					frappe.msgprint(_("No location found on the {0} Point Photo. Enter its latitude and longitude by hand.").format(label),
					                indicator="orange", alert=True)
			point = (flt(self.get(f"{kmz}_longitude")), flt(self.get(f"{kmz}_latitude")))
			points = [point] if point[0] and point[1] else (site_points(self.name) if not self.is_new() else [])
			km = nearest_km(self.get(lon), self.get(lat), points)
			flag = distance_flag(km) if km is not None else None
			if flag:
				checks.append(f"{label}: {flag}")
		self.survey_photo_check = " · ".join(checks) or None

	def far_survey_photos(self, only_new=False):
		"""2026-12-16: the survey photos flagged too far from the KMZ (rows and the Start / End point photos).
		2026-12-26: user - "remove the restriction for going forward": they never stop the survey now, they are only told
		to the PM (notify_far_survey_photos) and shown in Pending Approvals. only_new: just the ones this save added."""
		before = self.get_doc_before_save() if only_new else None
		old_rows = {r.name for r in (before.get("survey_photos") or [] if before else [])}
		old_check = (before.survey_photo_check or "") if before else ""
		far = [_("photo row {0} ({1})").format(r.idx, r.location_flag) for r in self.get("survey_photos") or []
		       if (r.location_flag or "").startswith("🔴") and not (only_new and r.name in old_rows)]
		far += [part.strip() for part in (self.survey_photo_check or "").split("·")
		        if "🔴" in part and not (only_new and part.strip() in old_check)]
		return far

	def notify_far_survey_photos(self):
		"""2026-12-26: user - "the PM should be notified that the survey photos were not taken at the survey location, so
		many km away". A bell alert to the site's PM for the far photos this save added (mail only when UG Settings ->
		Mail the PM About Far Survey Photos is ticked - off for now: user "don't open any mail")."""
		far = self.far_survey_photos(only_new=True)
		if not far or not self.pm_user:
			return
		from underground.vendor_billing import notify

		label = " ".join(filter(None, [self.node_id, self.node_name])) or self.name
		subject = _("Survey photos of site {0} not taken at the survey location: {1}").format(label, ", ".join(far))[:140]
		muted = frappe.flags.mute_emails
		frappe.flags.mute_emails = muted or not cint(get_setting("mail_far_survey_photos"))  # 2026-12-26: no mail for now
		try:
			notify([self.pm_user], subject, self)
		finally:
			frappe.flags.mute_emails = muted

	def auto_survey_done(self):
		"""2026-12-10: a survey with its length, end point and a photo entered but the status left on Pending (the app's
		Pending / Done chip not tapped) is marked Done, dated today; feasibility Feasible when not chosen."""
		if (self.survey_status or "Pending") != "Pending" or self.is_mobilization:
			return
		if not (flt(self.survey_length) and flt(self.survey_latitude) and flt(self.survey_longitude)
		        and any(row.photo for row in self.get("survey_photos") or [])):
			return
		if self.old_site and not self.survey_actual_date:  # 2026-12-26: old site - Done only with its real survey date
			return
		self.survey_status = "Done"
		self.survey_actual_date = self.survey_actual_date or today()
		self.site_feasibility = self.site_feasibility or "Feasible"
		frappe.msgprint(_("Survey marked Done (length, end point and photos are in)."), indicator="green", alert=True)

	def set_job_id_date(self):
		"""2026-12-28: user - "in the Job ID tab add Job ID received date": today when the Job ID is first entered, unless
		typed (Old Site: typed by hand - auto_today); a date typed by hand is kept."""
		if self.job_id and not self.job_id_received_date and self.has_value_changed("job_id"):
			self.job_id_received_date = self.auto_today()  # 2026-12-28: only a newly entered Job ID - older ones typed

	def auto_today(self):
		"""2026-12-26: user - old data entered now got today's dates, so the site's ageing went wrong (PATAS Day 534). On an
		Old Site (data entry) no date is filled with today: the real one is typed, and the ageing stays PO date -> real
		AT Offer date."""
		return None if self.old_site else today()

	def set_ageing(self):
		# FF1 submission is the handover: the site's clock stops there.
		handed_over = self.ff1_submission_status not in (None, "", "Pending") and self.ff1_submission_date
		self.handover_status = "Handed Over" if handed_over else "Pending"
		self.handover_date = self.ff1_submission_date if handed_over else None
		# 2026-12-28: user - "the site ageing should start from the KMZ receive date" (the PO receipt date is the day the PO
		# was attached in the system and confused the team): Day 0 is the KMZ Received Date; no KMZ yet - ageing 0
		start = self.kmz_received_date if self.kmz_received else None
		if start and self.get("ageing_start_date"):  # 2026-12-28: a new PO attached restarted the ageing (pop-up)
			start = max(getdate(start), getdate(self.ageing_start_date))  # 2026-12-28: the later one is Day 0
		end = self.handover_date if self.handover_status == "Handed Over" and self.handover_date else today()
		self.site_ageing = max(date_diff(end, start), 0) if start else 0  # 2026-12-28: never negative (future date typed)
		po_day = self.po_start_date or self.po_receipt_date  # 2026-12-28: the wait for the KMZ still counts from the PO date
		if self.kmz_received and self.kmz_received_date and po_day:
			self.kmz_ageing = date_diff(self.kmz_received_date, po_day)  # 2026-12-28: PO date -> KMZ received
		else:
			self.kmz_ageing = date_diff(end, po_day) if po_day else 0  # 2026-12-28: still waiting - PO date -> today
		self.kmz_overdue = int(
			not self.kmz_received and not self.is_mobilization and self.kmz_ageing > cint(get_setting("kmz_due_day"))
		)

	def sync_row_authorities(self):
		"""ROW table: a row for each Survey Authority ticked, and the rows' lengths add up to no more
		than the route length (survey, else KMZ route, else PO civil length)."""
		# 2026-12-22: user - the survey listing ROW authorities means ROW is needed: ROW Required becomes Yes by itself
		if self.survey_authorities and self.row_required != "Yes":
			self.row_required = "Yes"  # 2026-12-22: also over a "No" - the survey found authorities on the route
		if self.row_required != "No":
			listed = {row.authority_type for row in self.row_authorities}
			for row in self.survey_authorities:
				if row.authority_type not in listed:
					self.append("row_authorities", {"authority_type": row.authority_type})
					listed.add(row.authority_type)
		# 2026-12-16: one ROW length for the whole site (all its authorities), not split per authority row
		total = flt(self.get("row_length_m"))
		route = flt(self.survey_length) or flt(self.kmz_route_length) or flt(self.po_civil_length)
		if total and route and total > route + 0.5 and not self.old_site:  # 2026-12-28: old site (data entry) - no step / lock rule, anything typed anywhere (user)
			frappe.throw(_("The ROW length {0} m is more than the route length {1} m.").format(round(total, 1), round(route, 1)))

	def check_length_extension(self):
		"""Survey length over the PO civil length (e.g. 500 m against 478 m): the survey team says
		whether a length extension is recommended (with the reason) or not required."""
		if not (flt(self.po_civil_length) and flt(self.survey_length) > flt(self.po_civil_length)):
			return
		# Checked when the survey length or the answer changes, so older sites still save from jobs.
		if not (self.changed("survey_length") or self.has_value_changed("length_extension_recommendation")):
			return
		# 2026-12-28: user - "if the system recognises a length extension is required it should just give a warning, nothing
		# else, no restrictions": nothing asked or refused here - the one warning comes with the auto tick (set_survey_flags)
		if self.length_extension_recommendation == "Recommended":
			self.recommended_length = self.recommended_length or self.survey_length

	def set_final_length(self):
		"""Final civil and optical lengths come after FF1; the optical length is checked against
		the PO civil length (2026-12-31: kept as a plain value - no green / red, no stage hold)."""
		entered = flt(self.final_civil_length) or flt(self.final_optical_length)
		if entered and self.ff1_submission_status == "Pending" and not self.old_site and (  # 2026-12-28: old site (data entry) - no step / lock rule, anything typed anywhere (user)
				self.changed("final_civil_length") or self.changed("final_optical_length")):
			frappe.throw(_("Record the final civil and optical lengths after FF1 is submitted."))
		if entered and not self.final_length_date and not self.old_site:  # 2026-12-26: old site - typed by hand
			self.final_length_date = today()
		if flt(self.final_optical_length) and flt(self.po_civil_length):
			self.final_optical_vs_po = flt(self.final_optical_length) - flt(self.po_civil_length)
			self.final_length_status = "Over PO" if self.final_optical_vs_po > 0 else "Within PO"
		else:
			self.final_optical_vs_po = 0
			self.final_length_status = None

	def set_survey_flags(self):
		route_length = flt(self.survey_length) or flt(self.kmz_route_length)
		# 2026-12-24: user - editable: ticked by the system when a changed length puts the route over the PO civil length;
		# otherwise the tick (or untick) made by hand stays
		# 2026-12-24: only on a real save (refresh_site has no before-copy, and would re-tick a hand untick)
		lengths_changed = (self.is_new() or bool(self.get_doc_before_save())) and \
			any(self.changed(f) for f in ("survey_length", "kmz_route_length", "po_civil_length"))
		# 2026-12-28: user - "until the PO is attached the length extension is disabled": only with a PO
		if lengths_changed and self.po_copy and route_length > flt(self.po_civil_length) > 0:
			if not self.length_extension_required:  # 2026-12-28: a warning when the system ticks it
				frappe.msgprint(_("Route length {0} m is more than the PO civil length {1} m: Length Extension Required is "
				                  "ticked (you can untick it). Attach the LA PO when Airtel sends it.").format(
					round(route_length, 1), flt(self.po_civil_length)), title=_("Length Extension"), indicator="orange")  # 2026-12-28
			self.length_extension_required = 1  # 2026-12-24: auto tick - never auto untick (editable)
		self.truncation_required = int(self.site_feasibility == "Not Feasible")
		if self.truncation_required and self.truncation_status in (None, "", "Not Required"):
			self.truncation_status = "Requested"
			self.truncation_request_date = self.truncation_request_date or self.auto_today()  # 2026-12-26
		for status, date in (
			("length_extension_status", "length_extension_request_date"),
			("rate_revision_status", "rate_revision_request_date"),
		):
			if self.get(status) == "Requested" and not self.get(date) and not self.old_site:  # 2026-12-26: old site - by hand
				self.set(date, today())

	def set_row_rollup(self):
		"""2026-12-12: ROW from the site's ROW table (ROW Application removed): a permission letter ticks Permission
		Received, a demand note fills its received date (today) when empty."""
		rows = self.row_authorities if self.row_required != "No" else []
		# 2026-12-15: ROW flow per authority (application / demand note / payment / permission / ageing + SLA) -
		# underground.row; the nightly refresh (no doc before save, not new) only recalculates, never stops
		from underground.row import apply_row_rules

		strict = self.is_new() or bool(self.get_doc_before_save())
		self.row_airtel_paid = apply_row_rules(self, rows, strict)
		# 2026-12-16: user - ROW Length x Rate / m once for the site (same for all its authorities); an empty rate takes
		# the first authority type's ROW Authority Type -> Rate / m
		if rows and not flt(self.get("row_rate_per_m")):
			self.row_rate_per_m = flt(frappe.db.get_value("ROW Authority Type", rows[0].authority_type, "rate_per_m"))
		self.row_projected_cost = flt(self.get("row_length_m")) * flt(self.get("row_rate_per_m")) if rows else 0
		if not self.is_new():  # 2026-12-15: ROW Budget & Payments recalculated, so a save never writes old totals back
			from underground import row_money

			approved, t, free = row_money.available(self.name)
			self.row_budget = row_money.budget_of(self.name)
			self.row_budget_status = frappe.db.get_value(row_money.BUDGET, self.row_budget, "status") if self.row_budget else None  # 2026-12-15
			self.row_approved_budget, self.row_paid, self.row_pending = approved, t.paid, t.pending
			self.row_available, self.row_refundable_paid = free if approved else 0, t.refundable
		self.row_count = len(rows)
		# Job ID may be entered once an application is attached (or a permission is in)
		self.flags.row_submitted = any(row.application_pdf or row.permission_received for row in rows)
		all_applied = bool(rows) and all(row.application_pdf for row in rows)
		before = self.get_doc_before_save()
		was_applied = bool(before and before.row_required != "No" and before.row_authorities
		                   and all(row.application_pdf for row in before.row_authorities))
		self.flags.row_all_applied = all_applied and not was_applied and not self.is_new()
		if self.row_required == "No":
			self.row_overall_status = "Not Required"
		elif rows and all(row.permission_received for row in rows):
			self.row_overall_status = "All Received"
		elif any(row.permission_status == "Rejected" for row in rows):  # 2026-12-15: an authority refused permission
			self.row_overall_status = "Rejected"
		else:
			self.row_overall_status = "Pending" if self.row_required == "Yes" or rows else ""

	def set_progress_rollup(self):
		td = blowing = ibd = first = None  # 2026-12-21: + first - date of the first approved DPR
		if not self.is_new():
			dpr = frappe.qb.DocType("UG Daily Progress")
			td, blowing, ibd, first = (
				frappe.qb.from_(dpr)
				.select(Sum(dpr.td_km), Sum(dpr.cable_blowing_km), Sum(dpr.ibd_m), Min(dpr.progress_date))
				# 2026-11-28: only PM-approved Daily Progress counts (and so feeds vendor billing)
				.where((dpr.ug_site == self.name) & (dpr.approval_status == "Approved"))
				.run()[0]
			)
		self.td_cumulative_km = flt(td, 3)
		self.td_balance_km = flt(flt(self.td_scope_km) - flt(td), 3)
		self.cable_blowing_cumulative_km = flt(blowing, 3)
		self.ibd_done_m = flt(ibd)
		# 2026-12-21: e2e test - Execution Start Date stayed empty after approved DPRs, so the execution stage stayed
		# blank; an empty start date now takes the first approved DPR's date (a date typed in by hand is kept)
		if first and not self.execution_start_date:
			self.execution_start_date = first

	def set_material_rollup(self):
		from underground.erp_stock import stock_enabled

		# 2026-11-23: on ERPNext Stock the totals come from its ledger (below), not from the app's own documents
		erp = stock_enabled()
		received, dispatched = {}, {}
		if not self.is_new() and not erp:
			order_item = frappe.qb.DocType("UG Material Order Item")
			received = dict(
				frappe.qb.from_(order_item)
				.select(order_item.item, Sum(order_item.received_qty))
				.where((order_item.ug_site == self.name) & (order_item.parenttype == "UG Material Order"))
				.groupby(order_item.item)
				.run()
			)
			dispatch = frappe.qb.DocType("UG Material Dispatch")
			dispatch_item = frappe.qb.DocType("UG Material Dispatch Item")
			dispatched = dict(
				frappe.qb.from_(dispatch_item)
				.join(dispatch)
				.on(dispatch.name == dispatch_item.parent)
				.select(dispatch_item.item, Sum(dispatch_item.qty))
				.where(
					(dispatch_item.ug_site == self.name)
					& (dispatch_item.parenttype == "UG Material Dispatch")
					& (dispatch.dispatched == 1)
				)
				.groupby(dispatch_item.item)
				.run()
			)
		# Fibre cable laid: the length between the start and end meter readings of each drum.
		from underground.inventory import KM_UOMS

		laid = {}
		for row in self.get("cable_logs") or []:  # 2026-12-24: Cable Laid section removed (user) - nothing laid from drum readings
			row.length_m = abs(flt(row.end_reading) - flt(row.start_reading)) if flt(row.end_reading) else 0
			# readings are metres; a cable kept in km counts in km
			uom = (frappe.db.get_value("UG Material Item", row.item, "uom") or "").strip().lower() if row.item else ""
			laid[row.item] = laid.get(row.item, 0) + (row.length_m / 1000 if uom in KM_UOMS else row.length_m)
		# UG Stock Entry: returned to the warehouse (less at the site), consumed / damaged at the site.
		returned, used = {}, {}
		if not self.is_new() and erp:
			# 2026-11-23: ERPNext: sent into the site's warehouse, sent back, and used there (cable laid is counted
			# from the Cable Laid rows above, so its own Material Issues are left out here)
			from underground.inventory import movements

			for r in movements():
				if r.ug_site != self.name or r.warehouse:
					continue
				if r.kind in ("Dispatched", "Transfer") and r.qty_in:
					received[r.item] = received.get(r.item, 0) + r.qty_in
					dispatched[r.item] = dispatched.get(r.item, 0) + r.qty_in
				elif r.kind in ("Returned", "Transfer") and r.qty_out:
					returned[r.item] = returned.get(r.item, 0) + r.qty_out
				elif r.kind in ("Consumed", "Damaged") and not r.from_cable:
					used[r.item] = used.get(r.item, 0) + r.qty_out - r.qty_in
		elif not self.is_new() and frappe.db.table_exists("UG Stock Entry"):
			for r in frappe.db.sql(
				"""select e.entry_type, e.from_warehouse, i.item, sum(i.qty) as qty
				from `tabUG Stock Entry Item` i join `tabUG Stock Entry` e on e.name = i.parent
				where i.parenttype = 'UG Stock Entry' and i.ug_site = %s
				group by e.entry_type, e.from_warehouse, i.item""",
				self.name,
				as_dict=True,
			):
				if r.entry_type == "Return to Warehouse":
					returned[r.item] = returned.get(r.item, 0) + flt(r.qty)
				elif r.entry_type == "Site Consumption" or (r.entry_type == "Damage / Scrap" and not r.from_warehouse):
					used[r.item] = used.get(r.item, 0) + flt(r.qty)
		existing = {row.item for row in self.site_materials}
		for item in list(received) + list(dispatched) + list(laid) + list(returned) + list(used):
			if item not in existing:
				self.append("site_materials", {"item": item, "uom": frappe.db.get_value("UG Material Item", item, "uom")})
				existing.add(item)
		for row in self.site_materials:
			row.received_qty = flt(received.get(row.item))
			row.dispatched_qty = flt(dispatched.get(row.item)) - flt(returned.get(row.item))
			if row.item in laid or row.item in used:
				row.consumed_qty = flt(flt(laid.get(row.item)) + flt(used.get(row.item)), 3)
			row.balance_qty = row.received_qty - flt(row.consumed_qty)
		self.material_dispatched = int(any(flt(qty) > 0 for qty in dispatched.values()))
		# 2026-12-04: test run - 24F was asked 918 m, the store had 649, yet the site showed Material Dispatched.
		# On ERPNext Stock it is "dispatched" only when the site's submitted Material Requests have nothing left to send.
		if self.material_dispatched and erp and not self.is_new() and frappe.db.sql(
				"""select 1 from `tabMaterial Request Item` i join `tabMaterial Request` mr on mr.name = i.parent
				where mr.ug_site = %s and mr.docstatus = 1 and mr.material_request_type = 'Material Transfer'
					and mr.status not in ('Stopped', 'Cancelled') and i.qty > ifnull(i.ordered_qty, 0) limit 1""", self.name):
			self.material_dispatched = 0
		self.material_from_reco()  # 2026-12-16: the submitted Material Reco's consumed / wastage / recover per item
		self.material_received_qty = sum(flt(row.received_qty) for row in self.site_materials)
		self.material_consumed_qty = sum(flt(row.consumed_qty) for row in self.site_materials)
		self.material_balance_qty = self.material_received_qty - self.material_consumed_qty

	def material_from_reco(self):
		"""2026-12-16: user - the Material tab shows the reco's figures for duct and fibre alike: consumed, wastage and
		the quantity to recover from the contractor, from the latest submitted Material Reco of the site."""
		reco = None if self.is_new() else frappe.db.get_value("UG Material Reco", {"ug_site": self.name, "docstatus": 1},
		                                                       "name", order_by="creation desc")  # 2026-12-16: latest submitted
		lines = frappe.get_all("UG Material Reco Line", filters={"parent": reco, "parenttype": "UG Material Reco"},
		                       fields=["item", "consumed_open", "consumed_hdd", "mapa", "wastage_norm", "extra_wastage",
		                               "recover"]) if reco else []  # 2026-12-16: one line per material
		by_item = {l.item: l for l in lines}  # 2026-12-16: reco line of each material
		existing = {row.item for row in self.site_materials}  # 2026-12-16: a reco material not on the tab yet is added
		for item in by_item:
			if item not in existing:
				self.append("site_materials", {"item": item, "uom": frappe.db.get_value("UG Material Item", item, "uom")})
		for row in self.site_materials:  # 2026-12-16: reco figures win once a reco is submitted
			l = by_item.get(row.item)
			row.wastage_qty = flt(flt(l.wastage_norm) + flt(l.extra_wastage), 3) if l else 0  # 2026-12-16: norm + extra
			row.recover_qty = flt(l.recover, 3) if l else 0  # 2026-12-16: F. recover from contractor
			if l:  # 2026-12-16: laid (open trench + HDD + MAPA) as in the reco
				row.consumed_qty = flt(flt(l.consumed_open) + flt(l.consumed_hdd) + flt(l.mapa), 3)
			row.balance_qty = flt(flt(row.received_qty) - flt(row.consumed_qty) - flt(row.wastage_qty), 3)  # 2026-12-16: less wastage

	def set_pp_rollup(self):
		pps = []
		if not self.is_new():
			pps = frappe.get_all(
				"UG Punch Point", filters={"ug_site": self.name},
				fields=["status", "pp_group", "nc_resolved_date", "pp_round", "date_assigned"],
			)
		self.total_pp = len(pps)
		self.open_pp = sum(1 for pp in pps if pp.status != "Closed")
		self.field_pp = sum(1 for pp in pps if pp.pp_group == "Field")
		self.row_mail_doc_pp = self.total_pp - self.field_pp
		if not self.total_pp:
			self.pp_closure_status = "No PP"
		elif self.open_pp == self.total_pp:
			self.pp_closure_status = "Open"
		elif self.open_pp:
			self.pp_closure_status = "Partially Closed"
		else:
			self.pp_closure_status = "All Closed"
		resolved = [pp.nc_resolved_date for pp in pps if pp.nc_resolved_date]
		self.pp_closure_date = max(resolved) if self.pp_closure_status == "All Closed" and resolved else None
		rounds = {}
		for pp in pps:
			rounds.setdefault(cint(pp.pp_round) or 1, []).append(pp)
		self.pp_round = max(rounds) if rounds else 0
		self.set("pp_rounds", [])
		for no, items in sorted(rounds.items()):
			open_pp = sum(1 for pp in items if pp.status != "Closed")
			closed = [pp.nc_resolved_date for pp in items if pp.nc_resolved_date]
			self.append("pp_rounds", {
				"round_no": no,
				"raised_on": min((pp.date_assigned for pp in items if pp.date_assigned), default=None),
				"total_pp": len(items),
				"open_pp": open_pp,
				"closed_on": max(closed) if not open_pp and closed else None,
				"status": "All Closed" if not open_pp else "Open" if open_pp == len(items) else "Partially Closed",
			})

	def set_billing(self):
		# 2026-12-04: test run on live - Billing Ready stayed 0 through ATC, invoice and payment and turned 1 only at
		# completion, because it also waited for the reco and the zonal / central / state approvals. It now means
		# "the ATC bill can be raised"; those other checks moved to completion (closure_done) below.
		self.billing_ready = int(
			not self.is_mobilization
			and self.pp_closure_status in ("No PP", "All Closed")
			and self.atc_status in ("Ready", "Approved")
		)
		closure_done = (
			self.billing_ready
			and self.reconciliation_status == "Approved"
			and self.zonal_approval_status == "Approved"
			and self.central_approval_status == "Approved"
			and self.state_approval_status == "Approved"
		)
		self.set_billing_40()
		# physical completion; financial closure is separate (UG Invoice close_financially)
		self.operational_status = "Completed" if (self.final_ug_status == "Completed" or self.atc_status == "Approved"
		                                          or self.handover_status == "Handed Over") else "In Progress"
		self.financial_status = self.financial_status or "Open"
		# 2026-11-21: retention comes from the UG Invoices (only their ATC retention stage); the old 10%-of-invoice
		# guess is kept only for sites billed before UG Invoice
		if flt(self.invoice_amount) and not flt(self.retention_amount) and not self.is_new() 				and not frappe.db.exists("UG Invoice", {"ug_site": self.name, "docstatus": 1}):
			self.retention_amount = flt(self.invoice_amount) * flt(get_setting("retention_percent")) / 100

		if self.is_mobilization:
			self.final_ug_status = "Billing Only"
		elif self.truncation_status == "Closed":
			self.final_ug_status = "Truncated"
		elif self.handover_status == "Handed Over" and closure_done:
			self.final_ug_status = "Completed"
		else:
			self.final_ug_status = "Active"

	def set_billing_40(self):
		"""40% billing: N days (UG Settings, 180) after clock-off (the ATC), once trenching is done, retention and
		SD / BG are cleared. FTTB sites get their own rules later. 2026-12-12: user's ask - FTV is not part of the UG
		flow: removed."""
		self.clock_off_date = self.clock_off_date or self.atc_date
		# 2026-11-28: the wait after clock-off from UG Settings (was 180 in code)
		self.billing_40_due_date = add_days(self.clock_off_date, cint(get_setting("billing_40_after_days"))) if self.clock_off_date else None
		self.b40_trenching = int(flt(self.td_scope_km) > 0 and flt(self.td_balance_km) <= 0)
		self.b40_retention = int(self.retention_recovery_status == "Recovered")
		self.b40_sd_bg = int(self.sd_bg_recovery_status in ("Recovered", "NA") or not flt(self.sd_bg_outstanding))
		self.billing_40_ready = int(
			not self.is_mobilization
			and bool(self.billing_40_due_date) and getdate(self.billing_40_due_date) <= getdate(today())
			and all((self.b40_trenching, self.b40_retention, self.b40_sd_bg))
		)
		if self.billing_40_ready and not flt(self.billing_40_amount):
			self.billing_40_amount = flt(self.po_amount) * 0.4

	def close_finished_assignments(self):
		"""2026-12-04: test run on live - the site was Completed but the PM and vendor assignments stayed In
		Progress. When the site is Completed or Truncated, those still in progress are closed."""
		if self.final_ug_status not in ("Completed", "Truncated"):
			return
		for a in ASSIGNMENTS.values():
			p = a["prefix"]
			if self.get(f"{p}_approval_status") == "In Progress":
				self.set(f"{p}_approval_status", "Closed")
				self.set(f"{p}_closed_on", today())

	def set_stage(self):
		self.close_finished_assignments()
		self.current_stage = self.hold_stage(self.get_stage())  # 2026-12-12: waits while approvals / alerts are open
		end_day, _owner = get_stage_sla(self.current_stage) if self.current_stage in STAGES else (None, None)
		self.stage_sla_end_day = cint(end_day)
		self.stage_overdue = int(bool(end_day) and self.site_ageing > cint(end_day))
		self.current_execution_stage = self.get_execution_stage()

	def stage_hold_list(self, stage=None):
		"""2026-12-12: user's ask - what keeps the site from moving forward: approvals still waiting (statuses listed
		in UG Settings -> Stage Hold) and the alerts shown on the form (length over the PO, photo far from the KMZ).
		2026-12-26: `stage` = the stage the site is moving to; the length extension holds only from UG Settings ->
		Length Extension Holds From (client: the LA PO comes after the survey). No stage = the release / FF1 check."""
		if not cint(get_setting("stage_hold_on_alerts")):
			return []
		# 2026-12-28: the length extension no longer holds any stage (user: "just a warning, no restrictions")
		waiting = {v.strip() for v in (get_setting("stage_hold_waiting_statuses") or "").splitlines() if v.strip()}
		reasons = []
		for kind, a in ASSIGNMENTS.items():
			status = self.get(f"{a['prefix']}_approval_status")
			if self.get(a["field"]) and status in waiting and not a.get("no_approval"):  # 2026-12-24: vendor holds nothing
				reasons.append(_("{0} approval: {1}").format(_(kind), _(status)))
		for label, field, needed in (
			(_("Survey approval"), "survey_approval_status", self.survey_status == "Done"),
			# 2026-12-28: user - length extension "just a warning, no restrictions": it no longer holds the stage
		):
			if needed and self.get(field) in waiting:
				reasons.append(_("{0}: {1}").format(label, _(self.get(field))))
		# 2026-12-31: user - final optical length green / red logic removed: over the PO no longer holds the stage
		return reasons

	def hold_stage(self, stage):
		"""2026-12-12: the stage does not move forward while stage_hold_list has anything; the reasons show on the form."""
		reasons = self.stage_hold_list(stage)  # 2026-12-26: the stage it would move to decides the length extension hold
		before = self.get_doc_before_save()
		# refresh_site recalculates without a save: the stage still in the database is the one to hold
		old = before.current_stage if before else (None if self.is_new() else
		                                            frappe.db.get_value("UG Site", self.name, "current_stage"))
		order = list(STAGES) + ["Completed"]
		if reasons and old in order and stage in order and order.index(stage) > order.index(old):
			self.stage_hold_reasons = "\n".join(reasons)
			if not self.flags.stage_hold_told:
				self.flags.stage_hold_told = True
				frappe.msgprint(_("Stage stays at {0} until these are cleared:").format(_(old)) + "<br>"
				                + "<br>".join(frappe.utils.escape_html(r) for r in reasons),
				                title=_("Stage On Hold"), indicator="red")
			return old
		self.stage_hold_reasons = None
		return stage

	def get_stage(self):
		if self.final_ug_status == "Billing Only":
			return "MO - Billing Only"
		if self.final_ug_status in ("Truncated", "Completed"):
			return self.final_ug_status
		if self.atc_status in ("Ready", "Approved"):
			return STAGES[8]
		if self.ff1_submission_status not in (None, "", "Pending") or self.total_pp:
			return STAGES[7]
		if self.execution_release_date:
			return STAGES[6]
		# Until the survey finds it Feasible the site stays at KMZ / survey, even if a CWIP ID came with the PO.
		# 2026-12-12: user's ask - and until the survey is approved (COO); a rejected survey is done again
		if self.site_feasibility != "Feasible" or self.survey_approval_status != "Approved":
			return STAGES[2] if self.kmz_received else STAGES[1] if self.po_lines else STAGES[0]
		# VLC comes early (with CWIP, before the survey); material starts once the Job ID is in (2026-12-26: no approval)
		if self.material_dispatched or self.job_id:
			return STAGES[5]
		# 2026-12-04: test run 2 - the CWIP ID comes with the PO, so a feasible site jumped from Survey straight to
		# stage 5 and "4 - SLD and Exceptions" never showed. It stays at SLD until the SLD is prepared (or uploaded).
		if not (self.sld_prepared or self.airtel_works_upload_status == "Accepted"):
			return STAGES[3]
		if self.cwip_id or self.vlc_code or self.row_count or self.job_id or self.airtel_works_upload_status == "Accepted":
			return STAGES[4]
		if self.site_feasibility == "Feasible":
			return STAGES[3]
		if self.kmz_received:
			return STAGES[2]
		if self.po_lines:
			return STAGES[1]
		return STAGES[0]

	def get_execution_stage(self):
		if self.is_mobilization or not self.execution_start_date:
			return ""
		if self.atc_status in ("Ready", "Approved"):
			return "ATC"
		# 2026-12-04: test run - it stayed "PP" after FF1 was accepted and every punch point closed
		if cint(self.open_pp):
			return "PP"
		if self.ff1_submission_status == "Accepted":
			return "ATC"
		if self.total_pp:
			return "PP"
		if self.ff1_submission_status not in (None, "", "Pending"):
			return "FF1"
		if self.otdr_status not in (None, "", "Pending"):
			return "Testing"
		if self.splicing_status not in (None, "", "Pending"):
			return "Splicing"
		if flt(self.cable_blowing_cumulative_km):
			return "Cable Blowing"
		return "T&D"

	# ------------------------------------------------------------ process gates
	def changed(self, fieldname):
		"""True when `fieldname` is being set or changed by this save."""
		previous = self.get_doc_before_save()
		if not previous:
			return bool(self.get(fieldname))
		# 2026-11-21: compared as text, so a date sent by the form ("2026-11-21") equals the stored date
		norm = lambda v: "" if v in (None, "", 0, 0.0) else str(v)
		return norm(self.get(fieldname)) != norm(previous.get(fieldname))

	def validate_gates(self):
		if self.old_site:  # 2026-12-28: old site (data entry) - no step / lock rule, anything typed anywhere (user): no gate
			return
		# 2026-12-04: test run 2 - a survey was marked Done (and approved) with no length, feasibility or photo.
		# Done now needs the survey date, the feasibility, a photo, and the length when Feasible.
		if self.survey_status == "Done" and self.changed("survey_status"):
			missing = []
			if not self.survey_actual_date:
				missing.append(_("Survey Actual Date"))
			if not self.site_feasibility:
				missing.append(_("Site Feasibility"))
			if self.site_feasibility == "Feasible" and not flt(self.survey_length):
				missing.append(_("Survey Length"))
			if not any(row.photo for row in self.get("survey_photos") or []):
				missing.append(_("at least one survey photo"))
			if missing:
				frappe.throw(_("Before marking the survey Done, fill:") + "<br>• " + "<br>• ".join(missing),
				             title=_("Survey not complete"))
		# 2026-12-10: Execution - OTDR / testing Passed needs at least one final geo-tagged photo (not only at FF1)
		if self.otdr_status == "Passed" and self.changed("otdr_status") 				and not any(row.photo for row in self.get("final_photos") or []):
			frappe.throw(_("Add at least one Final Geo-tagged Photo before setting OTDR / Testing to Passed."),
			             title=_("Final photo required"))
		# 2026-12-04: test run 2 - the release date could be moved after Daily Progress already entered; it may not be
		# later than the first DPR date (nor in the future)
		if self.execution_release_date and self.changed("execution_release_date") and not self.is_new():
			if getdate(self.execution_release_date) > getdate(today()):
				frappe.throw(_("Execution Release Date cannot be in the future."))
			first = frappe.db.get_value("UG Daily Progress", {"ug_site": self.name}, "progress_date", order_by="progress_date asc")
			if first and getdate(self.execution_release_date) > getdate(first):
				frappe.throw(_("Execution Release Date cannot be after the first Daily Progress ({0}).").format(
					frappe.format(first, {"fieldtype": "Date"})))
		# 2026-12-04: test run - OTDR "Passed" went in with no report attached
		if self.otdr_status == "Passed" and not self.otdr_report and self.changed("otdr_status"):
			frappe.throw(_("Attach the OTDR report before marking OTDR / Testing Passed."))
		if self.site_feasibility == "Not Feasible" and not (self.non_feasibility_reason or "").strip():
			frappe.throw(_("Enter the Non-Feasibility Reason before marking the site Not Feasible."))
		if self.row_required == "No" and not (self.row_not_required_reason or "").strip():
			frappe.throw(_("Enter the reason ROW is not required."))
		if self.is_mobilization:
			return

		if self.sld_prepared and self.changed("sld_prepared") and self.kmz_type == "Single Point" and not self.post_survey_kmz:
			frappe.throw(_("This site's KMZ is Single Point: attach the Post Survey KMZ before the SLD."))
		if self.job_id and self.changed("job_id") and self.row_required != "No" and not self.flags.row_submitted:
			frappe.throw(
				_("Job ID can be entered only after at least one ROW application is attached in the ROW tab, or ROW is marked not required.")
			)
		if self.execution_release_date and self.changed("execution_release_date"):
			self.validate_release()
		self.validate_depth_deviations()
		if self.ff1_submission_status != "Pending" and self.changed("ff1_submission_status"):
			self.validate_ff1()
		if self.central_approval_status == "Approved" and self.changed("central_approval_status"):
			if self.zonal_approval_status != "Approved":
				frappe.throw(_("Central Approval follows Zonal Approval: get the zonal approval first."))
		if self.state_approval_status == "Approved" and self.changed("state_approval_status"):
			if self.central_approval_status != "Approved":
				frappe.throw(_("State Approval follows Central Approval: get the central approval first."))
		b40_fields = ("billing_40_status", "billing_40_invoice_no", "billing_40_amount")
		if not self.billing_40_ready and self.billing_40_status != "Pending" and any(self.changed(f) for f in b40_fields):
			frappe.throw(_("40% billing opens {0} days after clock-off, once trenching, retention and SD / BG are clear.").format(
				cint(get_setting("billing_40_after_days"))))
		# 2026-11-21: invoice no / date / amount / status now come from the UG Invoices of the site (read-only here,
		# set by underground.underground.doctype.ug_invoice.ug_invoice.update_site_billing), so no gate on them

	def validate_release(self):
		missing = []
		if self.row_overall_status not in ("All Received", "Not Required"):
			missing.append(_("ROW permissions all received (or ROW not required)"))
		if not self.job_id:  # 2026-12-24: user - Job ID Mapping Status removed; the Job ID itself is needed
			missing.append(_("Job ID"))
		# 2026-12-04: test run 2 - with Material Dispatched now meaning "everything sent", a site with part of its
		# material (24F 649 of 918 m) could not be released. Release needs some material at the site, not all of it.
		if not (self.material_dispatched or flt(self.material_received_qty) > 0):
			missing.append(_("material at the site"))
		if not (self.execution_vendor or self.team_vendor):
			missing.append(_("execution vendor / team assigned"))
		missing += self.hold_gate_list()  # 2026-12-21: e2e test - release went ahead while the stage was on hold (Job ID approval Pending)
		if missing:
			frappe.throw(
				_("The site cannot be released for execution yet. Still needed:") + "<br>• " + "<br>• ".join(missing),
				title=_("Release gate"),
			)

	def hold_gate_list(self):
		"""2026-12-21: e2e test - the stage was held (Job ID approval Pending) but release / FF1 still went ahead.
		The hold reasons now also stop release and FF1, unless UG Settings -> Allow Release / FF1 While On Hold."""
		if cint(get_setting("allow_work_while_stage_on_hold")):  # 2026-12-21: switch in UG Settings -> Stage Hold
			return []
		return [_("cleared: {0}").format(r) for r in self.stage_hold_list()]  # 2026-12-21: same reasons as the stage hold

	def validate_ff1(self):
		"""FF1 goes in with the required documents: test passed, ROW permission and final site photos."""
		missing = []
		if self.otdr_status != "Passed":
			missing.append(_("OTDR / Testing Passed"))
		if self.execution_documents_status != "Complete":
			missing.append(_("Execution Documents Complete"))
		if self.row_overall_status not in ("All Received", "Not Required"):
			missing.append(_("ROW permission received (or ROW not required)"))
		if self.final_photos_status != "Received":
			missing.append(_("final geo-tagged photos received"))
		missing += self.hold_gate_list()  # 2026-12-21: e2e test - FF1 went in while the stage was on hold
		if missing:
			frappe.throw(
				_("FF1 cannot be submitted yet. Still needed:") + "<br>• " + "<br>• ".join(missing),
				title=_("FF1 gate"),
			)

	def validate_depth_deviations(self):
		previous = self.get_doc_before_save()
		before = {row.name: flt(row.approved_depth) for row in previous.depth_deviations} if previous else {}
		for row in self.depth_deviations:
			if flt(row.approved_depth) and flt(row.approved_depth) != before.get(row.name):
				if row.status not in ("Approved", "Closed"):
					frappe.throw(
						_("Depth Deviation row {0}: a reduced depth can be recorded only after Airtel approves the stretch.").format(
							row.idx
						)
					)


def refresh_site(site):
	"""Recalculate a site's rollups and ageing without running the gates.

	Called when a linked record changes and by the nightly job."""
	if not site or not frappe.db.exists("UG Site", site) or frappe.flags.ug_deleting_site == site:  # 2026-11-27
		return
	doc = frappe.get_doc("UG Site", site)
	doc.update_rollups()
	doc.set_route_spec(warn=False)  # 2026-12-29: chambers done from the DPRs; no pop-up on another form
	doc.db_update()
	# The round tracker is rebuilt on every refresh.
	frappe.db.delete("UG PP Round", {"parent": doc.name, "parenttype": "UG Site"})
	for row in doc.pp_rounds:
		row.db_insert()
	for table in ("row_authorities", "site_materials"):
		for row in doc.get(table):
			if row.get("__islocal") or not row.name:
				row.db_insert()
			else:
				row.db_update()
	doc.notify_update()


@frappe.whitelist()
def get_stage_slas():
	"""The stage SLA days and owners, for the Stage Journey on the site form and list."""
	return frappe.get_all("UG Stage SLA", fields=["name", "start_day", "end_day", "owner_role"], order_by="name asc",
	                      ignore_permissions=True)


@frappe.whitelist()
def read_po_copy(file_url, site=None, node_id=None):
	"""Values for the UG Site form from an attached Airtel PO PDF. On a PO for several nodes the site
	takes one node's lines: the Node ID already on the form, else the first node with no site yet."""
	from underground.underground.doctype.airtel_po.airtel_po import file_name, find_site, is_cwip_key, parse_file, site_line

	frappe.has_permission("UG Site", "create" if not site else "write", throw=True)
	data = parse_file(file_url)
	nodes = list(dict.fromkeys(line["node_id"] for line in data["lines"] if line.get("node_id")))
	if node_id not in nodes and site:  # 2026-12-26: a Quality Patch site is found on the PO by its CWIP ID
		cwip = frappe.db.get_value("UG Site", site, "cwip_id")
		node_id = cwip if cwip in nodes else node_id
	if node_id not in nodes:
		node_id = next((n for n in nodes if find_site(n) in (None, site)), nodes[0] if nodes else None)
	lines = [line for line in data["lines"] if line.get("node_id") == node_id] or data["lines"]
	work_type = guess_work_type(lines, file_name(file_url))
	need_by = [line["need_by"] for line in lines if line.get("need_by")]
	bb = bb_po(data)  # 2026-12-26: a line naming several nodes - BB PO: one UG Site per ticked node (pop-up)
	if bb:
		nodes, lines = bb["nodes"], data["lines"]
		node_id = node_id if node_id in nodes else None  # 2026-12-26: an existing BB site keeps its node
		need_by = [line["need_by"] for line in lines if line.get("need_by")]
		work_type = get_setting("bb_work_type")  # 2026-12-26: UG Settings -> BB PO: Work Type
		bb["sites"] = {node: find_site(node) for node in nodes}  # 2026-12-26: nodes that have a site already
		shared = {line["line_no"] for line in bb["lines"]}  # 2026-12-26: lines naming the nodes
		whole_lines = [f'{line.get("line_no")} {line.get("scope") or ""} {flt(line.get("qty")):g} {line.get("uom") or ""}'.strip()
		               for line in data["lines"] if str(line.get("line_no") or "") not in shared]  # 2026-12-26: naming no node
	existing_site = find_site(node_id) if node_id else None
	return {
		"bb": bb,  # 2026-12-26: {route, nodes, lines} - the form asks which nodes and how many metres each
		"po_number": data["po_no"],
		"nodes": nodes,
		"po_start_date": data.get("po_date"),
		"po_end_date": None,  # 2026-12-30: user - PO End Date left blank (typed by hand)
		"po_type": data["po_type"],
		"rev_no": data.get("rev_no"),
		"rev_date": data.get("rev_date"),
		"node_id": None if is_cwip_key(node_id) else node_id,  # 2026-12-26: a CWIP key is no Node ID - typed on the site
		"cwip_id": next((line["cwip_id"] for line in lines if line.get("cwip_id")), None),
		"cwip": cwip_po(data),  # 2026-12-26: Quality Patch - one UG Site per CWIP (pop-up)
		"nfa_no": data.get("internal_ref"),
		"work_type": work_type if work_type and frappe.db.exists("UG Work Type", work_type) else None,
		"ibd_included": int(work_type == "LM" and any(line.get("scope") == "IBD" for line in lines)),
		# 2026-12-10: user's ask - the PO shows on the lines at once, also for a PO not in the PO list yet (filed on save)
		"po_lines": [site_line(data["po_no"], data["po_type"], line) for line in lines],
		"total_value": data.get("total_value"),
		"existing_site": existing_site if existing_site != site else None,
		"free_nodes": [node for node in nodes if not find_site(node)],
		"whole_lines": whole_lines if bb else [],  # 2026-12-26: BB - lines naming no node (go whole to one node site)
	}


def cwip_po(data):
	"""2026-12-26: client - "service PO with 6 items, each with a CWIP ID ... for each entry a separate UG Site". A PO whose
	lines name no node but 2+ CWIP IDs: one row per CWIP [{cwip_id, lines, scope, qty, uom, route, site}]; None otherwise."""
	from underground.po_reader import cwip_route, guess_node_id
	from underground.underground.doctype.airtel_po.airtel_po import find_site, is_cwip_key

	if any(guess_node_id(line.get("description") or "") for line in data["lines"]):
		return None  # 2026-12-26: a node named - the node flow
	rows = {}
	for line in data["lines"]:
		key = line.get("node_id")
		if not is_cwip_key(key):
			continue
		row = rows.setdefault(key, {"cwip_id": key, "lines": [], "scope": line.get("scope"), "qty": 0, "uom": line.get("uom"),
		                            "route": cwip_route(line.get("description")), "site": find_site(key)})
		row["lines"].append(str(line.get("line_no") or ""))  # 2026-12-26: a CWIP on two lines - one site, both lines
		row["qty"] += flt(line.get("qty"))
	if len(rows) < 2:
		return None  # 2026-12-26: one CWIP - one site, the usual form
	return [{**row, "lines": ", ".join(row["lines"])} for row in rows.values()]


@frappe.whitelist()
def create_cwip_sites(file_url, picks, po_receipt_date=None, district=None):
	"""2026-12-26: client - "each entry a separate UG Site; a column to fill the Node ID which we find with the help of CWIP".
	One UG Site per ticked CWIP of a Quality Patch PO, with that CWIP's lines and the Node ID typed in the pop-up (blank =
	typed on the site later). All sites are made together, or none."""
	from underground.underground.doctype.airtel_po.airtel_po import file_name, find_site, parse_file, site_line

	frappe.has_permission("UG Site", "create", throw=True)
	picks = frappe.parse_json(picks) or []  # 2026-12-26: [{cwip_id, node_id}] - ticked CWIPs only
	data = parse_file(file_url)
	if not cwip_po(data):
		frappe.throw(_("This PO has no separate CWIP IDs on its lines."))
	if not picks:
		frappe.throw(_("Tick at least one CWIP."))
	created, existing = [], []
	for pick in picks:
		cwip = pick.get("cwip_id")
		lines = [line for line in data["lines"] if line.get("node_id") == cwip]
		if not lines:
			frappe.throw(_("CWIP {0} is not on this PO.").format(cwip))
		if find_site(cwip):
			existing.append(cwip)
			continue
		node_id = (pick.get("node_id") or "").strip() or None  # 2026-12-26: found from the CWIP, typed in the pop-up
		work_type = guess_work_type(lines, file_name(file_url))
		if not (work_type and frappe.db.exists("UG Work Type", work_type)):
			frappe.throw(_("The Work Type of CWIP {0} could not be read from the PO.").format(cwip))
		need_by = [line["need_by"] for line in lines if line.get("need_by")]
		site = frappe.get_doc({
			"doctype": "UG Site",
			"po_copy": file_url,
			"po_number": data["po_no"],
			"po_rev_no": data.get("rev_no"),
			"po_rev_date": data.get("rev_date"),
			"po_receipt_date": po_receipt_date or today(),
			"po_start_date": data.get("po_date"),
			"po_end_date": None,  # 2026-12-30: user - PO End Date left blank (typed by hand)
			"nfa_no": data.get("internal_ref"),
			"node_id": node_id,
			"cwip_id": cwip,
			"work_type": work_type,
			"district": district,
			"po_lines": [{**site_line(None, data["po_type"], line), "node_id": node_id} for line in lines],
		}).insert()
		created.append({"name": site.name, "cwip_id": cwip, "node_id": node_id})
	return {"po_number": data["po_no"], "created": created, "existing": existing}


def bb_po(data):
	"""2026-12-26: user - "BB: the nodes are given in the description; each node a separate UG Site, managed like LM".
	{route, nodes, lines: [{line_no, scope, qty, uom, nodes, metre}]}; None unless a line names at least UG Settings ->
	BB PO: Nodes in One Line nodes. A metre line (T&D in metres) is shared out between the sites by metres."""
	from underground.po_reader import all_node_ids, route_name
	from underground.underground.doctype.airtel_po.airtel_po import site_line

	least = cint(get_setting("bb_min_nodes"))  # 2026-12-26: from UG Settings (default 2)
	lines = []
	for line in data["lines"]:
		nodes = all_node_ids(line.get("description"))  # 2026-12-26: every node the line names
		if len(nodes) >= least:
			lines.append({"line_no": str(line.get("line_no") or ""), "scope": line.get("scope"), "qty": flt(line.get("qty")),
			              "uom": line.get("uom"), "nodes": nodes,
			              "metre": int(bool(flt(site_line(None, None, line)["civil_length"])))})  # 2026-12-26: split by metres
	if not lines:
		return None
	nodes = list(dict.fromkeys(n for line in lines for n in line["nodes"]))  # 2026-12-26: all of them, in PO order
	route = next((route_name(line.get("description")) for line in data["lines"] if route_name(line.get("description"))), None)
	route = route or "/".join(nodes)  # 2026-12-26: no route named - the nodes
	# 2026-12-30: user - "5 nodes: make it 6; the 6th is the route (last node to the tapping point) - same PO, same KMZ,
	# its own Job ID". One more site, named UG Settings -> Route Site Node ID Prefix + the route; it takes a share of the
	# metre (T&D) lines like a node (it has no LM Path) and no IBD. Off with UG Settings -> BB PO: Add a Route Site.
	route_site = None
	if cint(frappe.db.get_single_value("UG Settings", "bb_route_site")):
		route_site = f'{get_setting("bb_route_site_prefix") or ""}{route}'.strip()
		for line in lines:
			if line["metre"]:
				line["nodes"] = line["nodes"] + [route_site]  # 2026-12-30: the route stretch is laid too
		nodes.append(route_site)
	return {"route": route, "nodes": nodes, "lines": lines, "route_site": route_site}


@frappe.whitelist()
def create_bb_sites(file_url, picks, extra_node=None, lm=None, po_receipt_date=None, district=None):
	"""2026-12-26: user - "BB: each node a separate UG Site, like LM; IBD may come together". One UG Site per ticked node of
	a BB PO. Every line naming the nodes (T&D, and IBD - user: "the 2nd line has the same nodes, it is the IBD of that
	node") is shared out between the ticked nodes it names: a node with a qty typed takes it; the others take their KMZ
	LM Path (lm, metre lines only) + an equal share of what is left, so the sites add up to the PO. Lines naming no node
	go whole to extra_node (picked in the pop-up). All sites are made together, or none."""
	from underground.underground.doctype.airtel_po.airtel_po import find_site, parse_file, site_line

	frappe.has_permission("UG Site", "create", throw=True)
	picks = frappe.parse_json(picks) or []  # 2026-12-26: [{line_no, node, qty}] - BB lines, ticked nodes only
	lm = {k: flt(v) for k, v in (frappe.parse_json(lm) or {}).items()}  # 2026-12-26: node -> KMZ LM Path metres
	data = parse_file(file_url)
	bb = bb_po(data) or frappe.throw(_("This PO names no several nodes in one line - it is not a BB PO."))
	base = {str(line.get("line_no") or ""): line for line in data["lines"]}  # 2026-12-26: PO line by its number
	named = {line["line_no"]: line for line in bb["lines"]}  # 2026-12-26: lines naming the nodes - shared out
	nodes = [n for n in dict.fromkeys(p.get("node") for p in picks) if n]  # 2026-12-26: ticked nodes, pop-up order
	if not nodes:
		frappe.throw(_("Tick at least one node."))
	for node in nodes:
		if node not in bb["nodes"]:
			frappe.throw(_("Node {0} is not named in this PO.").format(node))
	extra_node = extra_node if extra_node in nodes else nodes[0]
	by_node = {node: [] for node in nodes}

	def cut(line_no, qty, node):
		"""2026-12-26: the PO line cut to qty for one node; money (and a metre line's length) follows the qty."""
		row = site_line(None, data["po_type"], base[line_no])
		part = qty / flt(base[line_no].get("qty")) if flt(base[line_no].get("qty")) else 0  # 2026-12-26: share of the line
		for f in ("tax_amount", "line_total", "cgst", "sgst", "igst"):
			row[f] = flt(flt(row.get(f)) * part, 2)
		length = qty if named[line_no]["metre"] else 0  # 2026-12-26: IBD has no route length
		row.update({"qty": qty, "civil_length": length, "optical_length": length, "node_id": node})
		return row

	for line_no, line in named.items():
		mine = [p for p in picks if str(p.get("line_no") or "") == line_no and p.get("node") in by_node
		        and p.get("node") in line["nodes"]]  # 2026-12-26: ticked nodes this line names
		if not mine:
			continue
		typed = {p["node"]: flt(p.get("qty")) for p in mine if flt(p.get("qty")) > 0}  # 2026-12-26: qty typed
		auto = [p["node"] for p in mine if p["node"] not in typed]  # 2026-12-26: shared out
		km = lm if line["metre"] else {}  # 2026-12-26: KMZ LM Path only for the route (metre) line
		left = flt(line["qty"]) - sum(typed.values()) - sum(km.get(n, 0) for n in auto)
		if left < -0.001:
			frappe.throw(_("PO line {0}: the nodes' metres add up to more than the PO quantity {1}.").format(line_no, line["qty"]))
		share = left / len(auto) if auto else 0
		qty = {**typed, **{n: km.get(n, 0) + share for n in auto}}
		qty = {n: flt(v, 2) for n, v in qty.items()}
		if auto:  # 2026-12-26: rounding left on the last shared node, so the sites add up to the PO
			qty[auto[-1]] = flt(flt(line["qty"]) - sum(v for n, v in qty.items() if n != auto[-1]), 2)
		for node, value in qty.items():
			by_node[node].append(cut(line_no, value, node))
	for line_no, line in base.items():  # 2026-12-26: lines naming no node - whole, on the picked site
		if line_no not in named:
			by_node[extra_node].append({**site_line(None, data["po_type"], line), "node_id": extra_node})
	need_by = [line["need_by"] for line in data["lines"] if line.get("need_by")]
	work_type = get_setting("bb_work_type")
	created, existing = [], []
	for node in nodes:
		if find_site(node):
			existing.append(node)
			continue
		site = frappe.get_doc({
			"doctype": "UG Site",
			"po_copy": file_url,
			"po_number": data["po_no"],
			"po_rev_no": data.get("rev_no"),
			"po_rev_date": data.get("rev_date"),
			"po_receipt_date": po_receipt_date or today(),
			"po_start_date": data.get("po_date"),
			"po_end_date": None,  # 2026-12-30: user - PO End Date left blank (typed by hand)
			"nfa_no": data.get("internal_ref"),
			"node_id": node,
			"cwip_id": next((line["cwip_id"] for line in data["lines"] if line.get("cwip_id")), None),
			"work_type": work_type,
			"district": district,
			"ibd_included": int(any(l.get("scope") == "IBD" for l in by_node[node])),  # 2026-12-26: as for LM sites
			"po_lines": by_node[node],
		}).insert()
		created.append({"name": site.name, "node_id": node})
	return {"po_number": data["po_no"], "created": created, "existing": existing}


@frappe.whitelist()
def create_job_site(site, metres=None, node_id=None):
	"""2026-12-30: user - "sometimes they get the job of a node from the middle (Job ID 7 in the drawing): an option on the
	site - create new site with the same PO, same KMZ and the same Node ID". A new UG Site for that job: PO, KMZ, Node ID,
	Work Type and Route copied, Extra Job of Site = this site, its own Job ID and everything else. Metres typed are taken
	out of this site's first metre (T&D) PO line, with their money, so the PO still adds up; none typed - no PO line."""
	src = frappe.get_doc("UG Site", site)
	src.check_permission("write")
	frappe.has_permission("UG Site", "create", throw=True)
	metres = flt(metres)
	lines = []
	if metres:
		line = next((l for l in src.po_lines if not l.superseded and flt(l.civil_length) and l.scope != "Mobilization"), None)
		if not line:
			frappe.throw(_("Site {0} has no T&D (metre) PO line to take the metres from.").format(src.name))
		if metres >= flt(line.qty):
			frappe.throw(_("Only {0} m on PO line {1} of this site - type fewer metres.").format(flt(line.qty), line.line_item))
		part = metres / flt(line.qty)
		new = {k: line.get(k) for k in ("airtel_po", "po_type", "line_item", "item_code", "description", "scope", "uom", "rate",
		                                "need_by", "sac", "gbpa_no", "cwip_id")}  # 2026-12-30: the same PO line
		money = {f: flt(line.get(f)) for f in ("tax_amount", "line_total", "cgst", "sgst", "igst")}  # 2026-12-30: shared by metres
		new.update({f: flt(v * part, 2) for f, v in money.items()})
		new.update({"qty": metres, "civil_length": metres, "optical_length": metres if flt(line.optical_length) else 0,
		            "node_id": node_id or src.node_id})
		left = flt(line.qty) - metres  # 2026-12-30: what stays on this site
		line.update({f: flt(v - new[f], 2) for f, v in money.items()})
		line.update({"qty": left, "civil_length": left, "optical_length": left if flt(line.optical_length) else 0})
		lines.append(new)
	doc = frappe.get_doc({
		"doctype": "UG Site",
		"parent_site": src.name,
		"node_id": (node_id or "").strip() or src.node_id,
		**{f: src.get(f) for f in ("po_copy", "po_number", "po_rev_no", "po_rev_date", "po_start_date", "po_end_date", "nfa_no",
		                           "work_type", "district", "airtel_spoc", "route", "kmz_file", "kmz_received", "kmz_received_date",
		                           "old_site", "cwip_id") if src.meta.get_field(f)},  # 2026-12-30: same PO and KMZ
		"po_receipt_date": src.po_receipt_date or today(),
		"po_lines": lines,
	})
	doc.flags.ignore_mandatory = True
	doc.flags.from_bb_group = True  # 2026-12-30: no KMZ / metre sharing from the new site
	doc.insert()
	if metres:
		src.flags.from_bb_group = True  # 2026-12-30: no KMZ / metre sharing back from this save
		src.save()
	attach_file_copy(src.kmz_file, doc.name) if src.kmz_file else None  # 2026-12-30: the KMZ opens from the new site too
	return {"name": doc.name, "node_id": doc.node_id, "metres": metres}


def bb_group(site):
	"""2026-12-26: the BB sites of the site's PO (same PO number and BB work type), the site itself included."""
	if not site.po_number:
		return [site.name] if site.name else []
	names = frappe.get_all("UG Site", filters={"po_number": site.po_number, "work_type": site.work_type,
	                       "parent_site": ["is", "not set"]}, pluck="name", order_by="creation asc")  # 2026-12-30: not extra jobs
	return names if site.name in names else names + [site.name]  # 2026-12-26: a new site counts itself


def bb_route_parts(kmz_file):
	"""2026-12-26: route_parts of a KMZ file ({nodes, route_length, points}), None when it cannot be read as a route."""
	from underground.kmz_reader import route_parts

	if not kmz_file:
		return None
	try:
		file_doc = frappe.get_doc("File", {"file_url": kmz_file})
		return route_parts(file_doc.get_content(), file_doc.file_name or kmz_file)
	except Exception:
		frappe.clear_last_message()
		return None


def attach_file_copy(file_url, site):
	"""2026-12-26: the shared KMZ also listed on (and readable from) another BB site - a File record pointing to it."""
	if frappe.db.exists("File", {"file_url": file_url, "attached_to_doctype": "UG Site", "attached_to_name": site}):
		return
	src = frappe.db.get_value("File", {"file_url": file_url}, ["file_name", "is_private"], as_dict=True) or {}
	frappe.get_doc({"doctype": "File", "file_url": file_url, "file_name": src.get("file_name"), "is_private": src.get("is_private", 1),
	                "attached_to_doctype": "UG Site", "attached_to_name": site}).insert(ignore_permissions=True)


def bb_share_metres(site):
	"""2026-12-26: user's choice - "KMZ + pop-up": once the KMZ is on the BB sites, each site's metre PO line = its node's
	LM Path + an equal share of the rest of the PO line, so the sites still add up to the PO. Not after a revised PO;
	not when the LM Paths alone are more than the PO (length extension)."""
	parts = bb_route_parts(site.kmz_file)
	if not parts or not parts["nodes"]:
		return
	docs = [site if name == site.name else frappe.get_doc("UG Site", name) for name in bb_group(site)]
	if any(cint(d.revised_po_count) for d in docs):
		return  # 2026-12-26: a revised PO decides the lines
	groups = {}
	for d in docs:  # 2026-12-26: each metre PO line, across the sites
		for line in d.po_lines:
			if not line.superseded and flt(line.civil_length) and line.scope != "Mobilization":
				groups.setdefault(line.line_item, []).append((d, line))
	changed = set()
	for line_item, rows in groups.items():
		total = sum(flt(line.qty) for d, line in rows)
		lm = {d.name: flt(parts["nodes"].get(d.node_id)) for d, line in rows}
		left = total - sum(lm.values())
		if left < -0.001:
			frappe.msgprint(_("PO line {0}: the LM Paths in the KMZ add up to more than the PO {1} m - PO metres not changed, "
			                  "a length extension is needed.").format(line_item, total), indicator="orange", alert=True)
			continue
		money = {f: sum(flt(line.get(f)) for d, line in rows) for f in ("tax_amount", "line_total", "cgst", "sgst", "igst")}
		share = left / len(rows)
		for i, (d, line) in enumerate(rows):
			qty = flt(lm[d.name] + share, 2) if i < len(rows) - 1 else \
				flt(total - sum(flt(lm[x.name] + share, 2) for x, y in rows[:-1]), 2)  # 2026-12-26: rounding on the last
			if abs(qty - flt(line.qty)) < 0.005:
				continue
			part = qty / total if total else 0
			for f, value in money.items():
				line.set(f, flt(value * part, 2))
			line.update({"qty": qty, "civil_length": qty, "optical_length": qty if flt(line.optical_length) else 0})
			changed.add(d.name)
	for d in docs:
		if d.name in changed and d.name != site.name:
			d.flags.from_bb_group = True
			d.flags.ignore_mandatory = True
			d.save(ignore_permissions=True)
	if site.name in changed:  # 2026-12-26: this site is in on_update - totals (and line amounts) first, then written straight
		site.set_po_totals()
		for line in site.po_lines:
			line.db_update()
		site.db_update()


def bb_mark_rings(site):
	"""2026-12-26: user - "if the tapping point is the same lat long, it is a ring". BB sites of the PO whose KMZ tapping
	points are within UG Settings -> Ring: Same Tapping Point Within (m) of each other are Ring (Ring With: the others);
	the rest Linear."""
	from underground.kmz_reader import haversine

	limit = flt(get_setting("ring_tap_distance_m"))
	rows = frappe.get_all("UG Site", filters={"name": ["in", bb_group(site)]},
	                      fields=["name", "node_id", "kmz_start_latitude", "kmz_start_longitude"])
	taps = [r for r in rows if flt(r.kmz_start_latitude) and flt(r.kmz_start_longitude)]
	for r in rows:
		if r not in taps:
			frappe.db.set_value("UG Site", r.name, {"topology": None, "ring_with": None}, update_modified=False)
			continue
		mates = [o.node_id or o.name for o in taps if o.name != r.name and haversine(
			flt(r.kmz_start_longitude), flt(r.kmz_start_latitude), flt(o.kmz_start_longitude), flt(o.kmz_start_latitude)) <= limit]
		frappe.db.set_value("UG Site", r.name, {"topology": "Ring" if mates else "Linear",
		                                        "ring_with": ", ".join(mates) or None}, update_modified=False)
		if r.name == site.name:
			site.topology, site.ring_with = ("Ring" if mates else "Linear"), (", ".join(mates) or None)


@frappe.whitelist()
def bb_kmz_metres(kmz_file):
	"""2026-12-26: user - "can we recognize meters from the KMZ": each node's LM Path length and the main route length
	from a BB route KMZ, to fill the BB PO pop-up."""
	from underground.kmz_reader import route_parts

	frappe.has_permission("UG Site", "read", throw=True)
	file_doc = frappe.get_doc("File", {"file_url": kmz_file})
	if not frappe.has_permission("File", "read", doc=file_doc):
		frappe.throw(_("Not permitted to read this file."), frappe.PermissionError)
	try:
		return route_parts(file_doc.get_content(), file_doc.file_name or kmz_file)
	except Exception:
		frappe.clear_last_message()
		return {"nodes": {}, "route_length": 0}  # 2026-12-26: unreadable KMZ - metres typed by hand


REVISED_PO_TYPES = ("Revised PO", "Length Amendment", "Rate Revision", "Other")


@frappe.whitelist()
def attach_revised_po(site, file_url, received_on=None, po_type=None, via=None, restart_ageing=None):
	"""A later PO on a running site, which is its main PO from now on:
	- Revised PO: the same PO number with a higher Rev No (Airtel revised the PO itself);
	- Rate Revision: a new PO number with the revised rate, after the survey;
	- Length Amendment: a new PO number with the revised quantity and dates.
	The first PO and its PDF stay. The new PO's lines are added and the earlier ones ticked
	Superseded; its number, Rev No, dates and totals become the site's. Every PO is logged in
	PO History and filed in the PO list."""
	doc = frappe.get_doc("UG Site", site)
	doc.check_permission("write")
	if not doc.has_permlevel_access_to("po_copy", permission_type="write"):
		frappe.throw(_("Only Back Office can attach a PO."), frappe.PermissionError)
	from underground.utils import check_file_type

	check_file_type(file_url, "po_file_types", _("Revised PO"))  # 2026-12-21: PDF / Word only (UG Settings)
	data = read_po_copy(file_url, site=doc.name, node_id=doc.node_id)
	if doc.node_id and data["node_id"] and not same_node(data["node_id"], doc.node_id):
		frappe.throw(_("This PO is for node {0}, but this site is node {1}.").format(data["node_id"], doc.node_id))
	if po_type not in REVISED_PO_TYPES and data["po_type"] == "Mobilization":
		frappe.throw(_("This is a Mobilization PO: attach it in Attach Mobilization PO (PO tab)."))
	number, rev_no = data["po_number"], cint(data["rev_no"])
	if number == doc.po_number:
		if rev_no <= cint(doc.po_rev_no):
			frappe.throw(_("PO {0} Rev {1} is already on this site. A revised PO with the same number has a higher Rev No.").format(
				number, rev_no))
		po_type = "Revised PO"
	elif any(row.po_number == number for row in doc.po_history):
		frappe.throw(_("PO {0} is already on this site (see PO History).").format(number))
	elif po_type not in REVISED_PO_TYPES or po_type == "Revised PO":
		po_type = data["po_type"] if data["po_type"] in REVISED_PO_TYPES else revision_kind(doc, data["po_lines"])
	# 2026-12-24: user - Length Extension PO and Revised PO are different: each has its own button (via = "le" / "revised")
	if via == "le":
		po_type = "Length Amendment"  # 2026-12-24: Attach Length Extension PO - always a length extension
	elif via == "revised" and po_type == "Length Amendment":
		# 2026-12-24: user - a Revised PO comes when nodes of a 2-3 node PO are dropped after the survey: the node left gets
		# its own rate / metres, so a changed quantity on this button is still a Revised PO, never a length extension
		po_type = "Revised PO"
	if po_type == "Rate Revision" and doc.survey_status != "Done":
		frappe.msgprint(_("A rate revision normally comes after the survey; this site's survey is {0}.").format(
			_(doc.survey_status or "Pending")), indicator="orange", alert=True)
	received_on = received_on or today()
	replaces = None if po_type == "Revised PO" else doc.po_number

	if not doc.po_history:
		doc.track_po_revision()
	new_mo = any(is_mobilization_line(line) for line in data["po_lines"])
	incremental = is_incremental(po_type, doc.po_lines, data["po_lines"])
	for line in doc.po_lines:
		if incremental and not is_mobilization_line(line):
			continue  # an LA extension adds its quantity to the job; the earlier lines stay billable
		if new_mo or not is_mobilization_line(line):
			line.superseded = 1
	for row in doc.po_history:
		if not row.replaced_on and row.po_type != "Mobilization":
			row.replaced_on = received_on
	doc.update({
		"po_number": number,
		"po_rev_no": rev_no,
		"po_rev_date": data["rev_date"],
		"po_start_date": data["po_start_date"] or doc.po_start_date,
		"po_end_date": doc.po_end_date,  # 2026-12-30: PO End Date left blank - a revised PO does not fill it
		"cwip_id": doc.cwip_id or data["cwip_id"],
		"revised_po_date": received_on,
	})
	if cint(restart_ageing):  # 2026-12-28: user - "when the PO changes the ageing starts again from Day 0" (pop-up: continue)
		doc.ageing_start_date = received_on  # 2026-12-28: Day 0 = the new PO's received date
	lines = [{**line, "po_type": po_type} for line in data["po_lines"]]
	for line in lines:
		if doc.node_id and doc.cwip_id and line.get("cwip_id") == doc.cwip_id and not line.get("node_id"):
			line["node_id"] = doc.node_id  # 2026-12-26: Quality Patch - the Node ID typed on the site goes on its new lines
		doc.append("po_lines", line)
	doc.log_po(po_type, number, file_url, received_on, lines, rev_no=rev_no, po_date=data["po_start_date"])
	if po_type == "Length Amendment":  # 2026-12-24: kept in the Length Extension PO section, not as a revised PO
		doc.update({"le_po_number": number, "le_po_date": received_on, "le_po_copy": file_url})
		doc.length_extension_required = 1  # 2026-12-24: an LE PO means the extension was needed
	else:
		doc.revised_po_received = 1
		doc.revised_po_copy = file_url
		doc.revised_po_count = cint(doc.revised_po_count) + 1
	if po_type == "Length Amendment":
		doc.length_extension_status = "Approved"
		doc.length_extension_revised_po = number
	elif po_type == "Rate Revision":
		doc.rate_revision_status = "Approved"
	doc.flags.revised_po = frappe._dict(file_url=file_url, po_type=po_type, received_on=received_on, replaces=replaces)
	doc.save()
	if po_type == "Length Amendment":  # 2026-12-24: the civil length the extension brought the site to
		doc.db_set("le_length_m", flt(doc.po_civil_length), update_modified=False)
	# 2026-12-24: LE PO and Revised PO - the T&D scope follows the new PO civil length. Written after the save: the Back
	# Office user who attaches POs cannot write the T&D scope's permission level, so a value set before save() was put
	# back (e2e test run 2); then the rollups (T&D balance) are worked out again
	doc.db_set("td_scope_km", flt(doc.po_civil_length) / 1000, update_modified=False)
	refresh_site(doc.name)
	return {"po_number": number, "rev_no": rev_no, "po_type": po_type, "lines": len(lines), "replaces": replaces,
	        **other_nodes(data["nodes"], doc, number, rev_no)}


def is_incremental(po_type, old_lines, new_lines):
	"""A Length Amendment (LA Extn) PO that carries only the extra length (e.g. 8 m on a 300 m job) adds to the
	job; one that restates the whole length (as much as or more than before) replaces the earlier lines."""
	if po_type != "Length Amendment":
		return False
	old = sum(flt(l.qty) for l in old_lines if not l.superseded and not is_mobilization_line(l))
	new = sum(flt(l.get("qty")) for l in new_lines if not is_mobilization_line(l))
	return bool(old) and new < old


def is_mobilization_line(line):
	return (line.get("scope") or "") == "Mobilization" or (line.get("po_type") or "") == "Mobilization"


def revision_kind(doc, lines):
	"""A new PO number whose text does not say why: more (or less) quantity than the lines it
	replaces is a Length Amendment, the same quantity at other rates a Rate Revision."""
	old = [line for line in doc.po_lines if not line.superseded and line.scope != "Mobilization"]
	new = [line for line in lines if line.get("scope") != "Mobilization"]
	if round(sum(flt(line.get("qty")) for line in new), 2) != round(sum(flt(line.qty) for line in old), 2):
		return "Length Amendment"
	if {flt(line.get("rate")) for line in new} != {flt(line.rate) for line in old}:
		return "Rate Revision"
	return "Other"


def other_nodes(nodes, doc, po_number, rev_no=0):
	"""The other nodes of a bulk PO: their sites still without this PO (or on an earlier Rev of
	it), and nodes with no site."""
	from underground.underground.doctype.airtel_po.airtel_po import find_site

	sites, no_site = [], []
	for node in nodes:
		if same_node(node, site_keys(doc)):  # 2026-12-26: Node ID or CWIP ID
			continue
		other = find_site(node)
		if not other:
			no_site.append(node)
			continue
		number, rev = frappe.db.get_value("UG Site", other, ["po_number", "po_rev_no"])
		if number == po_number:
			if cint(rev) < cint(rev_no):
				sites.append({"name": other, "node_id": node})
		elif not frappe.db.exists("UG PO History", {"parenttype": "UG Site", "parent": other, "po_number": po_number}):
			sites.append({"name": other, "node_id": node})
	# A new Rev that leaves a node out (e.g. 10005567 Rev 1 drops MND4074): that site keeps the
	# earlier Rev, and the team checks whether the node was dropped or truncated.
	dropped = [
		{"name": s.name, "node_id": s.node_id or s.cwip_id}  # 2026-12-26: a Quality Patch site shows its CWIP
		for s in frappe.get_all("UG Site", filters={"po_number": po_number, "name": ("!=", doc.name)},
		                        fields=["name", "node_id", "cwip_id"])
		if rev_no and nodes and not any(same_node(node, site_keys(s)) for node in nodes)
	]
	return {"other_sites": sites, "no_site": no_site, "dropped": dropped}


@frappe.whitelist()
def apply_revised_po(file_url, sites, received_on=None, po_type=None, restart_ageing=None):
	"""One bulk revised PO on the other nodes' sites: each takes its own node's lines. All or none."""
	names = frappe.parse_json(sites)
	for name in names:
		attach_revised_po(name, file_url, received_on, po_type, restart_ageing=restart_ageing)  # 2026-12-28: same ageing restart
	return names



MO_FIELDS = ("mo_po_number", "mo_po_date", "mo_qty", "mo_uom", "mo_rate", "mo_po_amount", "mo_gst", "mo_amount_with_gst")


def site_keys(site):
	"""2026-12-26: what a PO line's node key may match on a site: its Node ID, or its CWIP ID (Quality Patch lines name no
	node). Joined with / like a multi-node Node ID, so same_node takes it as it is."""
	return "/".join(v for v in (site.get("node_id"), site.get("cwip_id")) if v)


def same_node(node_id, site_node_id):
	"""A PO line's node against a site's Node ID, which may list several ('LOK2455/ROM912')."""
	return node_id == site_node_id or node_id in re.split(r"[/,\s]+", site_node_id or "")


def mobilization_values(file_url, node_id=None):
	"""One node's share of a Mobilization PO: number, date, qty, rate and amount without and with GST."""
	from underground.underground.doctype.airtel_po.airtel_po import parse_file, tax

	data = parse_file(file_url)
	nodes = list(dict.fromkeys(line["node_id"] for line in data["lines"] if line.get("node_id")))
	if len(nodes) > 1:
		lines = [line for line in data["lines"] if line.get("node_id") and same_node(line["node_id"], node_id)]
		if not lines:
			frappe.throw(_("This Mobilization PO covers nodes {0}, not this site's node {1}.").format(
				", ".join(nodes), node_id or "?"))
	else:
		if node_id and nodes and not same_node(nodes[0], node_id):
			frappe.throw(_("This Mobilization PO is for node {0}, but this site is node {1}.").format(nodes[0], node_id))
		lines = data["lines"]
	if data["po_type"] != "Mobilization" and not any(line.get("scope") == "Mobilization" for line in lines):
		frappe.msgprint(_("This PDF does not look like a Mobilization PO. Check the values."),
		                indicator="orange", alert=True)
	qty = sum(flt(line.get("qty")) for line in lines)
	basic = sum(flt(line.get("amount")) or flt(line.get("qty")) * flt(line.get("rate")) for line in lines)
	gst = sum(tax(frappe._dict(line)) for line in lines)
	rates = {flt(line.get("rate")) for line in lines}
	return {
		"mo_po_number": data["po_no"],
		"mo_po_date": data.get("po_date"),
		"mo_qty": qty,
		"mo_uom": lines[0].get("uom"),
		"mo_rate": rates.pop() if len(rates) == 1 else (basic / qty if qty else 0),
		"mo_po_amount": basic,
		"mo_gst": gst,
		"mo_amount_with_gst": sum(flt(line.get("line_total")) for line in lines) or basic + gst,
		"nodes": nodes,
		"lines": lines,
	}


@frappe.whitelist()
def read_mobilization_po(file_url, site=None, node_id=None, cwip_id=None):
	"""Values for the form from a Mobilization PO PDF, and the other nodes' sites it covers."""
	from underground.underground.doctype.airtel_po.airtel_po import find_site

	frappe.has_permission("UG Site", "create" if not site else "write", throw=True)
	keys = site_keys({"node_id": node_id, "cwip_id": cwip_id})  # 2026-12-26: a Quality Patch site matches by its CWIP ID
	values = mobilization_values(file_url, keys)
	others = []
	for node in values.pop("nodes"):
		other = find_site(node)
		if other and other != site and not same_node(node, keys) and \
				frappe.db.get_value("UG Site", other, "mo_po_number") != values["mo_po_number"]:
			others.append({"name": other, "node_id": node})
	values.pop("lines")
	return {**values, "other_sites": others}


@frappe.whitelist()
def apply_mobilization_po(file_url, sites):
	"""Attach one bulk Mobilization PO to the other nodes' sites: each takes its own node's lines."""
	done = []
	for name in frappe.parse_json(sites):
		doc = frappe.get_doc("UG Site", name)
		doc.check_permission("write")
		if not doc.has_permlevel_access_to("mo_po_copy", permission_type="write"):
			frappe.throw(_("Only Back Office can attach a PO."), frappe.PermissionError)
		doc.mo_po_copy = file_url
		doc.save()
		done.append(name)
	return done


@frappe.whitelist()
def create_sites_from_po(file_url, po_receipt_date=None, work_type=None, district=None):
	"""A UG Site for each node of a bulk PO that has none yet, each with its own PO lines. The
	sites are made together: if one cannot be made, none is."""
	from underground.underground.doctype.airtel_po.airtel_po import file_name, find_site, is_cwip_key, parse_file, site_line

	frappe.has_permission("UG Site", "create", throw=True)
	data = parse_file(file_url)
	nodes = list(dict.fromkeys(line["node_id"] for line in data["lines"] if line.get("node_id")))
	if not nodes:
		frappe.throw(_("No Node ID found in PO {0}: make its site by hand.").format(data.get("po_no") or file_url))
	created, existing = [], []
	for node_id in nodes:
		if find_site(node_id):
			existing.append(node_id)
			continue
		lines = [line for line in data["lines"] if line.get("node_id") == node_id]
		guessed = guess_work_type(lines, file_name(file_url))
		node_work_type = guessed if guessed and frappe.db.exists("UG Work Type", guessed) else work_type
		if not node_work_type:
			frappe.throw(_("The Work Type of node {0} could not be read from the PO. Set the Work Type on the form first.").format(node_id))
		need_by = [line["need_by"] for line in lines if line.get("need_by")]
		site = frappe.get_doc(
			{
				"doctype": "UG Site",
				"po_copy": file_url,
				"po_number": data["po_no"],
				"po_rev_no": data.get("rev_no"),
				"po_rev_date": data.get("rev_date"),
				"po_receipt_date": po_receipt_date or today(),
				"po_start_date": data.get("po_date"),
				"po_end_date": None,  # 2026-12-30: user - PO End Date left blank (typed by hand)
				"nfa_no": data.get("internal_ref"),
				"node_id": None if is_cwip_key(node_id) else node_id,  # 2026-12-26: a CWIP key is no Node ID
				"cwip_id": next((line["cwip_id"] for line in lines if line.get("cwip_id")), None),
				"work_type": node_work_type,
				"district": district,  # 2026-12-01: its Area Code goes into the Project ID
				"ibd_included": int(node_work_type == "LM" and any(line.get("scope") == "IBD" for line in lines)),
				"po_lines": [site_line(None, data["po_type"], line) for line in lines],
			}
		).insert()
		created.append({"name": site.name, "node_id": node_id})
	return {"po_number": data["po_no"], "created": created, "existing": existing}


def send_assignment_request(site, kind):
	"""Email (with the KMZ attached) and in-app notification asking the assigned Project Manager,
	Supervisor or Vendor to approve the site."""
	from frappe.utils import get_url_to_form

	a = ASSIGNMENTS[kind]
	person = frappe.db.get_value(a["doctype"], site.get(a["field"]),  # 2026-12-14: field names per master
	                             [a["name_field"], f'{a["user_col"]} as user', f'{a["email_col"]} as email'], as_dict=True)
	if not person:
		return
	name = person.get(a["name_field"])
	email = person.email or (person.user and frappe.db.get_value("User", person.user, "email"))
	label = " ".join(filter(None, [site.node_id, site.node_name])) or site.name
	# 2026-12-02: the assigned person sees the site only after accepting it (permission.py), so the request opens the
	# Assignments board on the Underground workspace, where they Approve / Reject
	url = frappe.utils.get_url("/app/underground")
	lat = flt(site.survey_latitude) or flt(site.kmz_latitude)
	lon = flt(site.survey_longitude) or flt(site.kmz_longitude)
	rows = [
		(_("Site"), f"{site.name} ({label})"),
		(_("PO"), site.po_number),
		(_("Work Type"), site.work_type),
		(_("Area"), site.zone),
		(_("Project Manager"), site.project_manager if kind != "Project Manager" else None),
		(_("Location"), f'<a href="https://www.google.com/maps?q={lat},{lon}">{lat:.6f}, {lon:.6f}</a>' if lat and lon else None),
		(_("Tapping Point"), site.kmz_tapping_point),
		(_("KMZ Proposed Route"), f"{flt(site.kmz_route_length):.0f} m" if site.kmz_route_length else None),
		(_("Survey Length"), f"{flt(site.survey_length):.0f} m" if site.survey_length else None),
		(_("PO Civil Length"), f"{flt(site.po_civil_length):.0f} m" if site.po_civil_length else None),
		(_("Assigned"), _("by {0}").format(frappe.utils.get_fullname(frappe.session.user))),
	]
	table = "".join(
		f'<tr><td style="padding:4px 12px 4px 0;color:#666">{k}</td><td style="padding:4px 0"><b>{v}</b></td></tr>'
		for k, v in rows if v
	)
	kmz_note = _("The KMZ is attached.") if site.kmz_file else _("No KMZ is attached to the site yet.")
	subject = _("Approval needed: site {0} assigned to you as {1}").format(label, _(kind))
	message = (
		f"<p>{_('Dear {0},').format(name)}</p>"
		f"<p>{_('This site has been assigned to you as {0}. Please check the route and approve or reject it.').format(_(kind))}</p>"
		f"<table>{table}</table><p>{kmz_note}</p>"
		f'<p><a href="{url}">{_("Open the Assignments board")}</a> '
		f'{_("(Underground workspace) and click Approve or Reject on this site. The site opens for you once you approve it.")}</p>'
	)

	if person.user:
		frappe.get_doc(
			{
				"doctype": "Notification Log",
				"for_user": person.user,
				"type": "Alert",
				"document_type": "UG Site",
				"document_name": site.name,
				"link": "/app/underground",  # 2026-12-02: to the Assignments board (the site is hidden until accepted)
				"subject": subject[:140],
				"email_content": message,
			}
		).insert(ignore_permissions=True)
	if email and cint(get_setting("send_emails")):
		attachments = []
		if site.kmz_file:
			file_doc = frappe.get_doc("File", {"file_url": site.kmz_file})
			attachments.append({"fname": file_doc.file_name, "fcontent": file_doc.get_content()})
		frappe.sendmail(
			recipients=[email],
			subject=subject[:140],
			message=message,
			attachments=attachments,
			reference_doctype="UG Site",
			reference_name=site.name,
		)
	if email or person.user:
		frappe.msgprint(_("Approval request sent to {0} {1}.").format(_(kind), name), alert=True)
	else:
		frappe.msgprint(
			_("{0} {1} has no email or ERP user in {2}: the approval request was not sent.").format(
				_(kind), name, _(a["doctype"])),
			indicator="orange",
		)


def notify_row_applied(doc):
	"""2026-12-12: all of the site's ROW applications attached -> MIS, who then creates the Job ID."""
	from underground.utils import get_role_users
	from underground.vendor_billing import notify

	notify(get_role_users("UG MIS"), _("All ROW applications of site {0} attached: create the Job ID").format(
		doc.node_id or doc.name), doc)


def notify_survey_approval(site):
	"""2026-12-01: the "Approve Survey" roles of UG Settings (2026-12-12: the COO) are asked to approve the survey."""
	from frappe.utils import get_fullname

	from underground.vendor_billing import notify

	label = " ".join(filter(None, [site.node_id, site.node_name])) or site.name
	# 2026-12-01: survey submitted -> MIS (the "Approve Survey" roles of UG Settings), per the process sheet
	from underground.utils import roles_for

	# 2026-12-16: step 1 the site's PM, step 2 the COO (Approve Survey roles)
	if site.survey_approval_status == SURVEY_PM_STEP:
		approvers = [site.pm_user]
	else:
		approvers = frappe.get_all("Has Role", filters={"role": ["in", list(roles_for(SURVEY_APPROVE_KEY) - {"System Manager"})],
		                                                "parenttype": "User"}, pluck="parent", distinct=True)
	notify(approvers, _("Survey of site {0} done by {1}: approve it").format(
		label, get_fullname(site.survey_done_by))[:140], site)


def survey_decider(doc, user=None):
	"""2026-12-16: whose turn it is on a Done survey for this user: "pm" (the site's PM, step 1), "coo" (Approve
	Survey roles, step 2), else None."""
	user = user or frappe.session.user
	if doc.survey_status != "Done":
		return None
	if doc.survey_approval_status == SURVEY_PM_STEP and (user == doc.pm_user or is_super(user)):  # 2026-12-19: + Every Step
		return "pm"
	if doc.survey_approval_status == SURVEY_COO_STEP and can(SURVEY_APPROVE_KEY):
		return "coo"
	return None


def is_site_pm(user=None):
	"""2026-12-16: the user is the Project Manager of at least one site."""
	return bool(frappe.db.exists("UG Site", {"pm_user": user or frappe.session.user}))


def surveys_waiting(fields, user=None):
	"""2026-12-16: the Done surveys waiting for this user - as the site's PM (step 1) or the COO (step 2)."""
	user = user or frappe.session.user
	# 2026-12-16: only a PM of some site has a PM step (others may not even see the survey fields)
	sets = [{"survey_status": "Done", "survey_approval_status": SURVEY_PM_STEP, "pm_user": user}] if is_site_pm(user) else []
	if is_super(user):  # 2026-12-21: user - Every Step roles (Admin) see the PM step of every site too, not only the COO step
		sets = [{"survey_status": "Done", "survey_approval_status": SURVEY_PM_STEP}]
	if can(SURVEY_APPROVE_KEY):
		sets.append({"survey_status": "Done", "survey_approval_status": SURVEY_COO_STEP})
	rows, seen = [], set()
	for filters in sets:
		for r in frappe.get_list("UG Site", filters=filters, fields=list({"name", *fields}), limit_page_length=0):
			if r.name not in seen:
				seen.add(r.name)
				rows.append(r)
	return rows


def set_survey_approval(site, status, reason=None):
	"""2026-12-01: Approve / Reject a survey (desk buttons + mobile app), for the roles in UG Settings "Approve Survey"."""
	doc = frappe.get_doc("UG Site", site)
	doc.check_permission("read")
	# 2026-12-16: PM first, then the COO - only the person whose turn it is decides
	step = survey_decider(doc)
	if not step:
		frappe.throw(_("This survey is not waiting for your approval."), frappe.PermissionError)
	# 2026-12-12: the COO approves surveys (user) but has no write on Survey & SLD - the approver (checked above) saves
	# only the approval, so the save skips the field-level permission check that would undo it
	if doc.survey_status != "Done":
		frappe.throw(_("The survey of this site is not Done yet."))
	# 2026-12-01: a survey section saved permanently (section lock) is not approved / rejected again
	level = cint(doc.meta.get_field("survey_approval_status").permlevel)
	if level in section_list(doc.get("locked_sections")):
		frappe.throw(_("{0} is saved permanently and cannot be changed. Ask the COO to unlock it.").format(
			_(SECTIONS.get(level, ""))), title=_("Section Locked"))
	if status == "Rejected" and not (reason or "").strip():
		frappe.throw(_("Enter the reason for the rejection."))
	# 2026-12-16: the PM's Yes sends it on to the COO; the COO's Yes approves it
	if status == "Approved" and step == "pm":
		status = SURVEY_COO_STEP
	doc.update({"survey_approval_status": status, "survey_approved_by": frappe.session.user,
	            "survey_approved_on": frappe.utils.now_datetime(),
	            "survey_rejection_reason": (reason or "").strip() if status == "Rejected" else None})
	doc.flags.survey_approval_action = True
	doc.flags.ignore_permissions = True  # 2026-12-12: see above
	doc.save()
	from underground.approvals import log_decision  # 2026-12-04

	log_decision("UG Site", doc.name, "Approved" if status == SURVEY_COO_STEP else status,
	             _("Survey (PM)") if step == "pm" else _("Survey (COO)"), reason)  # 2026-12-16: which step
	from underground.vendor_billing import notify

	label = " ".join(filter(None, [doc.node_id, doc.node_name])) or doc.name
	if status == SURVEY_COO_STEP:  # 2026-12-16: PM approved - the COO is asked, the surveyor told
		notify_survey_approval(doc)
		subject = _("Survey of site {0} approved by the PM: waiting for the COO").format(label)
	elif status == "Approved":
		subject = _("Survey of site {0} approved").format(label)
	else:
		subject = _("Survey of site {0} rejected: {1}").format(label, reason)
	notify([doc.survey_done_by], subject[:140], doc)
	return {"survey_approval_status": doc.survey_approval_status}


@frappe.whitelist(methods=["POST"])
def approve_survey(site):
	return set_survey_approval(site, "Approved")


@frappe.whitelist(methods=["POST"])
def reject_survey(site, reason):
	return set_survey_approval(site, "Rejected", reason)


def notify_unassigned(site):
	"""2026-12-04: user's ask - every assignment change is notified: the Project Manager / Supervisor / Vendor taken off
	a site (another person picked, or cleared) is told."""
	from underground.vendor_billing import notify

	before = site.get_doc_before_save()
	if not before:
		return
	label = " ".join(filter(None, [site.node_id, site.node_name])) or site.name
	for kind, a in ASSIGNMENTS.items():
		old_user = before.get(a["user_field"])
		if old_user and site.has_value_changed(a["field"]) and old_user != site.get(a["user_field"]):
			notify([old_user], _("You are no longer the {0} of site {1}").format(_(kind), label)[:140], site)


def notify_vendor_assigned(site):
	"""2026-11-30: the vendor's login gets "<PM> has assigned site <node> to you on <date time>" (bell alert, and a phone
	push through underground.push). Date / time in the system's format."""
	from frappe.utils import format_datetime, get_fullname, now_datetime

	from underground.vendor_billing import notify

	user = frappe.db.get_value("UG Vendor", site.execution_vendor, "user") or site.get("vendor_user")
	if not user:
		return
	label = " ".join(filter(None, [site.node_id, site.node_name])) or site.name
	subject = _("{0} has assigned site {1} to you on {2}").format(
		get_fullname(frappe.session.user), label, format_datetime(now_datetime()))
	notify([user], subject[:140], site)


@frappe.whitelist()
def respond_assignment(site, kind, approve, remarks=None):
	"""The site's Project Manager, Supervisor or Vendor approves (it moves to In Progress) or rejects it with a
	reason. Admin, Back Office and the PM are told either way; on a rejection they assign someone else."""
	doc, a = get_assignment(site, kind)
	p = a["prefix"]
	if doc.get(f"{p}_approval_status") != "Pending":
		frappe.throw(_("There is no pending {0} assignment on this site.").format(_(kind)))
	approve = cint(approve)
	remarks = (remarks or "").strip()
	if not approve and not remarks:
		frappe.throw(_("Give the reason for rejecting."))
	status = "In Progress" if approve else "Rejected"
	doc.db_set({f"{p}_approval_status": status, f"{p}_approved_on": today(), f"{p}_approval_remarks": remarks})
	from underground.approvals import log_decision  # 2026-12-04

	log_decision("UG Site", doc.name, "Approved" if approve else "Rejected", _("{0} Assignment").format(_(kind)), remarks)
	note = _("{0} {1}: {2}.").format(_(kind), doc.get(a["field"]), _("approved, work in progress") if approve else _("rejected"))
	if remarks:
		note += " " + _("Remarks: {0}").format(frappe.utils.escape_html(remarks))
	doc.add_comment("Comment", note)
	label = doc.node_id or doc.name
	if approve:
		notify_assignment_change(doc, kind, _("{0} approved site {1}: in progress").format(_(kind), label), note)
	else:
		# 2026-12-10: the reason in the alert, and a popup for MIS / Admin / COO on screen
		notify_assignment_change(doc, kind, _("{0} {1} rejected site {2}: {3}").format(
			_(kind), doc.get(a["field"]), label, remarks), note, _("assign another {0}").format(_(kind)),
			popup=rejection_popup(doc, kind, _(kind), remarks))
	return status


@frappe.whitelist()
def close_assignment(site, kind, remarks=None):
	"""The Project Manager, Supervisor or Vendor closes their in-progress assignment once their work is done."""
	doc, a = get_assignment(site, kind)
	p = a["prefix"]
	if doc.get(f"{p}_approval_status") != "In Progress":
		frappe.throw(_("Only an In Progress assignment can be closed."))
	remarks = (remarks or "").strip()
	doc.db_set({
		f"{p}_approval_status": "Closed",
		f"{p}_closed_on": today(),
		f"{p}_approval_remarks": remarks or doc.get(f"{p}_approval_remarks"),
	})
	note = _("{0} {1} closed the assignment.").format(_(kind), doc.get(a["field"]))
	if remarks:
		note += " " + _("Remarks: {0}").format(frappe.utils.escape_html(remarks))
	doc.add_comment("Comment", note)
	notify_assignment_change(doc, kind, _("{0} closed site {1}").format(_(kind), doc.node_id or doc.name), note)
	return "Closed"


def get_assignment(site, kind):
	"""The site and its assignment settings, after checking the user may act on it."""
	if kind not in ASSIGNMENTS:
		frappe.throw(_("Unknown assignment {0}.").format(kind))
	a = ASSIGNMENTS[kind]
	doc = frappe.get_doc("UG Site", site)
	# 2026-11-24: UG Admin / System Manager may also act on behalf of the assigned person (noted in the comment)
	on_behalf = {"UG Admin", "System Manager"} & set(frappe.get_roles())
	if frappe.session.user != doc.get(a["user_field"]) and not on_behalf:
		frappe.throw(_("Only the {0} of this site can do this.").format(_(kind)), frappe.PermissionError)
	return doc, a


def notify_assignment_change(doc, kind, subject, note, action=None, skip_assignee=False, popup=None):
	"""Tell the Admins, the Back Office and the site's Project Manager.
	2026-12-10: popup - also shown at once on the screen of whoever of them is online (rejections)."""
	from frappe.utils import get_url_to_form

	from underground.utils import get_role_users

	message = f'<p>{note}</p><p><a href="{get_url_to_form("UG Site", doc.name)}">{_("Open the site")}</a>'
	message += f" {_('and')} {action}.</p>" if action else "</p>"
	recipients = {"Administrator", *get_role_users("UG Admin", "UG MIS"), doc.pm_user}
	# 2026-12-04: the assigned person too (Admin may act on their behalf), and the COO for a PM assignment
	if not skip_assignee:
		recipients.add(doc.get(ASSIGNMENTS[kind]["user_field"]))
	if kind in COO_FIRST:
		recipients.update(get_role_users(COO_ROLE))
	recipients.discard(frappe.session.user)
	send_emails = cint(get_setting("send_emails"))
	for user in filter(None, recipients):
		frappe.get_doc(
			{
				"doctype": "Notification Log",
				"for_user": user,
				"type": "Alert",
				"document_type": "UG Site",
				"document_name": doc.name,
				"subject": subject[:140],
				"email_content": message,
			}
		).insert(ignore_permissions=True)
		email = frappe.db.get_value("User", user, "email")
		if send_emails and email:
			frappe.sendmail(recipients=[email], subject=subject[:140], message=message,
			                reference_doctype="UG Site", reference_name=doc.name)
		if popup:
			frappe.publish_realtime("ug_assignment_rejected", popup, user=user, after_commit=True)


@frappe.whitelist()
def get_assignments():
	"""Rows for the Assignments board: one per Project Manager / Supervisor / Vendor assignment, with the buttons the
	user may press on it.
	2026-12-04: user's report - a PM waiting for the COO showed on nobody's board, so the COO could not approve it
	and the PM was never asked. Now:
	- everyone who sees all sites (COO, Admin, MIS...) sees every assignment, by status (the board's number cards);
	- the COO (or Admin on the COO's behalf, as coo_decide_assignment allows) gets Approve / Reject on "With COO";
	- the assigned person sees their own, except while it is still with the COO, and Accepts / Rejects / Closes it;
	- whoever may edit sites gets "Ask Again" on a rejected one."""
	from underground.utils import sees_all_sites

	user = frappe.session.user
	if not frappe.has_permission("UG Site", "read"):
		return {"rows": [], "see_all": False, "is_coo": False}
	roles = set(frappe.get_roles(user))
	see_all = sees_all_sites(user)
	is_coo = bool({COO_ROLE, "UG Admin", "System Manager"} & roles)
	can_reassign = see_all and frappe.has_permission("UG Site", "write")
	fields = ["name", "node_id", "node_name", "zone", "work_type", "current_stage"]
	for a in ASSIGNMENTS.values():
		p = a["prefix"]
		fields += [a["field"], a["user_field"], f"{p}_approval_status", f"{p}_request_date", f"{p}_approved_on",
		           f"{p}_closed_on", f"{p}_approval_remarks"]
	sites = frappe.get_list("UG Site", fields=fields, limit_page_length=0, order_by="modified desc")
	# 2026-12-02: the user's own assignments too while not yet accepted (the site itself is hidden from them until then),
	# so they can Approve / Reject here
	seen = {s.name for s in sites}
	for a in ASSIGNMENTS.values():
		for own in frappe.get_all("UG Site", filters={a["user_field"]: user}, fields=fields, order_by="modified desc"):
			if own.name not in seen:
				sites.append(own)
				seen.add(own.name)
	rows = []
	for site in sites:
		for kind, a in ASSIGNMENTS.items():
			p = a["prefix"]
			status = site.get(f"{p}_approval_status")
			if a.get("no_approval"):
				continue  # 2026-12-24: vendor not on the Assignments board - nothing to approve
			if not (site.get(a["field"]) and status):
				continue
			mine = site.get(a["user_field"]) == user
			# 2026-12-10: + Not Sent (MIS saved the PM without sending it to the COO): not shown to the PM
			if not (see_all or (mine and status not in ("With COO", "Not Sent"))):
				continue
			actions = []
			if status == "With COO" and kind in COO_FIRST and is_coo:
				actions = ["coo_approve", "coo_reject"]
			elif status == "Pending" and mine:
				actions = ["approve", "reject"]
			elif status == "In Progress" and mine and kind != "Vendor":
				actions = (["request_material"] if kind == "Project Manager" else []) + ["close"]
			elif status in ("Rejected", "Rejected by COO") and can_reassign and not mine:
				actions = ["ask_again"]
			elif status == "Not Sent" and can_reassign:  # 2026-12-10
				actions = ["send_request"]
			rows.append({
				"site": site.name,
				"node_id": site.node_id,
				"node_name": site.node_name,
				"zone": site.zone,
				"work_type": site.work_type,
				"stage": site.current_stage,
				"kind": kind,
				"person": site.get(a["field"]),
				"status": status,
				"assigned_on": site.get(f"{p}_request_date"),
				"approved_on": site.get(f"{p}_approved_on"),
				"closed_on": site.get(f"{p}_closed_on"),
				"remarks": site.get(f"{p}_approval_remarks"),
				"mine": mine,
				# the assigned person opens the site only after accepting it (permission.py)
				"can_open": see_all or status in ("In Progress", "Closed"),
				"actions": actions,
			})
	return {"rows": rows, "see_all": see_all, "is_coo": is_coo}


@frappe.whitelist()
def resend_assignment_request(site, kind):
	"""Send the pending approval request again (Back Office / Admin)."""
	if kind not in ASSIGNMENTS:
		frappe.throw(_("Unknown assignment {0}.").format(kind))
	doc = frappe.get_doc("UG Site", site)
	doc.check_permission("write")
	p = ASSIGNMENTS[kind]["prefix"]
	status = doc.get(f"{p}_approval_status")
	# 2026-12-01: a rejected assignment given back to the same person asks them again (Pending + a new request);
	# another person picked on the site asks that person by itself when the site is saved
	person = doc.get(ASSIGNMENTS[kind]["field"])
	# 2026-12-10: + Not Sent - a PM saved without sending (Send for COO Approval)
	if status in ("Rejected", "Rejected by COO", "Not Sent"):
		if not person:
			frappe.throw(_("Pick the {0} first.").format(_(kind)))
		# a PM goes to the COO again first (the COO sending it approves it at once); a Supervisor straight to the Supervisor
		again = first_request_status(kind)
		doc.db_set({f"{p}_approval_status": again, f"{p}_request_date": today(), f"{p}_approved_on": None,
		            f"{p}_closed_on": None, f"{p}_approval_remarks": None})
		doc.add_comment("Comment", (_("{0} {1}: sent for approval.") if status == "Not Sent"
		                            else _("{0} {1}: approval asked again.")).format(_(kind), person))
		if again == "Pending" and kind in COO_FIRST:
			coo_self_approved(doc, kind)
	elif status not in ("Pending", "With COO"):
		frappe.throw(_("There is no pending {0} approval on this site.").format(_(kind)))
	if doc.get(f"{p}_approval_status") == "With COO":
		notify_coo(doc, kind)
		frappe.msgprint(_("Sent to the COO for approval."), alert=True, indicator="green")
	else:
		send_assignment_request(doc, kind)
	return doc.get(f"{p}_approval_status")


# 2026-12-01: the client's flow - MIS assigns the PM -> the COO approves -> Yes: the PM is asked; No: back to MIS,
# who assigns another PM
COO_FIRST = ("Project Manager",)
COO_ROLE = "UG COO"


def first_request_status(kind, hold=False):
	"""2026-12-10: status of a new (or re-sent) assignment request: a Supervisor is asked at once (Pending); a PM is
	Not Sent when the user chose "Save only", else With COO - or Pending when the COO themself assigns (no point asking
	the COO to approve their own choice; Admin acting for the COO still goes through the COO)."""
	if kind not in COO_FIRST:
		return "Pending"
	if hold:
		return "Not Sent"
	# 2026-12-10: not Administrator (holds every role, so it counted as the COO and skipped the COO in the live test)
	is_coo = COO_ROLE in frappe.get_roles() and frappe.session.user != "Administrator"
	return "Pending" if is_coo else "With COO"


def coo_self_approved(doc, kind):
	"""2026-12-10: the COO assigned the PM - logged as the COO's approval (Approval Inbox timeline / today counts)."""
	from underground.approvals import log_decision

	person = doc.get(ASSIGNMENTS[kind]["field"])
	log_decision("UG Site", doc.name, "Approved", _("PM Allocation"), _("Assigned by the COO"))
	doc.add_comment("Comment", _("{0} {1} assigned by the COO (approved); {1} asked to accept.").format(_(kind), person))


def rejection_popup(doc, kind, by, reason):
	"""2026-12-10: user's ask - a small popup on screen for MIS / Admin / COO when the COO or the PM rejects: who, which
	site, the reason (underground.js shows it; event ug_assignment_rejected)."""
	from frappe.utils import get_fullname

	return {"site": doc.name, "node_id": doc.node_id or doc.name, "node_name": doc.node_name, "kind": kind,
	        "person": doc.get(ASSIGNMENTS[kind]["field"]), "by": by, "by_name": get_fullname(frappe.session.user),
	        "reason": reason}


def notify_coo(doc, kind):
	from underground.utils import get_role_users
	from underground.vendor_billing import notify

	label = doc.node_id or doc.name
	notify(get_role_users(COO_ROLE), _("Site {0}: {1} {2} assigned - waiting for your approval").format(
		label, _(kind), doc.get(ASSIGNMENTS[kind]["field"]))[:140], doc)


@frappe.whitelist(methods=["POST"])
def coo_decide_assignment(site, kind, approve, remarks=None):
	"""2026-12-01: the COO approves the assigned PM (the PM is then asked) or rejects it with a reason (back to MIS)."""
	# UG Admin may decide on the COO's behalf (noted in the history), as for the other assignment steps
	if not ({COO_ROLE, "UG Admin", "System Manager"} & set(frappe.get_roles())):
		frappe.throw(_("Only the COO approves this assignment."), frappe.PermissionError)
	if kind not in COO_FIRST:
		frappe.throw(_("Unknown assignment {0}.").format(kind))
	a = ASSIGNMENTS[kind]
	doc = frappe.get_doc("UG Site", site)
	doc.check_permission("read")
	p = a["prefix"]
	if doc.get(f"{p}_approval_status") != "With COO":
		frappe.throw(_("There is no {0} assignment waiting for the COO on this site.").format(_(kind)))
	approve, remarks = cint(approve), (remarks or "").strip()
	if not approve and not remarks:
		frappe.throw(_("Give the reason for rejecting."))
	person, label = doc.get(a["field"]), doc.node_id or doc.name
	from underground.approvals import log_decision  # 2026-12-04

	log_decision("UG Site", doc.name, "Approved" if approve else "Rejected", _("PM Allocation"), remarks)
	if approve:
		doc.db_set({f"{p}_approval_status": "Pending", f"{p}_request_date": today(), f"{p}_approval_remarks": None})
		doc.add_comment("Comment", _("COO approved {0} {1}; asked {1} to approve.").format(_(kind), person))
		send_assignment_request(doc, kind)
		# 2026-12-04: MIS / Admin are told the COO said yes (the PM is asked by the request above)
		notify_assignment_change(doc, kind, _("COO approved {0} {1} for site {2}").format(_(kind), person, label),
		                         _("COO approved {0} {1}; waiting for {1} to accept.").format(_(kind), person),
		                         skip_assignee=True)
	else:
		doc.db_set({f"{p}_approval_status": "Rejected by COO", f"{p}_approved_on": today(), f"{p}_approval_remarks": remarks})
		note = _("COO rejected {0} {1}. Remarks: {2}").format(_(kind), person, frappe.utils.escape_html(remarks))
		doc.add_comment("Comment", note)
		notify_assignment_change(doc, kind, _("COO rejected {0} {1} for site {2}: {3}").format(_(kind), person, label, remarks),
		                         note, _("assign another {0}").format(_(kind)),
		                         popup=rejection_popup(doc, kind, _("COO"), remarks))  # 2026-12-10
	return doc.get(f"{p}_approval_status")


@frappe.whitelist()
def read_kmz(file_url, site=None, node_id=None):
	"""Values for a new (unsaved) UG Site form from an attached KMZ / KML."""
	frappe.has_permission("UG Site", "create" if not site else "write", throw=True)
	return parse_kmz_file(file_url, node_id)


def parse_kmz_file(file_url, node_id=None, near=None):
	from underground.kmz_reader import parse_kmz

	file_doc = frappe.get_doc("File", {"file_url": file_url})
	file_name = file_doc.file_name or file_url
	if not file_name.lower().endswith((".kmz", ".kml")):
		frappe.throw(_("Attach the KMZ (or KML) file."))
	try:
		data = parse_kmz(file_doc.get_content(), file_name, node_id, near)
	except Exception:
		frappe.log_error(title="UG Site: could not read KMZ")
		frappe.throw(_("Could not read this KMZ. Is it the KMZ from Airtel, opened fine in Google Earth?"))
	if not data["latitude"] and not data["proposed_length"]:
		frappe.throw(_("No site point or route was found in this KMZ. Enter the KMZ details by hand."))
	data["warnings"] = kmz_warnings(data)
	return data


def kmz_warnings(data):
	"""Things in the KMZ worth a second look before the lengths are trusted."""
	warnings = []
	if data["nodes"] and data["node_id"] not in data["nodes"]:
		warnings.append(_("This KMZ shows node {0}, not {1}. Check the file.").format(
			", ".join(data["nodes"]), data["node_id"]))
	elif len(data["nodes"]) > 1:
		warnings.append(_("This KMZ maps {0} nodes; only the route to node {1} was read.").format(
			len(data["nodes"]), data["node_id"]))
	if data["route_count"] > 1:
		warnings.append(_("{0} routes were added together ({1} m). Check they are not alternatives.").format(
			data["route_count"], data["proposed_length"]))
	if data["kmz_type"] == "Single Point":
		warnings.append(_("Single Point KMZ (only the site): attach the Post Survey KMZ after the survey."))
	elif not data["proposed_length"]:
		warnings.append(_("No route is drawn in this KMZ: enter the route length by hand."))
	elif not data["tapping_point"]:
		warnings.append(_("No tapping point was found in this KMZ."))
	return warnings



@frappe.whitelist()
# 2026-12-16: user - the punch point has no FF1 status any more (ff1_status is still taken from old callers, unused)
def add_punch_points(site, lines, pp_category, responsible_party=None, ff1_status=None, pe_name=None, pp_round=None,
                     sub_category=None):  # 2026-12-24: + sub_category (user - "in PP, add sub PP category")
	"""Turn Airtel's notepad list into Punch Point records, one per non-empty line, all in one round
	(Airtel raises punch points in rounds after FF1)."""
	frappe.has_permission("UG Punch Point", "create", throw=True)
	frappe.get_doc("UG Site", site).check_permission("read")
	responsible_party = responsible_party or frappe.db.get_value(
		"PP Category", pp_category, "default_responsible_party"
	)
	created = []
	for line in (lines or "").splitlines():
		issue = re.sub(r"^\s*(?:[-•*]|\d+[.)])\s*", "", line).strip()
		if not issue:
			continue
		pp = frappe.get_doc(
			{
				"doctype": "UG Punch Point",
				"ug_site": site,
				"pp_category": pp_category,
				"sub_category": sub_category or None,  # 2026-12-24: the PP Sub Category picked in the dialog
				"issue_description": issue,
				"responsible_party": responsible_party or "RKBG",
				"pe_name": pe_name,
				"pp_round": cint(pp_round) or None,
			}
		).insert()
		created.append(pp.name)
	return created


# 2026-12-01: sections of the client's role sheet = the UG Site permission levels (ug_site.json)
SECTIONS = {1: "PO & KMZ", 2: "Survey & SLD", 3: "CWIP / VLC / Job ID", 4: "ROW", 5: "Material", 6: "Execution & DPR",
            7: "FF1 / PP / ATC", 8: "Client Billing", 9: "Site Closure"}
# 2026-12-02: what "Save permanently" locks. Level 1 is split: PO and KMZ are locked separately (the user's rule: entering
# the PO asks for the PO only) and the PM / supervisor assignment is never locked (reassignment after a rejection).
# Other parts = their permission level. Keys are stored in locked_sections; ug_site.js has the same split.
LOCK_PARTS = {**SECTIONS, 1: "PO", 10: "KMZ"}
SPLIT_LEVEL, KMZ_PART = 1, 10
KMZ_FIRST_FIELD, ASSIGN_FIRST_FIELD = "kmz_received", "project_manager"  # first field of each part, in form order


def part_level(part):
	return SPLIT_LEVEL if part == KMZ_PART else part


def level_parts(level):
	return [p for p in LOCK_PARTS if part_level(p) == cint(level)]


def part_map(meta):
	"""fieldname -> lock part for the fields of the split level (None = never locked)."""
	out, part = {}, SPLIT_LEVEL
	for df in meta.fields:
		if df.fieldname == KMZ_FIRST_FIELD:
			part = KMZ_PART
		elif df.fieldname == ASSIGN_FIRST_FIELD:
			part = None
		if cint(df.permlevel) == SPLIT_LEVEL:
			out[df.fieldname] = part
	return out


def lock_part(df, parts):
	level = cint(df.permlevel)
	if level == SPLIT_LEVEL:
		return parts.get(df.fieldname, SPLIT_LEVEL)
	return level if level in LOCK_PARTS else None


def locked_levels(doc):
	"""2026-12-02: permission levels fully saved permanently (all their parts) - for the mobile app's sections."""
	locked = section_list(doc.get("locked_sections"))
	return {level for level in SECTIONS if set(level_parts(level)) <= locked}
# 2026-12-01: fields only some roles enter (checked on every save from the form / app), per the role-wise access
# part of the client's sheet: (fields, roles, who)
ADMINS = {"UG Admin", "System Manager"}
FIELD_GUARDS = [
	(("airtel_booking_status", "airtel_order_id", "airtel_booking_date", "airtel_booking_ref", "airtel_bookings"),  # 2026-12-30: + Order ID
	 {"UG Material", "UG MIS", *ADMINS}, "the Material Team or MIS"),
	(("deployment_plan",), {"UG MIS", "UG Project Manager", *ADMINS}, "MIS or the Project Manager"),
	(("coo_instructions", "coo_remarks", "coo_target_date", "escalation_decision"),
	 {"UG COO", "UG Group Director", *ADMINS}, "the COO or a Group Director"),
	(("monitoring_remarks", "pending_actions", "action_owner", "target_closure_date", "follow_up_date", "escalation_remarks"),
	 {"UG Management Representative", *ADMINS}, "the Management Coordinator"),
	(("advisory_remarks",), {"UG Group Advisor", *ADMINS}, "the Group Advisor"),
]
UNLOCK_ROLE = "UG COO"
# 2026-12-02: who may open a section saved permanently - the COO, the ERP admin and MIS (user's rule)
UNLOCK_ROLES = {UNLOCK_ROLE, "UG Admin", "UG MIS"}
NOT_INPUT = ("Section Break", "Column Break", "Tab Break", "HTML", "Button", "Heading", "Fold")
NUMBERS = ("Int", "Float", "Currency", "Percent", "Check", "Rating")
ROW_META = {"name", "owner", "creation", "modified", "modified_by", "idx", "parent", "parentfield", "parenttype", "doctype",
            "docstatus"}


def section_list(value):
	try:
		return {cint(s) for s in (json.loads(value) if value else [])}
	except (TypeError, ValueError):
		return set()


def is_user_edit(doc):
	"""2026-12-02: every save made by a person counts (desk form, app, API v1 / v2, set_value, bulk edit, list bulk Edit,
	Data Import) - so the section locks and the role guards cannot be skipped. Not counted: migrate / patch / install /
	tests, saves the code marks with doc.flags.system_update, and Administrator jobs with no web request
	(scheduler, bench). Rollups from linked records use db_update and never come here."""
	if doc.flags.get("system_update"):
		return False
	if any(frappe.flags.get(f) for f in ("in_migrate", "in_patch", "in_install", "in_fixtures", "in_test", "in_setup_wizard")):
		return False
	user = frappe.session.user if getattr(frappe.local, "session", None) else None
	if not user or user == "Guest":
		return False
	if user == "Administrator" and getattr(frappe.local, "request", None) is None:
		return False
	return True


def plain(value, fieldtype=None):
	if fieldtype in NUMBERS:
		return round(flt(value), 6)
	if value in (None, ""):
		return ""
	return str(value)[:19] if fieldtype in ("Datetime",) else str(value).strip()


def field_changed(doc, before, fieldname):
	df = doc.meta.get_field(fieldname)
	if df and df.fieldtype in ("Table", "Table MultiSelect"):
		return table_rows(doc.get(fieldname)) != table_rows(before.get(fieldname) if before else [])
	return plain(doc.get(fieldname), df and df.fieldtype) != plain(before.get(fieldname) if before else None, df and df.fieldtype)


def table_rows(rows):
	out = []
	for row in rows or []:
		row = row.as_dict() if hasattr(row, "as_dict") else dict(row)
		out.append(sorted((k, plain(v)) for k, v in row.items() if k not in ROW_META and not k.startswith("_")))
	return out


# 2026-12-10: tables a locked section still takes new rows in (final photos come after the release is saved permanently)
APPEND_ONLY_TABLES = ("final_photos",)


def changed_sections(doc, before):
	"""Lock parts whose fields the user changed in this save (2026-12-02: parts, PO / KMZ split)."""
	out, parts = set(), part_map(doc.meta)
	for df in doc.meta.fields:
		level = lock_part(df, parts)
		if level is None or df.fieldtype in NOT_INPUT or df.read_only or df.hidden:
			continue
		if df.fieldtype in ("Table", "Table MultiSelect"):
			rows, old_rows = doc.get(df.fieldname) or [], (before.get(df.fieldname) if before else []) or []
			# 2026-12-10: new final photos may be added to a locked Execution section (only the saved ones are locked)
			if df.fieldname in APPEND_ONLY_TABLES:
				old_names = {r.name for r in old_rows}
				rows = [r for r in rows if r.name in old_names]
			if table_rows(rows) != table_rows(old_rows):
				out.add(level)
		elif plain(doc.get(df.fieldname), df.fieldtype) != plain(before.get(df.fieldname) if before else None, df.fieldtype):
			out.add(level)
	return out


def can_unlock():
	"""2026-12-02: may this user open a locked section (the desk button and the mobile app use this)."""
	return bool(UNLOCK_ROLES & set(frappe.get_roles())) or frappe.session.user == "Administrator"


@frappe.whitelist(methods=["POST"])
def unlock_section(site, section, reason):
	"""2026-12-01: only the COO opens a section saved permanently, with the reason (kept in the site's history)."""
	# 2026-12-02: the ERP admin (UG Admin) may unlock too, as the COO's stand-in
	# 2026-12-02: and MIS (UNLOCK_ROLES)
	if not can_unlock():
		frappe.throw(_("Only the COO, the ERP admin or MIS can unlock a section."), frappe.PermissionError)
	if not (reason or "").strip():
		frappe.throw(_("Give the reason for unlocking."))
	section = cint(section)
	locked = section_list(frappe.db.get_value("UG Site", site, "locked_sections"))
	if section not in locked:
		frappe.throw(_("{0} is not locked.").format(_(LOCK_PARTS.get(section, section))))
	frappe.db.set_value("UG Site", site, "locked_sections", json.dumps(sorted(locked - {section})))
	frappe.get_doc("UG Site", site).add_comment(
		"Info", _("{0} unlocked by {1}: {2}").format(_(LOCK_PARTS[section]), frappe.session.user, reason.strip()))
	return sorted(locked - {section})


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def survey_team_users(doctype, txt, searchfield, start, page_len, filters):
	"""2026-12-01: the Survey Assigned To picker - enabled users with the Survey Team role."""
	return frappe.db.sql(
		"""select u.name, u.full_name from `tabUser` u
		join `tabHas Role` r on r.parent = u.name and r.parenttype = 'User' and r.role = 'UG Survey Team'
		where u.enabled = 1 and (u.name like %(txt)s or u.full_name like %(txt)s)
		order by u.full_name limit %(start)s, %(page_len)s""",
		{"txt": f"%{txt}%", "start": cint(start), "page_len": cint(page_len)})


# ---------------------------------------------------------------- 2026-12-01: deployment plan, approved by the COO
DEPLOY_SENDERS = {"UG MIS", "UG Project Manager", "UG Admin", "System Manager"}
DEPLOY_APPROVERS = {"UG COO", "UG Admin", "System Manager"}


@frappe.whitelist(methods=["POST"])
def send_deployment_plan(site):
	if not DEPLOY_SENDERS & set(frappe.get_roles()):
		frappe.throw(_("MIS or the Project Manager sends the deployment plan."), frappe.PermissionError)
	doc = frappe.get_doc("UG Site", site)
	doc.check_permission("read")
	if not doc.get("deployment_plan"):
		frappe.throw(_("Add the plan's activities first."))
	if doc.deployment_plan_status == "Pending COO":
		frappe.throw(_("The plan is already with the COO."))
	doc.db_set({"deployment_plan_status": "Pending COO", "deployment_coo_remarks": None,
	            "deployment_approved_by": None, "deployment_approved_on": None})
	doc.add_comment("Info", _("Deployment plan sent to the COO by {0}.").format(frappe.session.user))
	from underground.utils import get_role_users
	from underground.vendor_billing import notify

	notify(get_role_users("UG COO"), _("Site {0}: deployment plan waits for your approval").format(doc.node_id or doc.name), doc)
	return doc.deployment_plan_status


@frappe.whitelist(methods=["POST"])
def decide_deployment_plan(site, approve, remarks=None):
	if not DEPLOY_APPROVERS & set(frappe.get_roles()):
		frappe.throw(_("Only the COO approves the deployment plan."), frappe.PermissionError)
	doc = frappe.get_doc("UG Site", site)
	doc.check_permission("read")
	if doc.deployment_plan_status != "Pending COO":
		frappe.throw(_("The deployment plan is not waiting for the COO."))
	approve, remarks = cint(approve), (remarks or "").strip()
	if not approve and not remarks:
		frappe.throw(_("Give the reason for rejecting."))
	status = "Approved" if approve else "Rejected"
	from underground.approvals import log_decision  # 2026-12-04

	log_decision("UG Site", doc.name, status, _("Deployment Plan"), remarks)
	doc.db_set({"deployment_plan_status": status, "deployment_coo_remarks": remarks or None,
	            "deployment_approved_by": frappe.session.user, "deployment_approved_on": frappe.utils.now_datetime()})
	doc.add_comment("Info", _("Deployment plan {0} by {1}. {2}").format(_(status).lower(), frappe.session.user, remarks))
	from underground.utils import get_role_users
	from underground.vendor_billing import notify

	notify([doc.pm_user, *get_role_users("UG MIS")], _("Site {0}: deployment plan {1}{2}").format(
		doc.node_id or doc.name, _(status).lower(), f": {remarks}" if remarks else "")[:140], doc)
	return status


@frappe.whitelist(methods=["POST"])
def resubmit_survey(site):
	"""2026-12-02: a rejected survey, corrected, goes back to the approvers (UG Settings "Approve Survey")."""
	doc = frappe.get_doc("UG Site", site)
	doc.check_permission("write")
	# 2026-12-02: only those who may change the survey (level 2 write) resubmit it - otherwise Frappe would quietly
	# keep the old status while the comment / alert still went out
	if not doc.has_permlevel_access_to("survey_approval_status", permission_type="write"):
		frappe.throw(_("Only the survey team, the PM or MIS can resubmit the survey."), frappe.PermissionError)
	if doc.survey_approval_status != "Rejected":
		frappe.throw(_("Only a rejected survey is resubmitted."))
	level = cint(doc.meta.get_field("survey_approval_status").permlevel)
	if level in section_list(doc.get("locked_sections")):
		frappe.throw(_("{0} is saved permanently and cannot be changed. Ask the COO to unlock it.").format(
			_(SECTIONS.get(level, ""))), title=_("Section Locked"))
	doc.db_set({"survey_approval_status": "Pending", "survey_approved_by": None, "survey_approved_on": None,
	            "survey_done_by": frappe.session.user})
	doc.add_comment("Info", _("Survey resubmitted for approval by {0}.").format(frappe.session.user))
	notify_survey_approval(doc)
	return doc.survey_approval_status
