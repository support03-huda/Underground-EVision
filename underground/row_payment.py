# Last edited: 2026-12-01
# Copyright (c) 2026, huda and contributors
"""2026-12-01: Airtel ROW payment tracking - the ageing rules and the import of the Airtel ROW payment sheet
("Evision - Payment dashboard_ROW.xlsx") into ROW Applications.

A sheet row updates the ROW Application with the same ROW No, else the same Ticket + Application No, else the same
Application No. With none, a new ROW Application is made on the UG Site whose Node ID / Job ID / CWIP ID the row
names. Rows with no such site are listed back, not made."""

import io
import re
from datetime import date, datetime, timedelta

import frappe
from frappe import _
from frappe.utils import flt, getdate

SLABS = ((7, "0 to 7 Days"), (10, "8 to 10 Days"), (15, "11 to 15 Days"))


def ageing_slab(days):
	for limit, label in SLABS:
		if days <= limit:
			return label
	return ">15 Days"


def working_days(start, end):
	"""Monday to Saturday between the two dates (the first day not counted)."""
	start, end = getdate(start), getdate(end)
	if end <= start:
		return 0
	return sum(1 for n in range(1, (end - start).days + 1) if (start + timedelta(days=n)).weekday() != 6)


def norm(text):
	return re.sub(r"[^A-Z0-9]+", " ", str(text or "").upper()).strip()


# sheet heading (normalised, start of it) -> ROW Application field
COLUMNS = {
	"TICKET": "ticket_no",
	"ROW NO": "row_no",
	"FINAL DN ACCEPTANCE DATE": "dn_acceptance_date",
	"MAIL RECEIVED DATE TICKET DATE": "mail_received_on",
	"SENT FOR NFA CREATION": "sent_for_nfa_date",
	"NFA APPROVED HOLD REASON": "nfa_status",
	"NFA NUMBER": "nfa_number",
	"ENFA CREATION DATE": "enfa_creation_date",
	"RCM FCM": "cost_model",
	"ROW SPOC TO PROCESS": "row_spoc",
	"MINOR CATEGORY": "minor_category",
	"BUSINESS UNIT": "business_unit",
	"CIRCLE": "circle",
	"CITY": "city",
	"EXECUTION TYPE UG OH": "execution_type",
	"REASON FOR DELAY 2 DAYS": "delay_reason",
	"APPLICATION NUMBER": "application_no",
	"ROW APPLICATION DATE": "application_date",
	"DEMAND NOTE REFERENCE NUMBER": "demand_note_no",
	"DEMAND NOTE DATE": "demand_note_date",
	"SECTION LENGTH MTR": "section_length_m",
	"TOTAL ROUTE MTR": "total_route_m",
	"RATE MTR CURRENT DN UG OH": "rate_per_m",
	"NON REFUNDABLE COST AMOUNT TO PROCESS": "non_refundable_cost",
	"COST CATEGORY 1": "cost_category",
	"BENEFICIARY NAME": "beneficiary_name",
	"MODE OF PAYMENT DD ONLINE URL ONLINE NEFT BHARATKOSH": "airtel_payment_mode",
	"A C NO": "beneficiary_account_no",
	"IFSC CODE": "beneficiary_ifsc",
	"PRINTING LOCATION": "printing_location",
	"SUPPLIER CODE IF TEAM HAVE": "supplier_code",
	"SUPPLIER SITE NAME IF TEAM HAVE": "supplier_site",
	"LOCATOR CODE": "locator_code",
	"BUSINESS NFA NUMBER APPROVED CAF": "business_nfa_no",
	"SECTION NAME FOR ROW AS PER CWIP": "section_name",
	"TOTAL GST AMOUNT": "gst_amount",
	"BG AMOUNT": "bg_amount",
	"SD AMOUNT": "sd_amount",
	"ENTRY IN USER FORM": "user_form_date",
	"SUPPLIER REQUEST NO": "supplier_request_no",
	"TICKET NUMBER IF RAISED": "ticket_remarks",
	"PHD DATE": "phd_date",
	"SEND TO CIRCLE RUSH": "sent_to_circle_rush",
	"RECEIVE FROM CIRCLE RUSH": "received_from_circle_rush",
	"VOUCHER NUMBER": "voucher_no",
	"BAR CODE": "bar_code",
	"INVOICE NO": "airtel_invoice_no",
	"PAYMENT DATE": "payment_date",
	"DOCUMENT NO": "document_no",
	"HOLD DELAY REASON": "hold_delay_reason",
	"FINAL STATUS": "airtel_payment_status",
	"CDH APPROVAL DATE": "cdh_approval_date",
	"CTO APPROVAL DATE": "cto_approval_date",
	"RESTORATION UTR": "restoration_utr",
	"SD REQUEST ID": "sd_request_id",
	"SD INVOICE NO": "sd_invoice_no",
	"SD PAYMANT DATE": "sd_payment_date",
	"SD UTR NO": "sd_utr",
	"SD STATUS": "airtel_sd_status",
	"BG REQUEST ID": "bg_request_id",
	"BG HANDOVER DATE": "bg_handover_date",
	"BG STATUS": "airtel_bg_status",
	"PERMISSION STATUS": "airtel_permission_status",
	"PERMISSION DATE": "permission_date",
	"FINAL REMARK": "final_remark",
	"SPECIAL REMARK": "special_remark",
}
MATCH = {"NODE ID": "node", "JOB ID": "job", "CWIP ID": "cwip", "AUTHORITY": "authority", "TOTAL DN AMOUNT FORMULA BASED": "dn_total"}
AUTHORITY_TYPES = {"GRAM PANCHAYAT": "GP", "GRAMPANCHAYAT": "GP", "PWD": "PWD", "MUNICIPAL COUNCIL": "Nagarparishad",
                   "NAGAR PARISHAD": "Nagarparishad", "RAILWAYS": "Railway", "RAILWAY": "Railway", "ZILA PARISHAD": "ZP",
                   "ZP": "ZP", "NHAI": "NH", "NH": "NH", "MSRDC": "MSRDC", "MIDC": "MIDC", "FOREST": "Forest", "SH": "SH"}
STATUS = {"PAYMENT DONE": "Payment Done", "WIP": "WIP", "NTBIP": "NTBIP", "CANCEL": "Cancelled", "CANCELLED": "Cancelled",
          "HOLD": "On Hold", "ON HOLD": "On Hold"}
NFA = {"UNDER APPROVAL": "Under Approval", "APPROVED": "Approved", "NEED TO CREATE": "Need to Create", "HOLD": "On Hold"}
EMPTY = {"", "-", "NONE", "NA", "N A", "TBC", "TBP"}


def heading_map(headings):
	out = {}
	for i, h in enumerate(headings):
		key = norm(h)
		for name, field in {**COLUMNS, **MATCH}.items():
			if key == name or (len(name) > 6 and key.startswith(name)):
				out.setdefault(field, i)  # the first column of that name (the sheet repeats some at the end)
	return out


def value(meta, field, raw):
	if raw is None or norm(raw) in EMPTY:
		return None
	df = meta.get_field(field)
	if not df:
		return None
	if df.fieldtype in ("Date", "Datetime"):
		if isinstance(raw, (datetime, date)):
			return raw if df.fieldtype == "Datetime" else (raw.date() if isinstance(raw, datetime) else raw)
		try:
			return getdate(str(raw))
		except Exception:
			return None
	if df.fieldtype in ("Float", "Currency", "Int"):
		try:
			return flt(str(raw).replace(",", ""))
		except Exception:
			return None
	text = str(raw).strip()
	if field == "airtel_payment_status":
		return STATUS.get(norm(text), "WIP")
	if field == "nfa_status":
		return next((v for k, v in NFA.items() if norm(text).startswith(k)), None)
	if field == "cost_model":
		return text.upper() if text.upper() in ("RCM", "FCM") else None
	if field == "execution_type":
		return text.upper() if text.upper() in ("UG", "OH") else None
	if isinstance(raw, float) and raw.is_integer():
		text = str(int(raw))
	if field in ("beneficiary_account_no", "beneficiary_ifsc"):
		text = text.lstrip("`'* ").replace(" ", "")  # the sheet keeps numbers as text with a ` or * in front
	return text[:140] if df.fieldtype == "Data" else text


def find_site(row):
	for kind, field in (("node", "node_id"), ("job", "job_id"), ("cwip", "cwip_id")):
		for part in re.split(r"[,/ .]+", str(row.get(kind) or "")):
			part = part.strip()
			if part and norm(part) not in EMPTY:
				site = frappe.db.get_value("UG Site", {field: part}, "name")
				if site:
					return site


def find_application(fields):
	if fields.get("row_no"):
		name = frappe.db.get_value("ROW Application", {"row_no": fields["row_no"]})
		if name:
			return name
	if fields.get("ticket_no") and fields.get("application_no"):
		name = frappe.db.get_value("ROW Application", {"ticket_no": fields["ticket_no"], "application_no": fields["application_no"]})
		if name:
			return name
	if fields.get("application_no"):
		return frappe.db.get_value("ROW Application", {"application_no": fields["application_no"]})


@frappe.whitelist(methods=["POST"])
def import_airtel_row_payment(file_url):
	"""Read the Airtel ROW payment sheet and update / make the ROW Applications."""
	if not {"UG FF1 ATC", "UG MIS", "UG Admin", "System Manager"} & set(frappe.get_roles()):
		frappe.throw(_("The ROW & ATC team or MIS imports the ROW payment sheet."), frappe.PermissionError)
	from openpyxl import load_workbook

	content = frappe.get_doc("File", {"file_url": file_url}).get_content()
	ws = load_workbook(io.BytesIO(content), data_only=True, read_only=True).worksheets[0]
	rows = list(ws.iter_rows(values_only=True))
	if not rows:
		frappe.throw(_("The sheet is empty."))
	cols = heading_map(rows[0])
	if "row_no" not in cols and "application_no" not in cols:
		frappe.throw(_("This is not the Airtel ROW payment sheet: no ROW NO / APPLICATION NUMBER column."))
	meta = frappe.get_meta("ROW Application")
	out = {"updated": [], "created": [], "skipped": []}
	for n, raw in enumerate(rows[1:], 2):
		if not any(raw):
			continue
		get = lambda f: raw[cols[f]] if f in cols and cols[f] < len(raw) else None  # noqa: E731
		fields = {f: value(meta, f, get(f)) for f in COLUMNS.values() if f in cols}
		fields = {k: v for k, v in fields.items() if v is not None}
		label = fields.get("row_no") or fields.get("application_no") or f"row {n}"
		try:
			frappe.db.savepoint("row_pay")
			name = find_application(fields)
			if name:
				doc = frappe.get_doc("ROW Application", name)
				doc.update(fields)
				doc.save()
				out["updated"].append(doc.name)
				continue
			site = find_site({k: get(k) for k in ("node", "job", "cwip")})
			if not site:
				out["skipped"].append(_("{0}: no UG Site with node / Job ID / CWIP {1}").format(
					label, " / ".join(str(get(k)) for k in ("node", "job", "cwip") if get(k))))
				continue
			authority = norm(get("authority"))
			doc = frappe.get_doc({"doctype": "ROW Application", "ug_site": site,
			                      "authority_type": AUTHORITY_TYPES.get(authority, "Other"), **fields})
			if flt(fields.get("section_length_m")) and not flt(doc.get("row_length_km")):
				doc.row_length_km = flt(fields["section_length_m"]) / 1000
			if get("dn_total") and not flt(doc.get("demand_note_amount")):
				doc.demand_note_amount = flt(get("dn_total"))
			doc.insert()
			out["created"].append(doc.name)
		except Exception as e:
			frappe.db.rollback(save_point="row_pay")
			frappe.clear_last_message()
			out["skipped"].append(f"{label}: {str(e)[:160]}")
	frappe.db.commit()
	return out
