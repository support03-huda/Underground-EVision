# Last edited: 2026-12-01
# Copyright (c) 2026, huda and contributors
"""2026-12-01: the "Trigger -> Notify" list of the client's process sheet (Roles_visibility.docx). Each alert is a bell
notification (and a phone push through underground.push). Alerts made elsewhere are noted, not repeated here:

	PM allocation submitted -> COO ............. ug_site.notify_coo
	PM allocation approved -> assigned PM ...... ug_site.send_assignment_request (after the COO's Yes)
	Survey submitted -> COO .................... ug_site.notify_survey_approval (UG Settings "Approve Survey", 2026-12-12: COO)
	ATOC / ATC received -> Billing / Material .. ug_billing_certificate
"""

import frappe
from frappe import _
from frappe.utils import fmt_money

from underground.utils import get_role_users


def notify(users, subject, doc):
	from underground.vendor_billing import notify as bell

	bell([u for u in users if u and u != frappe.session.user], subject[:140], doc)


def site_label(site):
	if not site:
		return ""
	node = frappe.db.get_value("UG Site", site, "node_id")
	return node or site


def changed_to(doc, field, value):
	before = doc.get_doc_before_save()
	return doc.get(field) == value and (not before or before.get(field) != value)


# ------------------------------------------------------------------ UG Site
def site_on_update(doc, method=None):
	before = doc.get_doc_before_save()
	label = doc.node_id or doc.name
	# Survey approved -> ROW Team (FF1 ATC); Survey rejected -> PM (the surveyor is told by set_survey_approval)
	if changed_to(doc, "survey_approval_status", "Approved"):
		notify(get_role_users("UG FF1 ATC"), _("Survey of site {0} approved: start the ROW survey and applications").format(label), doc)
	if changed_to(doc, "survey_approval_status", "Rejected"):
		notify([doc.pm_user], _("Survey of site {0} rejected: {1}").format(label, doc.get("survey_rejection_reason") or ""), doc)
	# Survey task assigned -> the Survey Team user picked in "Survey Assigned To"
	if doc.get("survey_assigned_to") and before and before.get("survey_assigned_to") != doc.survey_assigned_to:
		notify([doc.survey_assigned_to], _("Survey of site {0} assigned to you").format(label), doc)
	# Material booked on the Airtel portal (step 07) -> PM
	if changed_to(doc, "airtel_booking_status", "Booked"):
		notify([doc.pm_user], _("Material for site {0} booked on the Airtel portal ({1})").format(
			label, doc.get("airtel_booking_ref") or ""), doc)
	# Job ID created -> Material Team / PM
	if doc.job_id and before and not before.job_id:
		notify([*get_role_users("UG Material"), doc.pm_user], _("Job ID {0} created for site {1}: book the material").format(
			doc.job_id, label), doc)


# ------------------------------------------------------------------ ROW Application
ROW_DONE = ("Submitted", "Acknowledged")


def row_done(app):
	return app.get("application_status") in ROW_DONE or app.get("permission_status") == "Received"


def row_on_update(doc, method=None):
	"""ROW applications completed (all of the site's submitted) -> MIS, who then creates the Job ID."""
	before = doc.get_doc_before_save()
	if not doc.ug_site or not row_done(doc) or (before and row_done(before)):
		return
	apps = frappe.get_all("ROW Application", filters={"ug_site": doc.ug_site}, fields=["application_status", "permission_status"])
	if apps and all(row_done(a) for a in apps):
		notify(get_role_users("UG MIS"), _("All ROW applications of site {0} submitted: create the Job ID").format(
			site_label(doc.ug_site)), frappe.get_doc("UG Site", doc.ug_site))


# ------------------------------------------------------------------ material (ERPNext)
def material_request_on_submit(doc, method=None):
	"""Material request raised -> Stores Team (Material)."""
	if doc.get("ug_site"):
		notify(get_role_users("UG Material"), _("Material request {0} raised for site {1}").format(
			doc.name, site_label(doc.ug_site)), doc)


def stock_entry_on_submit(doc, method=None):
	"""Material dispatched (an Outward with a D.C. No) -> the site's PM."""
	if doc.get("ug_site") and doc.get("ug_dc_no"):
		pm = frappe.db.get_value("UG Site", doc.ug_site, "pm_user")
		notify([pm], _("Material dispatched to site {0}: D.C. {1}").format(site_label(doc.ug_site), doc.ug_dc_no), doc)


# ------------------------------------------------------------------ vendor payments
def vendor_payment_after_insert(doc, method=None):
	"""Payment request raised -> the approver (CFO releases it)."""
	notify(get_role_users("UG CFO"), _("Payment request {0} for site {1} ({2}) waits for release").format(
		fmt_money(doc.get("amount"), currency="INR"), site_label(doc.get("site")), doc.get("slab") or ""), doc)


def vendor_payment_on_submit(doc, method=None):
	"""Payment released -> PM / the person who raised it."""
	notify([doc.get("pm_user"), doc.owner], _("Payment {0} for site {1} ({2}) released").format(
		fmt_money(doc.get("amount"), currency="INR"), site_label(doc.get("site")), doc.get("slab") or ""), doc)


# ------------------------------------------------------------------ punch points
def punch_point_after_insert(doc, method=None):
	"""Punch point assigned -> PM / the field team of the site."""
	site = doc.get("ug_site")
	users = frappe.db.get_value("UG Site", site, ["pm_user", "supervisor_user"]) if site else None
	notify(list(users or []), _("Punch point raised on site {0}: {1}").format(
		site_label(site), (doc.get("issue_description") or doc.name)[:80]), doc)


def punch_point_on_update(doc, method=None):
	"""Punch point cleared -> ROW & ATC Team (FF1 ATC)."""
	if changed_to(doc, "status", "Closed"):
		notify(get_role_users("UG FF1 ATC"), _("Punch point {0} of site {1} cleared").format(
			doc.name, site_label(doc.get("ug_site"))), doc)


# ------------------------------------------------------------------ material reconciliation
def material_reco_on_update(doc, method=None):
	"""Material reconciliation completed (approved by Airtel) -> Billing Team."""
	if changed_to(doc, "status", "Approved"):
		notify(get_role_users("UG Billing Invoicing"), _("Material reconciliation of site {0} approved: bill the Material Reco stage").format(
			site_label(doc.get("ug_site"))), doc)
