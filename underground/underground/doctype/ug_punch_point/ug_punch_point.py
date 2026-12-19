# Last edited: 2026-12-19  (Every Step roles close any punch point; verified by the PM / FF1 team - roles in UG Settings -> Verify Punch Point; 2026-12-11: Save -> Verify -> Submit: submitted only once verified; 2026-12-04: verify / return logged for the Approval Inbox)
# Copyright (c) 2026, huda and contributors
"""UG Punch Point — one Airtel punch point (a line of the ATC Tracker).

Field punch points are cleared by the PM and execution team with site photos; Airtel, ROW,
mail and document punch points are cleared by the ATC Manager. Evidence is required to close."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import date_diff, today

from underground.underground.doctype.ug_site.ug_site import refresh_site

FIELD_CLOSERS = {"UG Project Manager", "UG Execution Team", "UG FF1 ATC", "UG Admin", "System Manager"}
OTHER_CLOSERS = {"UG FF1 ATC", "UG Admin", "System Manager"}


class UGPunchPoint(Document):
	def validate(self):
		if not self.pp_round:
			latest = frappe.db.sql(
				"select max(pp_round) from `tabUG Punch Point` where ug_site = %s and name != %s",
				(self.ug_site, self.name or ""),
			)
			self.pp_round = (latest and latest[0][0]) or 1
		if self.status == "Closed":
			self.validate_closure()
		else:
			self.nc_resolved_date = None
		# 2026-12-01: a closed punch point waits for verification (2026-12-16: by the PM / FF1 team)
		before = self.get_doc_before_save()
		if self.status == "Closed" and (not before or before.status != "Closed") and not self.flags.verification_action:
			self.update({"verification_status": "Pending Verification", "verified_by": None, "verified_on": None})
		self.set_ageing()

	def validate_closure(self):
		previous = self.get_doc_before_save()
		if previous and previous.status == "Closed":
			return
		closers = FIELD_CLOSERS if self.pp_group == "Field" else OTHER_CLOSERS
		from underground.utils import is_super  # 2026-12-19: Can Approve / Reject Every Step

		if not is_super() and not closers & set(frappe.get_roles()):  # 2026-12-19: Administrator included in is_super
			frappe.throw(
				_("{0} punch points are closed by: {1}.").format(
					self.pp_group or _("This"), ", ".join(sorted(closers - {"System Manager"}))
				),
				frappe.PermissionError,
			)
		if not (self.evidence or self.evidence_photos):
			frappe.throw(_("Attach evidence before closing the punch point."))
		self.nc_resolved_date = self.nc_resolved_date or today()

	def set_ageing(self):
		self.current_ageing = date_diff(self.nc_resolved_date or today(), self.date_assigned) if self.date_assigned else 0

	def on_update(self):
		refresh_site(self.ug_site)
		previous = self.get_doc_before_save()
		if previous and previous.ug_site != self.ug_site:
			refresh_site(previous.ug_site)

	def before_submit(self):
		# 2026-12-11: user's ask - Save, then Verify, then Submit: only a closed punch point the PM / FF1 team verified
		if self.status != "Closed" or self.verification_status != "Verified":
			frappe.throw(_("Submit after the punch point is Closed and Verified by the PM / FF1 team."))

	def on_submit(self):
		refresh_site(self.ug_site)

	def on_cancel(self):
		refresh_site(self.ug_site)

	def after_delete(self):
		refresh_site(self.ug_site)


VERIFY_KEY = "roles_punch_point_verify"  # 2026-12-16: UG Settings -> Verify Punch Point (PM / FF1 team)


@frappe.whitelist(methods=["POST"])
def verify_punch_point(name, ok, remarks=None):
	"""2026-12-01: a cleared punch point is verified, or returned (open again) with remarks - 2026-12-16: by the PM / FF1 team."""
	from frappe.utils import cint, now_datetime

	from underground.utils import can  # 2026-12-16: roles from UG Settings

	if not can(VERIFY_KEY):  # 2026-12-16: PM / FF1 team (UG Settings -> Verify Punch Point)
		frappe.throw(_("The PM / FF1 team verifies punch points."), frappe.PermissionError)
	doc = frappe.get_doc("UG Punch Point", name)
	doc.check_permission("read")
	if doc.status != "Closed" or doc.verification_status != "Pending Verification":
		frappe.throw(_("Only a closed punch point waiting for verification can be verified."))
	ok, remarks = cint(ok), (remarks or "").strip()
	if not ok and not remarks:
		frappe.throw(_("Give the reason for returning it."))
	doc.flags.verification_action = True
	doc.flags.ignore_permissions = True
	doc.update({"verification_status": "Verified" if ok else "Returned", "verified_by": frappe.session.user,
	            "verified_on": now_datetime(), "verification_remarks": remarks or None})
	if not ok:
		doc.status = "Open"
	doc.save()
	from underground.approvals import log_decision  # 2026-12-04: Approval Inbox counts / timeline

	log_decision(doc.doctype, doc.name, "Approved" if ok else "Sent Back", _("Punch Point"), remarks)
	if not ok:
		from underground.vendor_billing import notify

		notify([doc.pm_user, doc.supervisor_user], _("Punch point {0} returned by {2}: {1}").format(doc.name, remarks, frappe.utils.get_fullname())[:140], doc)  # 2026-12-16: who returned it
	return doc.verification_status
