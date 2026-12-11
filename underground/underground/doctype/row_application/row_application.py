# Last edited: 2026-12-11  (Submit Application after Save: checks the details, then Submitted / Applied)
# Copyright (c) 2026, huda and contributors
"""ROW Application — one record per authority on a site's route (the ROW Tracker).

Steps: application submitted → demand note → payment / SD / BG → permission received or
rejected. A rejected application is reapplied on the same record, not closed."""

import re

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_days, cint, date_diff, flt, getdate, today

from underground.underground.doctype.ug_site.ug_site import refresh_site
from underground.utils import get_setting


class ROWApplication(Document):
	def validate(self):
		# 2026-11-27: portal PDF removed -> the portal details read from it are cleared
		from underground.cleanup import row_application_pdf

		row_application_pdf(self)
		self.read_application_pdf()
		self.validate_authority()
		self.validate_site()
		self.validate_duplicate()
		self.validate_route_length()
		self.track_attempts()
		self.set_calculated()
		self.set_airtel_payment()  # 2026-12-01
		self.validate_permission_letter()  # 2026-12-04

	def validate_permission_letter(self):
		"""2026-12-04: test run 2 - a ROW was marked Permission Received with no permission letter attached. The
		letter is needed when it is marked Received (data imports are left alone)."""
		if (self.permission_status == "Received" and not self.permission_letter and not frappe.flags.in_import
				and self.has_value_changed("permission_status")):
			frappe.throw(_("Attach the Permission Letter before marking the permission Received."))

	def set_airtel_payment(self):
		"""2026-12-01: totals and ageing of the Airtel ROW payment (as in the Airtel ROW payment dashboard): ageing from
		the final DN acceptance (else the mail / ticket date) to the payment (or today while unpaid)."""
		from underground.row_payment import ageing_slab, working_days

		self.total_refundable = flt(self.sd_amount) + flt(self.bg_amount)
		self.total_dn_amount = flt(self.non_refundable_cost) + flt(self.gst_amount) + flt(self.total_refundable)
		start = self.dn_acceptance_date or (self.mail_received_on and getdate(self.mail_received_on))
		paid = self.airtel_payment_status == "Payment Done" and self.payment_date
		end = getdate(self.payment_date) if paid else getdate(today())
		if start and self.airtel_payment_status != "Cancelled":
			self.payment_ageing_days = max(date_diff(end, start), 0)
			self.working_days = working_days(start, end)
			self.ageing_slab = ageing_slab(self.payment_ageing_days)
		else:
			self.payment_ageing_days = self.working_days = 0
			self.ageing_slab = None
		month = self.payment_date if paid else start
		self.payment_month = getdate(month).strftime("%b'%y") if month else None

	def read_application_pdf(self):
		"""A newly attached portal application PDF fills the Portal Application fields."""
		if not self.application_pdf or not self.has_value_changed("application_pdf"):
			return
		# A new form already read it in the browser (and may have been corrected since).
		if self.is_new() and (self.ulb_type or self.duct_length_m):
			return
		if not self.application_pdf.lower().endswith(".pdf"):
			return
		data = read_row_pdf_values(self.application_pdf, self.ug_site)
		if not data.get("values"):
			frappe.msgprint(_("Could not read the portal details from this PDF; fill them in by hand."),
			                indicator="orange", alert=True)
			return
		if flt(self.row_length_km):
			data["values"].pop("row_length_km", None)
		portal_type = data["values"].get("authority_type")
		if self.authority_type and portal_type and portal_type != self.authority_type:
			data["values"].pop("row_authority", None)
			data["notes"].append(_("The portal authority is {0} but this application is for {1}: Authority not changed.").format(
				portal_type, self.authority_type))
		for field in ("row_authority", "authority_type"):
			if self.get(field):
				data["values"].pop(field, None)
		self.update(data["values"])
		self.portal_check = "\n".join(data["notes"]) or None
		frappe.msgprint(
			_("Read the portal application: {0} values filled.").format(len(data["values"]))
			+ ("<br>" + "<br>".join(data["notes"]) if data["notes"] else ""),
			indicator="orange" if data["notes"] else "green",
			alert=not data["notes"],
		)

	def on_update(self):
		self.pull_to_site_row()
		refresh_site(self.ug_site)
		previous = self.get_doc_before_save()
		if previous and previous.ug_site != self.ug_site:
			refresh_site(previous.ug_site)

	def after_delete(self):
		refresh_site(self.ug_site)

	def pull_to_site_row(self):
		"""Office, chainage, length and PDFs back onto the site's ROW table row."""
		row = frappe.db.get_value("UG Site ROW Authority", {"parent": self.ug_site, "row_application": self.name}, "name")
		if not row:
			return
		values = {f: self.get(f) for f in ("row_authority", "chainage", "application_pdf", "demand_note_pdf", "sd_bg_pdf")}
		values["row_length_m"] = flt(self.row_length_km) * 1000
		frappe.db.set_value("UG Site ROW Authority", row, {f: v for f, v in values.items() if v})

	def validate_route_length(self):
		"""All of the site's ROW Applications together cover no more than its route length."""
		route = frappe.db.get_value("UG Site", self.ug_site, ["survey_length", "kmz_route_length", "po_civil_length"],
		                            as_dict=True)
		length = route and (flt(route.survey_length) or flt(route.kmz_route_length) or flt(route.po_civil_length))
		others = frappe.get_all("ROW Application", filters={"ug_site": self.ug_site, "name": ("!=", self.name)},
		                        pluck="row_length_km")
		total = (sum(flt(km) for km in others) + flt(self.row_length_km)) * 1000
		if length and total > length + 0.5:
			frappe.throw(_("The ROW Applications of site {0} cover {1} m, more than its route length {2} m.").format(
				self.ug_site, round(total, 1), round(length, 1)))

	def validate_site(self):
		site = frappe.db.get_value("UG Site", self.ug_site, ["is_mobilization", "row_required"], as_dict=True)
		if site and site.is_mobilization:
			frappe.throw(_("{0} is a Mobilization (MO) site; it has no ROW.").format(self.ug_site))
		if site and site.row_required == "No":
			frappe.throw(_("ROW is marked not required on site {0}.").format(self.ug_site))

	def validate_duplicate(self):
		# One application per authority office; one per type while the office is not chosen yet.
		key = {"row_authority": self.row_authority} if self.row_authority else {
			"authority_type": self.authority_type, "row_authority": ("is", "not set")}
		other = frappe.db.exists("ROW Application", {"ug_site": self.ug_site, **key, "name": ("!=", self.name)})
		if other:
			frappe.throw(
				_("Site {0} already has ROW Application {1} for {2}. Reapply on that record instead.").format(
					self.ug_site, other, self.row_authority or self.authority_type
				)
			)

	def validate_authority(self):
		if self.row_authority and self.authority_type:
			office_type = frappe.db.get_value("ROW Authority", self.row_authority, "authority_type")
			if office_type and office_type != self.authority_type:
				frappe.throw(_("ROW Authority {0} is a {1} office, but the Authority Type is {2}.").format(
					self.row_authority, office_type, self.authority_type), title=_("Authority Mismatch"))

	def track_attempts(self):
		previous = self.get_doc_before_save()
		if previous and previous.permission_status == "Rejected" and self.permission_status == "Reapplied":
			self.attempt_no = cint(self.attempt_no or 1) + 1

	def set_calculated(self):
		ends = [getdate(r.new_end_date) for r in self.bg_renewals if r.new_end_date]
		if ends:
			self.bg_end_date = max(ends)
		end = self.permission_date if self.permission_status == "Received" and self.permission_date else today()
		self.row_ageing = date_diff(end, self.application_date) if self.application_date else 0
		self.sla_breached = int(bool(self.application_date) and self.row_ageing > cint(self.expected_days or get_setting("row_default_sla_days")))  # 2026-11-28: default SLA from UG Settings
		self.sd_status = self.get_sd_status()
		self.bg_status = self.get_bg_status()
		self.row_stage = get_row_stage(self)
		# Work window: the portal's execution timeline counts from the permission.
		days = cint(self.execution_timeline_days)
		self.work_due_date = add_days(self.permission_date, days) if self.permission_date and days else None
		self.set_restoration()
		self.row_cost = get_row_cost(self)
		self.sd_outstanding = (
			0 if self.sd_refund_received_date else flt(self.sd_amount)
		) if self.sd_required and self.sd_deposit_date else 0

	def set_restoration(self):
		if not self.restoration_by and re.search(r"applicant", self.restoration or "", re.I):
			self.restoration_by = "Applicant"
		if self.restoration_by == "Authority":
			self.restoration_status = "Not Required"
		elif self.restoration_by == "Applicant" and not self.restoration_status:
			self.restoration_status = "Pending"
		if self.restoration_status != "Done" and self.sd_refund_applied_date and self.restoration_by == "Applicant" \
				and self.has_value_changed("sd_refund_applied_date"):
			frappe.msgprint(_("SD refund applied, but the restoration is not marked Done."), indicator="orange", alert=True)

	def get_sd_status(self):
		if not self.sd_required:
			return "Not Required"
		if self.sd_refund_received_date:
			return "Refunded"
		if self.sd_refund_applied_date:
			return "Refund Applied"
		return "Deposited" if self.sd_deposit_date else "Pending Deposit"

	def get_bg_status(self):
		if not self.bg_required:
			return "Not Required"
		if self.bg_released_date:
			return "Released"
		if not self.bg_end_date:
			return "Active"
		if getdate(self.bg_end_date) < getdate(today()):
			return "Expired"
		if getdate(self.bg_end_date) <= getdate(add_days(today(), cint(get_setting("bg_expiry_alert_days")))):
			return "Expiring"
		return "Active"


def get_row_stage(app):
	"""Not Applied -> Applied -> Demand Note Received -> DN Paid -> Permission Received (or Rejected)."""
	if app.permission_status == "Received":
		return "Permission Received"
	if app.permission_status == "Rejected":
		return "Rejected"
	if app.demand_note_status == "Paid" or app.payment_date or app.balance_fee_paid_date:
		return "DN Paid"  # 2026-11-24: was "Fee Paid"
	if app.demand_note_status == "Received" or app.demand_note_no or app.demand_note_date:
		return "Demand Note Received"
	if app.application_status in ("Submitted", "Acknowledged") or app.application_date or app.initial_fee_paid_date:
		return "Applied"
	return "Not Applied"


@frappe.whitelist(methods=["POST"])
def submit_application(name):
	"""2026-12-11: user's ask - Save, then Submit. "Submit Application" checks the application details and marks it
	Submitted (Application Date today when blank; ROW Stage -> Applied). The record stays open for the demand note,
	payment, permission and restoration that come later."""
	app = frappe.get_doc("ROW Application", name)
	app.check_permission("write")
	if app.application_status in ("Submitted", "Acknowledged"):
		frappe.throw(_("This application is already {0}.").format(_(app.application_status)))
	missing = [_(app.meta.get_label(f)) for f in ("row_authority", "authority_type", "application_mode", "application_pdf")
	           if not app.get(f)]
	if app.application_mode == "Online" and not app.application_no:
		missing.append(_(app.meta.get_label("application_no")))
	if missing:
		frappe.throw(_("Fill these before submitting:") + "<br>• " + "<br>• ".join(missing), title=_("Application not complete"))
	app.application_status = "Submitted"
	app.application_date = app.application_date or today()
	app.save()
	app.add_comment("Info", _("Application submitted to the authority by {0}.").format(frappe.session.user))
	return app.application_status


def get_row_cost(app):
	"""Fees actually paid: the portal's initial fee, plus the demand note payment or the balance fee
	(the same money when both are entered, so the bigger one counts). SD / BG are refundable: not cost."""
	initial = flt(app.initial_fee) if app.initial_fee_paid_date else 0
	payment = flt(app.payment_amount) if app.payment_date else 0
	balance = flt(app.balance_fee) if app.balance_fee_paid_date else 0
	return initial + max(payment, balance)


def refresh_ageing(name):
	"""Nightly: ageing, SLA flag and BG status change with the date, without anyone saving."""
	doc = frappe.get_doc("ROW Application", name)
	doc.set_calculated()
	doc.db_set(
		{"row_ageing": doc.row_ageing, "sla_breached": doc.sla_breached, "bg_status": doc.bg_status},
		update_modified=False,
	)


def site_route_length(site):
	route = site and frappe.db.get_value("UG Site", site, ["survey_length", "kmz_route_length", "po_civil_length"],
	                                     as_dict=True)
	return route and (flt(route.survey_length) or flt(route.kmz_route_length) or flt(route.po_civil_length))


def read_row_pdf_values(file_url, site=None, create_authority=True):
	"""{values, notes} from a portal ROW application PDF."""
	from underground.row_reader import check, parse_row_text, read_text

	try:
		file_doc = frappe.get_doc("File", {"file_url": file_url})
		file_doc.check_permission("read")
		values = parse_row_text(read_text(file_doc.get_content()))
	except frappe.PermissionError:
		raise
	except Exception:
		frappe.log_error(title="ROW application PDF not read")
		return {"values": {}, "notes": []}
	route = site_route_length(site)
	notes = check(values, route)
	values.update(authority_from_portal(values, create=create_authority))
	# ROW length from the duct, when blank and it fits the site's route
	duct = flt(values.get("duct_length_m"))
	if duct and (not route or duct <= route + 0.5):
		values["row_length_km"] = round(duct / 1000, 3)
	return {"values": values, "notes": notes}


@frappe.whitelist()
def read_row_pdf(file_url, site=None):
	"""For a new (unsaved) ROW Application: the values of the attached portal PDF."""
	frappe.has_permission("ROW Application", "create", throw=True)
	# a preview only: a new ROW Authority is made when the application is saved
	return read_row_pdf_values(file_url, site, create_authority=False)


# Portal ULB Type -> ROW Authority Type
ULB_TYPES = [
	(r"zilla|\bz\.?\s*p\b", "ZP"),
	(r"nagar\s*parishad|nagar\s*panchayat|municipal\s*council", "Nagarparishad"),
	(r"gram|panchayat", "GP"),
	(r"\bpwd\b|public\s*works", "PWD"),
	(r"national\s*highway|\bnhai?\b", "NH"),
	(r"state\s*highway", "SH"),
	(r"\bmidc\b", "MIDC"),
	(r"\bmsrdc\b", "MSRDC"),
	(r"rail", "Railway"),
	(r"forest", "Forest"),
]


def authority_from_portal(values, create=True):
	"""Authority Type from the portal's ULB Type, and the Authority (e.g. "ZP Raigad") from the ULB
	Name: an existing one of that type, else made new."""
	import re

	ulb_type, ulb_name = values.get("ulb_type") or "", (values.get("ulb_name") or "").strip()
	authority_type = next((t for pattern, t in ULB_TYPES if re.search(pattern, ulb_type, re.I)), None)
	if not authority_type and ulb_type:
		authority_type = "Other"
	if not authority_type or not frappe.db.exists("ROW Authority Type", authority_type):
		return {}
	out = {"authority_type": authority_type}
	if not ulb_name:
		return out
	name = frappe.db.get_value("ROW Authority", {"authority_type": authority_type, "authority_name": ["like", f"%{ulb_name}%"]})
	if not name:
		new_name = f"{authority_type} {ulb_name}" if authority_type != "Other" else f"{ulb_type} {ulb_name}"
		name = frappe.db.exists("ROW Authority", new_name)
		if not name and create and frappe.has_permission("ROW Authority", "create"):
			district = values.get("portal_district")
			doc = frappe.get_doc({
				"doctype": "ROW Authority",
				"authority_name": new_name,
				"authority_type": authority_type,
				"district": district if district and frappe.db.exists("UG District", district) else None,
			}).insert()
			name = doc.name
	if name:
		out["row_authority"] = name
	return out


# 2026-11-24: stage "Fee Paid" renamed "DN Paid" (demand note paid)
ROW_STAGES = ["Not Applied", "Applied", "Demand Note Received", "DN Paid", "Permission Received", "Rejected"]


@frappe.whitelist()
def list_summary(filters=None):
	"""Numbers for the dashboard above the ROW Applications list, under the list's own filters."""
	import json

	filters = json.loads(filters) if isinstance(filters, str) else (filters or [])
	apps = frappe.get_list(
		"ROW Application",
		filters=filters,
		fields=["row_stage", "sla_breached", "permission_status", "next_followup_date", "work_due_date",
		        "work_completed_date", "restoration_status", "bg_status", "row_cost", "paid_by", "sd_outstanding"],
		limit_page_length=0,
	)
	day = getdate(today())
	soon = getdate(add_days(day, 15))
	counts = {s: 0 for s in ROW_STAGES}
	for a in apps:
		counts[a.row_stage or "Not Applied"] = counts.get(a.row_stage or "Not Applied", 0) + 1
	waiting = [a for a in apps if a.permission_status != "Received"]
	return {
		"stages": [{"stage": s, "count": counts[s]} for s in ROW_STAGES],
		"breached": sum(1 for a in waiting if a.sla_breached),
		"followup_due": sum(1 for a in waiting if a.next_followup_date and getdate(a.next_followup_date) <= day),
		"window_due": sum(1 for a in apps if a.work_due_date and not a.work_completed_date and getdate(a.work_due_date) <= soon),
		"restoration_pending": sum(1 for a in apps if a.restoration_status == "Pending"),
		"bg_expiring": sum(1 for a in apps if a.bg_status in ("Expiring", "Expired")),
		"cost": sum(flt(a.row_cost) for a in apps),
		"cost_airtel": sum(flt(a.row_cost) for a in apps if a.paid_by == "Airtel"),
		"sd_outstanding": sum(flt(a.sd_outstanding) for a in apps),
	}
