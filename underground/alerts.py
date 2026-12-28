# Last edited: 2026-12-28  (Length Extension Required: bell only - the one on-form warning comes from the site; 2026-12-26: no bells while an Old Site (data entry) is being filled; 2026-12-24: Length Extension Required ticked -> told to attach the LA PO; ROW status of the site changes -> PM; 2026-12-17: Job ID received -> order material from Airtel, also on a new site; 2026-12-16: no 'raised' bell when the material team approves a Material Request; 2026-12-12: ROW Application removed: its 'all applied' alert now comes from the UG Site)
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

from underground.utils import get_role_users, roles_for  # 2026-12-17: roles_for - UG Settings role lists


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
def po_users(doc):
	"""2026-12-24: users whose roles may write the PO part of the site (its permission level), from the role permissions."""
	level = doc.meta.get_field("po_copy").permlevel if doc.meta.get_field("po_copy") else 0
	roles = {p.role for p in frappe.get_all("Custom DocPerm", {"parent": "UG Site", "permlevel": level, "write": 1}, ["role"])}
	if not roles:  # 2026-12-24: no customised permissions - the standard ones
		roles = {p.role for p in frappe.get_all("DocPerm", {"parent": "UG Site", "permlevel": level, "write": 1}, ["role"])}
	roles -= {"System Manager", "Administrator"}
	return get_role_users(*roles) if roles else []


def site_on_update(doc, method=None):
	if doc.get("old_site"):  # 2026-12-26: user - old data typed in now sends no bells
		return
	before = doc.get_doc_before_save()
	label = doc.node_id or doc.name
	# Survey approved -> ROW Team (FF1 ATC); Survey rejected -> PM (the surveyor is told by set_survey_approval)
	if changed_to(doc, "survey_approval_status", "Approved"):
		notify(get_role_users("UG FF1 ATC"), _("Survey of site {0} approved: start the ROW survey and applications").format(label), doc)
	if changed_to(doc, "survey_approval_status", "Rejected"):
		notify([doc.pm_user], _("Survey of site {0} rejected: {1}").format(label, doc.get("survey_rejection_reason") or ""), doc)
	# 2026-12-24: user - the PM hears of everything in ROW: the site's ROW status (permissions received, rejected ...)
	if before and doc.get("row_overall_status") and before.get("row_overall_status") != doc.row_overall_status:
		notify([doc.pm_user], _("ROW of site {0}: {1}").format(label, _(doc.row_overall_status)), doc)
	if before and doc.get("row_required") and before.get("row_required") != doc.row_required:  # 2026-12-24: Yes / No
		notify([doc.pm_user], _("ROW of site {0}: ROW Required set to {1}").format(label, _(doc.row_required)), doc)
	# 2026-12-24: client - Length Extension Required ticked (by hand or by the system) -> attach the LA PO when it comes:
	# the users who may attach a PO (UG Site permission level of the PO) and the site's PM, plus a note on the form
	if changed_to(doc, "length_extension_required", 1) and not doc.get("le_po_number"):
		msg = _("Length extension required on site {0}: attach the LA PO when Airtel sends it (PO tab -> Attach Length "
		        "Extension PO).").format(label)
		notify(po_users(doc) + [doc.pm_user], msg, doc)  # 2026-12-28: bell only - the site form shows one warning itself
	# Survey task assigned -> the Survey Team user picked in "Survey Assigned To"
	if doc.get("survey_assigned_to") and before and before.get("survey_assigned_to") != doc.survey_assigned_to:
		notify([doc.survey_assigned_to], _("Survey of site {0} assigned to you").format(label), doc)
	# Material booked on the Airtel portal (step 07) -> PM
	if changed_to(doc, "airtel_booking_status", "Booked"):
		notify([doc.pm_user], _("Material for site {0} booked on the Airtel portal ({1})").format(
			label, doc.get("airtel_booking_ref") or ""), doc)
	# 2026-12-17: client - Job ID received (also on a new site) -> order the material from Airtel; told to the users of
	# UG Settings "Told to Order Material from Airtel" and the site's PM, unless the material is already booked
	if doc.job_id and not (before and before.job_id) and doc.get("airtel_booking_status") != "Booked":
		notify([*get_role_users(*roles_for("roles_airtel_material_order")), doc.pm_user],  # 2026-12-17: who is told
		       _("Job ID {0} received for site {1}: order the material from Airtel").format(doc.job_id, label), doc)


# ------------------------------------------------------------------ material (ERPNext)
def material_request_on_submit(doc, method=None):
	"""Material request raised -> Stores Team (Material)."""
	# 2026-12-16: an approved request was submitted by the material team itself (material_approval) - no bell to them
	if doc.get("ug_site") and not doc.flags.get("ug_mr_step"):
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
