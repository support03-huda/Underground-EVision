# Last edited: 2026-12-19  (new: IRN, Ack No and Ack Date read from the attached tax invoice - PDF text, else OCR)
# Copyright (c) 2026, huda and contributors
"""2026-12-19: user - "IRN number and date should get OCR'd from the tax invoice when we attach it; Ack No too". The
"Final Invoice / E-Invoice" row of a UG Invoice's Documents table holds the tax invoice (PDF or photo). Its text is read
(the PDF's own text first; a scanned PDF or a photo through the app's OCR - photo_reader.ocr_lines) and the e-invoice
block is picked out:  IRN : 646f...5417b-<new line>8408...f109  /  Ack No. : 122632735371169  /  Ack Date : 23-May-26"""

import io
import re

import frappe
from frappe import _

IRN_LEN = 64  # 2026-12-19: an IRN is a 64-character hex hash (GST e-invoice)
HEX = re.compile(r"[0-9a-fA-F]")  # 2026-12-19: one IRN character
SEP = r"[:：\-]"  # 2026-12-19: label separator - OCR reads some colons as the full-width "："
ACK_NO_RE = re.compile(r"Ack(?:nowledg\w*)?\.?\s*No\.?\s*" + SEP + r"?\s*(\d{10,20})", re.I)  # 2026-12-19: Ack No. : 1226...
ACK_DATE_RE = re.compile(r"Ack(?:nowledg\w*)?\.?\s*Date\s*" + SEP + r"?\s*"  # 2026-12-19: Ack Date : 23-May-26 [12:30 PM]
                         r"(\d{1,2}[-/. ][A-Za-z]{3,9}[-/. ]\d{2,4}|\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}|\d{4}-\d{2}-\d{2})"
                         r"(\s+\d{1,2}:\d{2}(?::\d{2})?\s*(?:[AaPp][Mm])?)?")


def find_irn(text):
	"""2026-12-19: the 64 hex characters after "IRN" - the PDF may break it over lines with a hyphen, so spaces, line
	breaks and hyphens between them are skipped; else any 64-character hex run in the text."""
	m = re.search(r"\bIRN\b\s*(?:No\.?)?\s*" + SEP + "?", text, re.I)
	if m:
		chars = []
		for ch in text[m.end():]:
			if HEX.match(ch):
				chars.append(ch)
				if len(chars) == IRN_LEN:
					return "".join(chars).lower()
			elif ch in " \t\r\n-:：":  # 2026-12-19: line break / wrap hyphen inside the IRN
				continue
			else:
				break
	run = re.search(r"(?<![0-9a-fA-F])[0-9a-fA-F]{%d}(?![0-9a-fA-F])" % IRN_LEN, re.sub(r"-\s*\n\s*|\s*\n\s*", "", text))
	return run.group(0).lower() if run else None


def find_values(text):
	"""2026-12-19: {irn, ack_no, ack_date} found in the text (only the ones found)."""
	out = {"irn": find_irn(text)}
	m = ACK_NO_RE.search(text)
	out["ack_no"] = m.group(1) if m else None
	m = ACK_DATE_RE.search(text)
	if m:
		try:  # 2026-12-19: 23-May-26 -> 2026-05-23 (day first, as printed on Indian invoices)
			from dateutil import parser

			out["ack_date"] = str(parser.parse((m.group(1) + (m.group(2) or "")).strip(), dayfirst=True))
		except (ValueError, OverflowError):
			out["ack_date"] = None
	return {k: v for k, v in out.items() if v}


def file_text(file_url):
	"""2026-12-19: the text of an attached PDF (its own text, else OCR of its pages) or photo (OCR)."""
	from underground.challan import file_content
	from underground.photo_reader import ocr_lines

	content, name = file_content(file_url)
	if (name or "").lower().endswith(".pdf"):
		from pypdf import PdfReader

		text = "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(content)).pages)
		if find_irn(text):  # 2026-12-19: a real (text) PDF - no OCR needed
			return text
		import pypdfium2

		lines = []
		for page in pypdfium2.PdfDocument(content):  # 2026-12-19: scanned PDF - OCR each page
			lines += ocr_lines(page.render(scale=2.5).to_pil())
		return text + "\n" + "\n".join(lines)
	from PIL import Image

	return "\n".join(ocr_lines(Image.open(io.BytesIO(content))))  # 2026-12-19: a photo of the invoice


@frappe.whitelist()
def read_einvoice(file_url, document_type=None):
	"""2026-12-19: called by the UG Invoice form when a document is attached - {irn, ack_no, ack_date} it could read, only
	for the tax invoice row (UG Settings -> E-Invoice Document Type)."""
	from underground.utils import get_setting

	frappe.has_permission("UG Invoice", "write", throw=True)  # 2026-12-19: only those who fill the invoice
	if not file_url or (document_type or "") != get_setting("einvoice_document_type"):  # 2026-12-19: other documents skipped
		return {}
	try:
		return dict(find_values(file_text(file_url)), tax_invoice=1)  # 2026-12-19: tax_invoice - it was the tax invoice row
	except Exception:
		frappe.log_error(title=_("E-invoice read failed"), message=frappe.get_traceback())  # 2026-12-19: kept for a look
		return {"tax_invoice": 1}
