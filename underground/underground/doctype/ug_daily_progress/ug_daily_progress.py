# Last edited: 2026-12-29  (chambers planned (site Route Spec) / so far shown, orange warning when over the plan; 2026-12-16: T&D is worked out by the system from the Start / End photo GPS; 2026-12-11: a replaced / removed photo is kept in Photo History with the PM's remark then)
# Copyright (c) 2026, huda and contributors
"""UG Daily Progress — what the field team finished on one site in one day.

2026-11-28: the PM approves each DPR (UG Settings -> Who Can Do What -> Approve Daily Progress). Only approved
progress counts in the site's T&D / Blowing totals (and so in vendor billing). An approved DPR is locked."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt, getdate, now_datetime, today  # 2026-12-29: + cint

from underground.underground.doctype.ug_site.ug_site import refresh_site
from underground.utils import can

# 2026-11-28: UG Settings -> Who Can Do What key for DPR approval
APPROVE_KEY = "roles_dpr_approve"
# 2026-12-16: the photo captions that mark where the day's trench starts / ends (the app's "Start port" / "End port")
PORT_START, PORT_END = "start", "end"
# 2026-11-28: the numbers a PM approves; a change to these sends a rejected DPR back to Pending
WORK_FIELDS = ("ug_site", "progress_date", "td_km", "cable_blowing_km", "ibd_m", "chambers")


class UGDailyProgress(Document):
	def validate(self):
		site = frappe.db.get_value(
			"UG Site",
			self.ug_site,
			["execution_release_date", "is_mobilization", "ibd_included", "work_type"],
			as_dict=True,
		)
		if not site.execution_release_date:
			frappe.throw(_("Site {0} has not been released for execution yet.").format(self.ug_site))
		# 2026-12-04: test run on live - a DPR dated tomorrow was accepted
		if getdate(self.progress_date) > getdate(today()):
			frappe.throw(_("Progress date cannot be in the future."))
		if getdate(self.progress_date) < getdate(site.execution_release_date):
			frappe.throw(
				_("Progress date is before the site's Execution Release Date ({0}).").format(
					frappe.format(site.execution_release_date, {"fieldtype": "Date"})
				)
			)
		other = frappe.db.exists(
			"UG Daily Progress",
			{"ug_site": self.ug_site, "progress_date": self.progress_date, "name": ("!=", self.name)},
		)
		if other:
			frappe.throw(_("A Daily Progress for this site and date already exists: {0}.").format(other))
		# 2026-11-28: + chambers
		if flt(self.td_km) < 0 or flt(self.cable_blowing_km) < 0 or flt(self.ibd_m) < 0 or flt(self.get("chambers")) < 0:
			frappe.throw(_("Progress cannot be negative."))
		self.show_ibd = int(bool(site.ibd_included) or site.work_type in ("IBD", "FTTB"))
		self.set_td_from_photos()  # 2026-12-16: before the approval check, so a changed T&D is seen there
		self.keep_photo_history()  # 2026-12-11: before the status changes below
		self.check_approval()  # 2026-11-28
		self.check_cable_at_site()  # 2026-12-04
		self.check_chambers()  # 2026-12-29: against the site's Route Spec

	def set_td_from_photos(self):
		"""2026-12-16: user's rule - T&D is counted by the system, not typed: the distance between the GPS of the day's
		Start photo and End photo. Until both have a location it stays as it is (0 on a new DPR)."""
		from underground.kmz_reader import haversine

		def port(key):
			rows = [r for r in self.photos if (r.caption or "").strip().lower().startswith(key)
			        and flt(r.latitude) and flt(r.longitude)]
			return rows[-1] if rows else None

		start, end = port(PORT_START), port(PORT_END)
		if start and end:
			self.td_km = flt(haversine(flt(start.longitude), flt(start.latitude), flt(end.longitude), flt(end.latitude)) / 1000, 3)
		elif self.is_new():
			self.td_km = 0

	def check_cable_at_site(self):
		"""2026-12-04: test run 3 - 880 m of cable blowing was approved while only 649 m of cable had reached the
		site. The blowing so far (approved DPRs + this one) is checked against the cable received at the site; more
		is shown as a warning (cable may also come from outside the ERP), not stopped."""
		if not flt(self.cable_blowing_km):
			return
		from underground.erp_stock import item_groups
		from underground.underground.doctype.ug_material_request.ug_material_request import to_metres

		groups = item_groups()
		uoms = dict(frappe.get_all("UG Material Item", fields=["name", "uom"], as_list=True))
		rows = frappe.get_all("UG Site Material", filters={"parent": self.ug_site, "parenttype": "UG Site"},
		                      fields=["item", "received_qty"])
		cable_m = sum(to_metres(flt(r.received_qty), uoms.get(r.item)) for r in rows if groups.get(r.item) == "Cable")
		if not cable_m:
			return
		done_km = sum(flt(k) for k in frappe.get_all("UG Daily Progress", filters={"ug_site": self.ug_site,
		              "approval_status": "Approved", "name": ("!=", self.name)}, pluck="cable_blowing_km"))
		blown_m = (flt(done_km) + flt(self.cable_blowing_km)) * 1000
		if blown_m > cable_m + 1:
			frappe.msgprint(_("Cable blowing so far is {0} m, but only {1} m of cable has reached the site ({2} m more). "
			                  "Check the material sent to the site.").format(flt(blown_m, 1), flt(cable_m, 1),
			                                                                 flt(blown_m - cable_m, 1)),
			                indicator="orange", title=_("More Cable Than Received"))

	def check_chambers(self):
		"""2026-12-29: user - DPR check against the Route Spec. Chambers planned = the site's No of Chambers (item code
		spacing over the distance); so far = approved DPRs + this one. Over the plan is a warning, not stopped (the
		route may have changed)."""
		planned = cint(frappe.db.get_value("UG Site", self.ug_site, "spec_chambers"))
		done = sum(cint(c) for c in frappe.get_all("UG Daily Progress", filters={"ug_site": self.ug_site,
		           "approval_status": "Approved", "name": ("!=", self.name)}, pluck="chambers"))
		self.chambers_planned = planned
		self.chambers_so_far = done + cint(self.chambers)
		if planned and self.chambers_so_far > planned and cint(self.chambers) and self.has_value_changed("chambers"):
			frappe.msgprint(_("Chambers so far are {0}, but the site needs {1} as per its Route Spec ({2} more). "
			                  "Check the count, or the site's length / item code.").format(
				self.chambers_so_far, planned, self.chambers_so_far - planned),
				indicator="orange", title=_("More Chambers Than Planned"))

	def keep_photo_history(self):
		"""2026-12-11: user's ask - after a reject, the retaken photo replaced the old one and the old one was lost. A
		photo replaced (same row, new photo - the app's retake) or removed goes to Photo History, with when, by whom,
		the DPR's status then and the PM's remark then."""
		before = self.get_doc_before_save()
		if not before:
			return
		now = {r.name: r.photo for r in self.photos}
		kept = {r.photo for r in self.get("photo_history") or []}
		for old in before.photos:
			if not old.photo or now.get(old.name) == old.photo or old.photo in kept or old.photo in now.values():
				continue
			self.append("photo_history", {
				"photo": old.photo, "caption": old.caption, "latitude": old.latitude, "longitude": old.longitude,
				"taken_on": old.taken_on, "replaced_on": now_datetime(), "replaced_by": frappe.session.user,
				"status_then": before.approval_status, "pm_remarks": before.rejection_reason,
			})

	def check_approval(self):
		"""2026-11-28: status changes only through Approve / Reject; an approved DPR is locked; a changed
		rejected DPR goes back to Pending."""
		if self.flags.approval_change:
			return
		before = self.get_doc_before_save()
		if not before:
			self.update({"approval_status": "Pending", "approved_by": None, "approved_on": None, "rejection_reason": None})
			return
		if (self.approval_status or "Pending") != (before.approval_status or "Pending"):
			frappe.throw(_("Use the Approve / Reject buttons."))
		changed = any(
			(str(self.get(f) or "") != str(before.get(f) or "")) if f in ("ug_site", "progress_date")
			else flt(self.get(f)) != flt(before.get(f))
			for f in WORK_FIELDS
		)
		if before.approval_status == "Approved" and changed:
			frappe.throw(_("This Daily Progress is approved and locked."))
		# 2026-12-01: Rejected was final; Needs Correction goes back to the team, and a corrected DPR is Pending again
		# 2026-12-02: user's rule - anything rejected can be corrected and sent again: a save by the team of a Rejected
		# or Needs Correction DPR (numbers, chainage, remarks or photos) makes it Pending, and the PM is told (on_update)
		# 2026-12-02: a PM / admin touching it on the desk (e.g. a remark) does not send it back by itself - only the
		# team's save, or a change of the numbers
		if before.approval_status in ("Needs Correction", "Rejected") and (changed or not can(APPROVE_KEY)):
			self.update({"approval_status": "Pending", "approved_by": None, "approved_on": None})
			self.flags.resubmitted = True

	def after_insert(self):
		# 2026-11-28: the site's PM is told a DPR waits for approval (bell)
		from underground.vendor_billing import notify

		notify([self.pm_user], _("Daily Progress {0} of {1} waits for your approval").format(
			frappe.format(self.progress_date, {"fieldtype": "Date"}), self.node_id or self.ug_site), self)

	def on_update(self):
		# 2026-12-02: a corrected DPR goes back to the PM for approval (bell + phone), with the correction asked
		if self.flags.get("resubmitted"):
			from underground.vendor_billing import notify

			notify([self.pm_user], _("Daily Progress {0} of {1} corrected and sent again for approval (asked: {2})").format(
				frappe.format(self.progress_date, {"fieldtype": "Date"}), self.node_id or self.ug_site,
				self.rejection_reason or "-")[:140], self)
			self.add_comment("Info", _("Corrected and sent again for approval by {0}").format(frappe.session.user))
		refresh_site(self.ug_site)
		previous = self.get_doc_before_save()
		if previous and previous.ug_site != self.ug_site:
			refresh_site(previous.ug_site)

	def after_delete(self):
		refresh_site(self.ug_site)


def set_approval(name, status, reason=None):
	"""2026-11-28: approve / reject one DPR (roles from UG Settings -> Who Can Do What, on sites the user sees)."""
	if not can(APPROVE_KEY):
		frappe.throw(_("You cannot approve Daily Progress."), frappe.PermissionError)
	doc = frappe.get_doc("UG Daily Progress", name)
	doc.check_permission("read")
	if doc.approval_status == status:
		frappe.throw(_("Already {0}.").format(_(status)))
	doc.flags.approval_change = True
	doc.flags.ignore_permissions = True
	doc.update({"approval_status": status, "approved_by": frappe.session.user, "approved_on": now_datetime(),
	            "rejection_reason": reason if status in ("Rejected", "Needs Correction") else None})
	doc.save()
	from underground.approvals import log_decision  # 2026-12-04: Approval Inbox counts / timeline

	log_decision(doc.doctype, doc.name, "Sent Back" if status == "Needs Correction" else status, _("Daily Progress"), reason)
	from underground.vendor_billing import notify

	label = frappe.format(doc.progress_date, {"fieldtype": "Date"})
	if status == "Approved":
		subject = _("Daily Progress {0} of {1} approved").format(label, doc.node_id or doc.ug_site)
	elif status == "Needs Correction":  # 2026-12-01
		subject = _("Daily Progress {0} of {1} needs correction: {2}").format(label, doc.node_id or doc.ug_site, reason)
	else:
		subject = _("Daily Progress {0} of {1} rejected: {2}").format(label, doc.node_id or doc.ug_site, reason)
	# 2026-12-02: also the site's Supervisor (Execution Team), with the PM's remark in the alert
	notify([doc.vendor_user, doc.get("supervisor_user"), doc.owner], subject[:140], doc)
	return doc.approval_status


@frappe.whitelist()
def approve(name):
	"""2026-11-28"""
	return set_approval(name, "Approved")


@frappe.whitelist()
def reject(name, reason=None):
	"""2026-11-28"""
	if not (reason or "").strip():
		frappe.throw(_("Give the reason for rejecting."))
	return set_approval(name, "Rejected", reason.strip())


@frappe.whitelist()
def needs_correction(name, reason=None):
	"""2026-12-01: the PM returns the DPR to the team with remarks; the corrected DPR comes back as Pending."""
	if not (reason or "").strip():
		frappe.throw(_("Give the correction needed."))
	return set_approval(name, "Needs Correction", reason.strip())


@frappe.whitelist(methods=["POST"])
def resubmit(name):
	"""2026-12-02: send a rejected / "needs correction" DPR back to the PM as it is (after the team has checked it)."""
	doc = frappe.get_doc("UG Daily Progress", name)
	doc.check_permission("write")
	if doc.approval_status not in ("Rejected", "Needs Correction"):
		frappe.throw(_("Only a rejected DPR, or one that needs correction, is resubmitted."))
	doc.flags.approval_change = True
	doc.flags.resubmitted = True
	doc.update({"approval_status": "Pending", "approved_by": None, "approved_on": None})
	doc.save()
	return doc.approval_status
