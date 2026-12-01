# Last edited: 2026-11-28
# Copyright (c) 2026, huda and contributors
"""Nightly job: recalculate ageing (it changes every day without anyone saving) and send the
UG alerts — one digest per person by email plus an in-app notification."""

from collections import defaultdict

import frappe
from frappe.utils import add_days, cint, date_diff, flt, get_url_to_form, getdate, today

from underground.underground.doctype.row_application.row_application import refresh_ageing
from underground.underground.doctype.ug_site.ug_site import refresh_site
from underground.utils import get_role_users, get_setting, get_stage_sla

# Days a Project Manager / Supervisor / Vendor approval may stay pending before the daily reminder.


def daily():
	refresh_open_records()
	frappe.db.commit()
	digest = Digest()
	site_alerts(digest)
	row_alerts(digest)
	punch_point_alerts(digest)
	material_alerts(digest)
	billing_alerts(digest)
	digest.send()
	make_material_requests()


def refresh_open_records():
	for site in frappe.get_all("UG Site", filters={"final_ug_status": "Active"}, pluck="name"):
		refresh_site(site)
	row_names = set(frappe.get_all("ROW Application", filters={"permission_status": ("!=", "Received")}, pluck="name"))
	row_names |= set(
		frappe.get_all("ROW Application", filters={"bg_required": 1, "bg_released_date": ("is", "not set")}, pluck="name")
	)
	for name in row_names:
		refresh_ageing(name)
	for pp in frappe.get_all("UG Punch Point", filters={"status": ("!=", "Closed")}, fields=["name", "date_assigned"]):
		if pp.date_assigned:
			frappe.db.set_value(
				"UG Punch Point", pp.name, "current_ageing", date_diff(today(), pp.date_assigned), update_modified=False
			)


class Digest:
	"""Collects alert lines per recipient (a user, or a plain email for Airtel contacts)."""

	def __init__(self):
		self.items = defaultdict(lambda: defaultdict(list))

	def add(self, recipients, alert, line):
		for recipient in recipients:
			if recipient:
				self.items[recipient][alert].append(line)

	def send(self):
		send_emails = cint(get_setting("send_emails"))
		for recipient, alerts in self.items.items():
			body = "".join(
				f"<h4>{alert} ({len(lines)})</h4><ul>{''.join(f'<li>{line}</li>' for line in lines)}</ul>"
				for alert, lines in alerts.items()
			)
			subject = "UG alerts: " + ", ".join(f"{alert} ({len(lines)})" for alert, lines in alerts.items())
			email = recipient
			if frappe.db.exists("User", recipient):
				email = frappe.db.get_value("User", recipient, "email")
				frappe.get_doc(
					{
						"doctype": "Notification Log",
						"for_user": recipient,
						"type": "Alert",
						"subject": subject[:140],
						"email_content": body,
					}
				).insert(ignore_permissions=True)
			if send_emails and email:
				frappe.sendmail(recipients=[email], subject=subject[:140], message=body)


def site_link(site):
	label = " ".join(filter(None, [site.name, site.node_id]))  # 2026-11-27: Node ID is the name
	return f'<a href="{get_url_to_form("UG Site", site.name)}">{label}</a>'


def site_alerts(digest):
	back_office = get_role_users("UG MIS")
	management = get_role_users("UG Management Representative")
	kmz_due = cint(get_setting("kmz_due_day"))
	feasibility_due = cint(get_setting("feasibility_due_day"))
	cwip_due = cint(get_setting("cwip_due_day"))
	overdue_day = cint(get_setting("site_overdue_day"))
	limit_day = cint(get_setting("site_limit_day"))
	sites = frappe.get_all(
		"UG Site",
		filters={"final_ug_status": "Active", "is_mobilization": 0},
		fields=[
			"name",
			"node_id",
			"node_name",
			"pm_user",
			"supervisor_user",
			"vendor_user",
			"pm_approval_status",
			"pm_request_date",
			"sup_approval_status",
			"sup_request_date",
			"vendor_approval_status",
			"vendor_request_date",
			"airtel_spoc",
			"site_ageing",
			"kmz_overdue",
			"site_feasibility",
			"airtel_works_upload_status",
			"cwip_id",
			"current_stage",
			"stage_overdue",
			"stage_sla_end_day",
			"alert_150_sent",
			"alert_180_sent",
			"length_extension_status",
			"length_extension_request_date",
			"le_last_reminder",
			"rate_revision_status",
			"rate_revision_request_date",
			"rr_last_reminder",
		],
	)
	for site in sites:
		link, ageing = site_link(site), cint(site.site_ageing)
		spoc_email = frappe.db.get_value("Airtel SPOC", site.airtel_spoc, "email") if site.airtel_spoc else None

		for kind, prefix, user in (
			("Project Manager", "pm", site.pm_user),
			("Supervisor", "sup", site.supervisor_user),
			("Vendor", "vendor", site.vendor_user),
		):
			requested = site.get(f"{prefix}_request_date")
			if site.get(f"{prefix}_approval_status") == "Pending" and requested and date_diff(today(), requested) >= cint(get_setting("approval_due_days")):  # 2026-11-28: from UG Settings
				digest.add(
					[user, *back_office],
					f"{kind} approval pending",
					f"{link}: waiting since {requested}",
				)
		if site.kmz_overdue:
			digest.add([*back_office, spoc_email], "KMZ overdue", f"{link}: no KMZ on day {ageing} (due by day {kmz_due})")
		if ageing > feasibility_due and not site.site_feasibility:
			digest.add([site.pm_user], "Feasibility overdue", f"{link}: no feasibility decision on day {ageing}")
		if (
			ageing > feasibility_due
			and site.site_feasibility == "Feasible"
			and site.airtel_works_upload_status in (None, "", "Pending", "Rework")
		):
			digest.add(
				[site.pm_user, *back_office],
				"SLD upload overdue",
				f"{link}: SLD / photos not accepted on Airtel Works by day {ageing}",
			)
		if ageing > cwip_due and not site.cwip_id and site.site_feasibility != "Not Feasible":
			digest.add(back_office, "CWIP missing", f"{link}: no CWIP ID on day {ageing}")
		if site.stage_overdue:
			_end, owner_role = get_stage_sla(site.current_stage)
			owners = get_role_users(owner_role) if owner_role else []
			digest.add(
				[site.pm_user, site.supervisor_user, *owners],
				"Stage overdue",
				f"{link}: {site.current_stage}, day {ageing} (SLA ends day {site.stage_sla_end_day})",
			)
		for day, flag in ((overdue_day, "alert_150_sent"), (limit_day, "alert_180_sent")):
			if ageing >= day and not site.get(flag):
				digest.add([site.pm_user, site.supervisor_user, *management], f"Site past {day} days", f"{link}: day {ageing}")
				frappe.db.set_value("UG Site", site.name, flag, 1, update_modified=False)

		for label, status, date, last in (
			("Length extension", "length_extension_status", "length_extension_request_date", "le_last_reminder"),
			("Rate revision", "rate_revision_status", "rate_revision_request_date", "rr_last_reminder"),
		):
			if site.get(status) == "Requested" and reminder_due(site.get(date), site.get(last)):
				digest.add([spoc_email], f"{label} reply pending", f"{link}: requested on {site.get(date)}")
				digest.add([site.pm_user, site.supervisor_user, *management], f"{label}: no Airtel reply", f"{link}: requested on {site.get(date)}")
				frappe.db.set_value("UG Site", site.name, last, today(), update_modified=False)


def reminder_due(request_date, last_reminder):
	"""First reminder once Airtel has not replied for the set days, then every Monday."""
	if not request_date or date_diff(today(), request_date) < cint(get_setting("airtel_reply_days")):
		return False
	if not last_reminder:
		return True
	return getdate(today()).weekday() == 0 and getdate(last_reminder) < getdate(today())


def row_alerts(digest):
	row_team = get_role_users("UG FF1 ATC")
	accounts = get_role_users("UG Billing Invoicing")
	apps = frappe.get_all(
		"ROW Application",
		filters={"permission_status": ("!=", "Received")},
		fields=["name", "ug_site", "node_id", "row_authority", "authority_type", "row_ageing", "expected_days", "sla_breached",
		        "next_followup_date", "responsible_person", "pm_user"],
	)
	for app in apps:
		link = f'<a href="{get_url_to_form("ROW Application", app.name)}">{app.name}</a> ({app.row_authority or app.authority_type}, {app.node_id or app.ug_site})'
		if app.sla_breached:
			digest.add([*row_team, app.pm_user], "ROW delayed", f"{link}: {app.row_ageing} days (expected {app.expected_days})")
		if app.next_followup_date and getdate(app.next_followup_date) <= getdate(today()):
			digest.add([app.responsible_person], "ROW follow-up due", f"{link}: follow-up date {app.next_followup_date}")

	# Work window from the permission: finish within the portal's execution timeline.
	due = frappe.get_all(
		"ROW Application",
		filters={"work_due_date": ("<=", add_days(today(), 7)), "work_completed_date": ("is", "not set"),
		         "permission_status": "Received"},
		fields=["name", "ug_site", "node_id", "row_authority", "authority_type", "work_due_date", "pm_user"],
	)
	for app in due:
		link = f'<a href="{get_url_to_form("ROW Application", app.name)}">{app.name}</a> ({app.row_authority or app.authority_type}, {app.node_id or app.ug_site})'
		late = getdate(app.work_due_date) < getdate(today())
		digest.add([*row_team, app.pm_user], "ROW work window over" if late else "ROW work window ending",
		           f"{link}: work to finish by {app.work_due_date}")

	# Road restoration is ours ("Restoration by Applicant"): pending a week after the work is done.
	restore = frappe.get_all(
		"ROW Application",
		filters={"restoration_status": "Pending", "work_completed_date": ("<", add_days(today(), -7))},
		fields=["name", "ug_site", "node_id", "row_authority", "authority_type", "work_completed_date", "pm_user"],
	)
	for app in restore:
		link = f'<a href="{get_url_to_form("ROW Application", app.name)}">{app.name}</a> ({app.row_authority or app.authority_type}, {app.node_id or app.ug_site})'
		digest.add([*row_team, app.pm_user], "Restoration pending",
		           f"{link}: ROW work done on {app.work_completed_date}, restoration not done")

	expiring = frappe.get_all(
		"ROW Application",
		filters={"bg_status": ("in", ["Expiring", "Expired"])},
		fields=["name", "row_authority", "bg_no", "bg_end_date", "bg_status"],
	)
	for app in expiring:
		link = f'<a href="{get_url_to_form("ROW Application", app.name)}">{app.name}</a> ({app.row_authority})'
		digest.add([*row_team, *accounts], "BG expiring", f"{link}: BG {app.bg_no or ''} {app.bg_status.lower()} on {app.bg_end_date}")


def punch_point_alerts(digest):
	limit = cint(get_setting("pp_ageing_alert_days"))
	atc = get_role_users("UG FF1 ATC")
	pps = frappe.get_all(
		"UG Punch Point",
		filters={"status": ("!=", "Closed"), "date_assigned": ("<", add_days(today(), -limit))},
		fields=["name", "ug_site", "node_id", "pp_category", "current_ageing"],
	)
	for pp in pps:
		link = f'<a href="{get_url_to_form("UG Punch Point", pp.name)}">{pp.name}</a> ({pp.pp_category}, {pp.node_id or pp.ug_site})'
		digest.add(atc, "Punch point ageing", f"{link}: open {pp.current_ageing} days")


def material_alerts(digest):
	"""Material still at sites whose work is over (past the return days in UG Settings), and
	materials whose warehouse stock is below their Minimum Stock."""
	from underground.inventory import low_stock, movements, return_due

	material = get_role_users("UG Material")
	warehouse = get_role_users("UG Material")
	rows = movements()
	for r in return_due(rows):
		if not r["overdue"]:
			continue
		link = f'<a href="{get_url_to_form("UG Site", r["site"])}">{r["site"]} {r["node_id"] or ""}</a>'
		line = f'{link}: {r["qty"]:g} {r["uom"] or ""} {r["item"]} still at site, {r["days"]} days after completion'
		digest.add(set(material + warehouse + [r["pm_user"], r["vendor_user"]]), "Material to return", line)
	for r in low_stock(rows):
		line = f'{r["item"]}: {r["stock"]:g} {r["uom"] or ""} in warehouses, minimum {r["min_stock"]:g} (short {r["short"]:g})'
		digest.add(set(material + warehouse), "Low stock", line)


def make_material_requests():
	"""Sites that became ready for material without a save (e.g. a stage moved by a linked record)."""
	from underground.underground.doctype.ug_material_request.ug_material_request import auto_material_request

	for site in frappe.get_all("UG Site", filters={"final_ug_status": "Active", "is_mobilization": 0,
	                                               "site_feasibility": "Feasible"}, pluck="name"):
		try:
			auto_material_request(site)
		except Exception:
			frappe.log_error(title=f"Auto material request failed for {site}")
	frappe.db.commit()


def billing_alerts(digest):
	"""The client's billing alerts: certificate received but not invoiced, invoice awaiting approval, approved
	but not on the portal, rejected by Airtel, payment follow-up due, partial payment / deduction to resolve,
	retention due, and sites completed but financially open."""
	billing = get_role_users("UG Billing Invoicing")
	approvers = get_role_users("UG CFO")
	management = get_role_users("UG Management Representative")
	day = getdate(today())

	def inv_link(i):
		return f'<a href="{get_url_to_form("UG Invoice", i.name)}">{i.invoice_no or i.name}</a> (Job {i.job_id or i.ug_site})'

	for c in frappe.get_all("UG Billing Certificate", filters={"invoice": ["is", "not set"]},
	                        fields=["name", "ug_site", "job_id", "certificate_type", "creation"]):
		days = (day - getdate(c.creation)).days
		if days >= 2:
			digest.add(billing, "Certificate received, invoice pending",
			           f'<a href="{get_url_to_form("UG Billing Certificate", c.name)}">{c.certificate_type} {c.name}</a> '
			           f"(Job {c.job_id or c.ug_site}): {days} days")
	fields = ["name", "invoice_no", "job_id", "ug_site", "status", "sent_for_approval_on", "approved_on", "portal_status",
	          "follow_up_date", "outstanding_amount", "retention_balance", "retention_due_date", "payment_status",
	          "penalty_deducted", "other_deduction_total", "rejection_reason"]
	for i in frappe.get_all("UG Invoice", filters={"docstatus": ["<", 2]}, fields=fields):
		# 2026-11-28: "Invoice awaiting approval" alert removed - invoices have no approval step
		if i.status in ("Approved", "E-Invoiced") and i.approved_on and (day - getdate(i.approved_on)).days >= 3:
			digest.add(billing, "Invoice not submitted on the portal", inv_link(i))
		if i.portal_status == "Rejected":
			digest.add(billing + management, "Invoice rejected by Airtel", f"{inv_link(i)}: {i.rejection_reason or ''}")
		due_now = flt(i.outstanding_amount) - flt(i.retention_balance)
		if i.follow_up_date and getdate(i.follow_up_date) <= day and due_now > 1:
			digest.add(billing + management, "Payment follow-up due", f"{inv_link(i)}: {due_now:,.0f} outstanding")
		if i.payment_status == "Partly Paid" and (flt(i.penalty_deducted) or flt(i.other_deduction_total)):
			digest.add(billing, "Partial payment / deduction to resolve", inv_link(i))
		if flt(i.retention_balance) > 0 and i.retention_due_date and getdate(i.retention_due_date) <= day:
			digest.add(billing + management, "Retention payment due", f"{inv_link(i)}: {flt(i.retention_balance):,.0f}")
	for s in frappe.get_all("UG Site", filters={"operational_status": "Completed", "financial_status": "Open", "is_mobilization": 0},
	                        fields=["name", "node_id", "node_name", "outstanding_receivable"]):
		digest.add(management, "Site completed but financially open", f"{site_link(s)}: {flt(s.outstanding_receivable):,.0f} outstanding")
