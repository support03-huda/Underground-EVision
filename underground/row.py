# Last edited: 2026-12-15  (ROW rows carry Rate / m and Amount - the budget is made in the ROW tab; new: ROW tracking rules for each authority row of a UG Site - ROW_update.docx part 1)
# Copyright (c) 2026, huda and contributors
"""2026-12-15: the UG Site ROW table, per the client's ROW flow: application (reject -> reapply, earlier ones kept),
demand note (received -> sent to Airtel -> paid), payment, SD / BG, permission, follow-up, and the calculated ROW
ageing (application date to permission date, or today) with its SLA breach flag. The SLA days are the ROW Authority
Type's Expected Days - nothing written here.

`strict` is False for the nightly refresh (ug_site.refresh_site): it only recalculates, it never stops a save."""

import frappe
from frappe import _
from frappe.utils import date_diff, flt, formatdate, getdate, today

DN_ORDER = ["Not Received", "Received", "Sent to Airtel", "Paid"]  # 2026-12-15: demand note statuses, in order


def apply_row_rules(site, rows, strict=True):
	"""2026-12-15: fill / check each ROW row; returns the Airtel-paid total (for the site's ROW Budget & Payments)."""
	before = site.get_doc_before_save() if strict else None
	old_rows = {r.name: r for r in (before.get("row_authorities") if before else [])}
	types = {t.name: t for t in frappe.get_all("ROW Authority Type", fields=["name", "expected_days", "rate_per_m"])}
	sla = {k: t.expected_days for k, t in types.items()}  # 2026-12-15: SLA days per authority type
	for row in rows:
		label = row.row_authority or row.authority_type  # 2026-12-15: names the row in messages
		if not flt(row.rate_per_m) and row.authority_type in types:  # 2026-12-15 (budget in ROW tab): type's rate when empty
			row.rate_per_m = flt(types[row.authority_type].rate_per_m)
		row.row_amount = flt(row.row_length_m) * flt(row.rate_per_m)  # 2026-12-15: projected cost = length x rate
		_application(row, old_rows.get(row.name), label, strict)
		_demand_note(row)
		if strict and row.payment_required and row.demand_note_paid_date and not (row.paid_by and flt(row.payment_amount)):
			frappe.throw(_("ROW {0}: enter who paid (RKBG / Airtel) and the amount paid.").format(label))
		_permission(row, old_rows.get(row.name), label, strict)  # 2026-12-15: old row so only a new Received needs the letter
		# 2026-12-15: ROW Ageing = Permission Date (or today) - Application Date; breach past the type's expected days
		if row.application_date:
			end = row.permission_date if row.permission_status == "Received" and row.permission_date else today()
			row.row_ageing_days = max(0, date_diff(end, row.application_date))
		else:
			row.row_ageing_days = 0
		row.sla_days = sla.get(row.authority_type) or 0
		row.sla_breach = 1 if row.sla_days and row.row_ageing_days > row.sla_days else 0
	return sum(flt(r.payment_amount) for r in rows if r.payment_required and r.paid_by == "Airtel")


def _application(row, old, label, strict):
	"""2026-12-15: an application PDF makes it Applied (dated today when empty); Rejected needs a reason; Rejected ->
	Reapplied keeps the rejected one in Earlier Applications and needs the new application PDF."""
	if row.application_pdf and row.application_status in (None, "", "Not Applied"):
		row.application_status = "Applied"
	if row.application_status in ("Applied", "Reapplied") and not row.application_date:
		row.application_date = today()
	if not strict:
		return
	if row.application_status == "Rejected" and not (row.application_rejection_reason or "").strip():
		frappe.throw(_("ROW {0}: write why the application was rejected.").format(label))
	if old and old.application_status == "Rejected" and row.application_status == "Reapplied":
		if row.application_pdf == old.application_pdf:
			frappe.throw(_("ROW {0}: attach the new application PDF to reapply.").format(label))
		line = _("{0}: application {1} of {2} rejected - {3} ({4})").format(
			formatdate(today()), old.application_no or "-", formatdate(old.application_date) if old.application_date else "-",
			(old.application_rejection_reason or "").strip(), old.application_pdf or "-")
		row.previous_applications = "\n".join(filter(None, [row.previous_applications, line]))  # 2026-12-15: history
		row.application_rejection_reason = None
		if row.application_date == old.application_date:  # 2026-12-15: the new application's date
			row.application_date = today()


def _demand_note(row):
	"""2026-12-15: the demand note status moves forward with what is filled (never back): PDF / date / number ->
	Received, sent to Airtel date -> Sent to Airtel, payment date -> Paid."""
	if row.demand_note_pdf and not row.demand_note_received_date:
		row.demand_note_received_date = today()
	reached = "Not Received"
	if row.demand_note_pdf or row.demand_note_received_date or row.demand_note_no:
		reached = "Received"
	if row.dn_sent_to_airtel_date:
		reached = "Sent to Airtel"
	if row.demand_note_paid_date:
		reached = "Paid"
	current = row.demand_note_status if row.demand_note_status in DN_ORDER else "Not Received"
	row.demand_note_status = max(current, reached, key=DN_ORDER.index)


def _permission(row, old, label, strict):
	"""2026-12-15: a permission letter makes it Received (dated today when empty); setting Received needs the letter
	(older rows already Received without a letter still save)."""
	if row.permission_letter and row.permission_status in (None, "", "Pending"):
		row.permission_status = "Received"
	if row.permission_status == "Received":
		if strict and not row.permission_letter and (not old or old.permission_status != "Received"):
			frappe.throw(_("ROW {0}: attach the permission letter.").format(label))
		row.permission_date = row.permission_date or today()
	row.permission_received = 1 if row.permission_status == "Received" else 0  # 2026-12-15: kept for the gates / reports
