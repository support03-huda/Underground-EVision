# Last edited: 2026-12-19  (new: starting rules for UG Settings -> Field Checks)
"""2026-12-19: user - "add validations on fields". Starting rules for UG Settings -> Field Checks (Field Formats, Date
Rules, Required Before Next Step); changed on the settings screen afterwards. Each table is filled only when empty."""

import frappe

FORMATS = [  # 2026-12-19: (format, fields, pattern, capitals, example)
	("GSTIN", "gstin, billed_to_gstin, vendor_gstin", r"[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]", 1, "27ABCDE1234F1Z5"),
	("PAN", "pan", r"[A-Z]{5}[0-9]{4}[A-Z]", 1, "ABCDE1234F"),
	("Mobile Number", "mobile_no, contact_no", r"(\+91[\s-]?|0)?[6-9][0-9]{4}\s?[0-9]{5}", 0, "9876543210"),
	("Phone Number", "phone, ug_reco_contact_phone", r"\+?[0-9][0-9\s-]{7,14}", 0, "020-12345678"),
	("Email", "email", r"[^@\s]+@[^@\s]+\.[A-Za-z]{2,}", 0, "name@company.com"),
	("IRN", "irn", r"[0-9a-fA-F]{64}", 0, "64 letters / digits"),
	("Ack No", "ack_no", r"[0-9]{12,20}", 0, "122632735371169"),
	("Vehicle Number", "vehicle_no", r"[A-Z]{2}[\s-]?[0-9]{1,2}[\s-]?[A-Z]{0,3}[\s-]?[0-9]{4}", 1, "MH12AB1234"),
]
NOT_IN_FUTURE = [  # 2026-12-19: dates of work already done (any UG form that has the field)
	"ack_date", "airtel_booking_date", "application_date", "at_clearance_date", "at_offer_acceptance_date", "atc_date",
	"bill_date", "certificate_date", "closed_on", "demand_note_paid_date", "demand_note_received_date", "dispatch_date",
	"dn_sent_to_airtel_date", "execution_release_date", "execution_start_date", "ff1_submission_date", "final_length_date",
	"kmz_received_date", "laid_date", "mrs_approval_date", "mrs_mail_sent_date", "nc_resolved_date", "permission_date",
	"po_receipt_date", "portal_accepted_on", "portal_submitted_on", "progress_date", "raised_on", "receipt_date",
	"received_date", "reco_date", "route_offered_date", "sld_upload_date", "survey_actual_date", "taken_on", "txn_date",
	"vlc_request_date",
]
NOT_BEFORE = [  # 2026-12-19: (form, date, not before)
	("UG Site ROW Authority", "bg_end_date", "bg_start_date"),
	("UG Site ROW Authority", "permission_date", "application_date"),
	("UG Site ROW Authority", "demand_note_paid_date", "demand_note_received_date"),
	("UG Vendor Work Order", "period_to", "period_from"),
	("UG Site", "po_end_date", "po_start_date"),
	("UG Site", "execution_start_date", "execution_release_date"),
	("UG Deployment Activity", "planned_end", "planned_start"),
	("UG Billing Certificate", "at_clearance_date", "at_offer_acceptance_date"),
	("UG PP Round", "closed_on", "raised_on"),
	("UG Punch Point", "nc_resolved_date", "date_assigned"),
	("UG Invoice", "ack_date", "invoice_date"),
]
REQUIRED = [  # 2026-12-19: (form, when field, is, then fill)
	("UG Site", "survey_status", "Done", "survey_actual_date"),
	("UG Site", "kmz_received", "*", "kmz_received_date"),
	("UG Site", "sld_prepared", "*", "sld_upload_date"),
	("UG Site", "vlc_status", "Received", "vlc_code"),
	("UG Site", "job_id_approval_status", "Approved", "job_id"),
	("UG Site", "ff1_submission_status", "Submitted, Accepted", "ff1_submission_date"),
	("UG Site", "atc_status", "Approved", "atc_date"),
	("UG Site ROW Authority", "application_status", "Applied, Reapplied", "application_no, application_date"),
	("UG Site ROW Authority", "demand_note_status", "Received, Sent to Airtel, Paid", "demand_note_no, demand_note_amount, demand_note_received_date"),
	("UG Site ROW Authority", "demand_note_status", "Paid", "demand_note_paid_date, payment_ref_no"),
	("UG Site ROW Authority", "permission_status", "Received", "permission_date"),
	("UG Site ROW Authority", "bg_required", "*", "bg_amount, bg_start_date, bg_end_date"),
	("UG Site ROW Authority", "sd_required", "*", "sd_amount"),
	("UG Punch Point", "status", "Closed", "nc_resolved_date"),
	("UG Invoice", "irn", "*", "ack_no, ack_date"),
]


def execute():
	for dt in ("ug_field_format", "ug_date_rule", "ug_required_rule", "ug_settings"):  # 2026-12-19: new tables + fields
		frappe.reload_doc("underground", "doctype", dt)
	s = frappe.get_single("UG Settings")
	if not s.get("field_formats"):
		for name, fields, pattern, upper, example in FORMATS:
			s.append("field_formats", {"format_name": name, "fieldnames": fields, "pattern": pattern, "upper_case": upper, "example": example})
	if not s.get("date_rules"):
		for field in NOT_IN_FUTURE:
			s.append("date_rules", {"fieldname": field, "rule": "Not in the Future"})
		for doc_type, field, other in NOT_BEFORE:
			if frappe.db.exists("DocType", doc_type):
				s.append("date_rules", {"doc_type": doc_type, "fieldname": field, "rule": "Not Before", "other_fieldname": other})
	if not s.get("required_rules"):
		for doc_type, when, values, fill in REQUIRED:
			if frappe.db.exists("DocType", doc_type):
				s.append("required_rules", {"doc_type": doc_type, "when_field": when, "when_values": values, "required_fields": fill})
	s.flags.ignore_mandatory = True
	s.save(ignore_permissions=True)
