# Last edited: 2026-12-12  (ATOC certificates read as ATOC again)
# Copyright (c) 2026, huda and contributors
"""2026-11-21: reads Airtel's ATOC ("Provisional Acceptance - AT Offer") and ATC ("AT Clearance Certificate")
PDFs. Airtel's PDFs are fillable forms, so the values are read straight from the form fields
(certificateNumber, jobId, ponumber / poNo, civilLength, atClearanceDate, penalty, reward ...). A flattened
copy (no form fields, e.g. a page of a merged pack) falls back to the PDF text, then OCR."""

import io
import re

from frappe.utils import cint, flt, getdate


def number(value):
	m = re.search(r"-?\d[\d,]*\.?\d*", str(value or ""))
	return flt(m.group(0).replace(",", "")) if m else 0


def date(value):
	m = re.search(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})", str(value or ""))
	return f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}" if m else None


def clean(value):
	return (str(value).strip() or None) if value is not None else None


def from_fields(f):
	"""Our certificate fields from Airtel's form field names."""
	atc = bool(f.get("atClearanceDate")) or "penalty" in f or "partnerRating" in f
	out = {
		"certificate_type": "ATC" if atc else "ATOC",  # 2026-12-12: ATOC back (In-Building too)
		"certificate_no": clean(f.get("certificateNumber")),
		"job_id": clean(f.get("jobId")),
		"po_number_on_certificate": clean(f.get("ponumber") or f.get("poNo")),
		"job_type": clean(f.get("jobType")),
		"connectivity_from": clean(f.get("ofcFrom")),
		"connectivity_to": clean(f.get("ofcTo")),
		"civil_length": number(f.get("civilLength")),
		"optical_length": number(f.get("opticalLength")),
		"aerial_length": number(f.get("aerialLength")),
		"ibd_length": number(f.get("ibdLength")),
		"additional_blowing": number(f.get("additionalCableBlowingLength")),
		"po_start_date": date(f.get("poStartDate")),
		"at_offer_acceptance_date": date(f.get("atOfferAcceptanceDate")),
		"at_clearance_date": date(f.get("atClearanceDate")),
		"rnp_days": cint(number(f.get("rnpDays"))),
		"tat_achieved": " | ".join(filter(None, [clean(f.get("tat")), clean(f.get("tatAsPerAgreement"))])) or None,
		"tat_waiver": " | ".join(filter(None, [clean(f.get("tatWaiver")), clean(f.get("reasonForTatWaiver"))])) or None,
		"at_instances": cint(number(f.get("atOfferInstances"))),
		"quality_penalty": number(f.get("penaltyAmount")),
		"quality_penalty_reason": clean(f.get("penaltyRemarks")),
		"performance_reward": number(f.get("reward")),
		"performance_penalty": number(f.get("penalty")),
		"performance_penalty_reason": clean(f.get("reasonOfPenalty")),
		"partner_rating": clean(f.get("partnerRating")),
	}
	out["certificate_date"] = out["at_clearance_date"] or out["at_offer_acceptance_date"]  # 2026-11-28
	return out


LABELS = [
	("certificate_no", r"Certificate\s*Number\s*[-:]?\s*(\d+)"),
	("job_id", r"JOB\s*ID\s*:?\s*(\d+)"),
	("job_type", r"Job\s*Type\s*:?\s*([A-Za-z][\w-]+)"),
	("po_number_on_certificate", r"PO\s*No\.?\s*:?\s*([\d/]{6,})"),
	("po_start_date", r"PO\s*Start\s*Date\s*\(A\)\s*:?\s*([\d-]{8,10})"),
	("at_offer_acceptance_date", r"AT\s*Offer\s*Acceptance\s*Date\s*\(B\)\s*:?\s*([\d-]{8,10})"),
	("at_clearance_date", r"AT\s*Clearance\s*Date\s*\([A-Z ]*\)\s*:?\s*([\d-]{8,10})"),
	("partner_rating", r"Partner\s*Rating\s*:?\s*([A-E])\b"),
]


def from_text(text):
	"""Best effort for a flattened certificate: labels and values from its text / OCR."""
	t = re.sub(r"[ \t]+", " ", text or "")
	out = {}
	for field, pattern in LABELS:
		m = re.search(pattern, t, re.I)
		if m:
			out[field] = date(m.group(1)) if field.endswith("_date") else m.group(1).strip()
	if (out.get("job_type") or "").upper() == "OFC":
		out.pop("job_type")  # the next label ("OFC Connectivity"), not a value
	atc = bool(re.search(r"AT\s*CLEARANCE\s*CERTIFICATE", t, re.I))
	out["certificate_type"] = "ATC" if atc else "ATOC"  # 2026-12-12: ATOC back (In-Building too)
	# lengths are printed in this order: civil, aerial, IBD, additional blowing, optical
	metres = [flt(x) for x in re.findall(r"(\d+(?:\.\d+)?)\s*Meter", t, re.I)]
	for field, value in zip(["civil_length", "aerial_length", "ibd_length", "additional_blowing", "optical_length"], metres):
		out[field] = value
	out["certificate_date"] = out.get("at_clearance_date") or out.get("at_offer_acceptance_date")  # 2026-11-28
	return {k: v for k, v in out.items() if v not in (None, "")}


def read_certificate(content):
	"""{field: value} from the certificate PDF bytes."""
	from pypdf import PdfReader

	reader = PdfReader(io.BytesIO(content))
	fields = {k: (v or "") for k, v in (reader.get_form_text_fields() or {}).items()}
	if any(fields.get(k) for k in ("certificateNumber", "jobId")):
		return {k: v for k, v in from_fields(fields).items() if v not in (None, "")}
	text = "\n".join((p.extract_text() or "") for p in reader.pages)
	values = from_text(text)
	if not values.get("certificate_no") or not values.get("job_id"):
		try:
			import pypdfium2

			from underground.photo_reader import ocr_lines

			pdf = pypdfium2.PdfDocument(content)
			lines = []
			for page in pdf:
				lines += ocr_lines(page.render(scale=2.5).to_pil())
			values = {**from_text("\n".join(lines)), **{k: v for k, v in values.items() if v}}
		except Exception:
			pass
	return values
