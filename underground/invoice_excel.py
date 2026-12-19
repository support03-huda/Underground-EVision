# Last edited: 2026-12-11  (e-invoice QR image below the IRN; earlier 2026-11-28)
# Copyright (c) 2026, huda and contributors
"""The UG Invoice as an Excel file in the client's own bill format (templates/billing/invoice_template.xlsx,
or the template attached in UG Settings). The header (company, Airtel billing / shipping) is kept as
it is in the template; the invoice details, lines, totals and amount in words are filled in, with as
many line rows as the invoice has."""

import io
import os
from copy import copy

import frappe
from frappe.utils import cint, flt, getdate

ITEM_ROW = 27          # first line row in the template
FIRST_TOTAL_ROW = 28   # "Total Basic Amount" in the template
WORDS_ROW = 33
SIGN_ROW = 35
SIGNATURE_ROW = 39
LAST_COL = 7           # A..G


def qr_image(url):
	"""2026-12-11: the QR file as an Excel picture, about 1.3 inch square; None when there is none or it is not readable."""
	if not url:
		return None
	try:
		from openpyxl.drawing.image import Image

		img = Image(io.BytesIO(frappe.get_doc("File", {"file_url": url}).get_content()))
		img.width = img.height = 125
		return img
	except Exception:
		frappe.log_error(title="UG invoice QR not readable")
		return None


def template_bytes():
	url = frappe.db.get_single_value("UG Settings", "invoice_template")
	if url:
		try:
			return frappe.get_doc("File", {"file_url": url}).get_content()
		except Exception:
			frappe.log_error(title="UG invoice template not readable; using the standard one")
	path = os.path.join(os.path.dirname(__file__), "templates", "billing", "invoice_template.xlsx")
	with open(path, "rb") as f:
		return f.read()


def style_of(cell):
	return {"font": copy(cell.font), "border": copy(cell.border), "fill": copy(cell.fill),
	        "alignment": copy(cell.alignment), "number_format": cell.number_format}


def apply(cell, style):
	cell.font, cell.border, cell.fill = style["font"], style["border"], style["fill"]
	cell.alignment, cell.number_format = style["alignment"], style["number_format"]


def as_number(value):
	"""PO no / Job ID print as numbers in the template when they are all digits."""
	text = str(value or "").strip()
	return int(text) if text.isdigit() else text


def make_invoice_xlsx(doc):
	from openpyxl import load_workbook

	book = load_workbook(io.BytesIO(template_bytes()))
	ws = book.worksheets[0]

	# styles of the variable part, taken before it is cleared
	item_styles = [style_of(ws.cell(ITEM_ROW, c)) for c in range(1, LAST_COL + 1)]
	item_height = ws.row_dimensions[ITEM_ROW].height
	# total rows of the template: basic (28), CGST (29), SGST (30), total (31), rounded (32)
	total_styles = {
		kind: [style_of(ws.cell(r, c)) for c in range(1, LAST_COL + 1)]
		for kind, r in (("basic", 28), ("tax", 29), ("total", 31), ("round", 32))
	}
	words_styles = [style_of(ws.cell(WORDS_ROW, c)) for c in range(1, LAST_COL + 1)]
	# the signature box under the words: rows 34..39, each cell's borders kept
	foot = [[style_of(ws.cell(r, c)) for c in range(1, LAST_COL + 1)] for r in range(WORDS_ROW + 1, SIGNATURE_ROW + 1)]
	foot_heights = [ws.row_dimensions[r].height for r in range(WORDS_ROW + 1, SIGNATURE_ROW + 1)]
	sign_text = ws.cell(SIGN_ROW, 5).value or ""
	signature_text = ws.cell(SIGNATURE_ROW, 5).value or "Authorised Signature"

	# 2026-11-28: company and customer text from ERPNext (underground.parties), not the template's fixed text
	from underground.parties import company_details, customer_details

	co, cu = company_details(), customer_details()
	reg = (co.registration_lines + ["", ""])[:2]
	cust = (cu.name or "").upper()
	party_cells = {
		"A5": co.name, "A6": reg[0], "A7": reg[1],
		"A8": f"Regd. Off. - {co.address_text}" + (f". Ph. No. {co.phone}" if co.phone else ""),
		"A11": f"Supplier Name :{co.print_name}", "A12": f"Supplier Address : {co.address_text}",
		"A13": f"Supplier State : {co.state or ''}", "A14": f"Supplier's State Code : {doc.supplier_state_code or ''}",
		"A15": f"GSTIN :  {doc.supplier_gstin or ''}", "A16": f"Pan No. : {doc.supplier_pan or ''}",
		"A18": f"Vendor Name - {co.print_name}",
		"A19": f"Billed To:  {cust}", "D19": f"Ship To: {cust}", "A20": f"Name: {cust}", "D20": f"Name: {cust}",
		"A21": f"Address: {cu.billing.get('text') or ''}", "D21": f"Address: {cu.shipping.get('text') or ''}",
		"A22": f"State: {cu.billing.get('state') or ''}", "D22": f"State: {cu.shipping.get('state') or ''}",
		"A23": f"State Code: {doc.billed_to_state_code or ''}", "D23": f"State Code:{doc.billed_to_state_code or ''}",
		"A24": f"GSTIN No.: {doc.billed_to_gstin or ''}", "D24": f"GSTIN No.: {doc.billed_to_gstin or ''}",
	}
	for ref, value in party_cells.items():
		ws[ref] = value
	sign_text = f"For {co.print_name}" if co.print_name else sign_text

	# header details
	ws["A10"] = f"( {doc.bill_type} {flt(doc.bill_percent):g}%)"
	ws["F11"] = as_number(doc.job_id)
	ws["F12"] = doc.site_label or doc.ug_site
	ws["F13"] = as_number(doc.po_number)
	# 2026-11-28 B8: several POs -> all their dates as text, else the one PO date
	ws["F14"] = doc.po_dates if doc.get("po_dates") and "," in doc.po_dates else (getdate(doc.po_date) if doc.po_date else None)
	ws["F15"] = doc.invoice_no or doc.name
	ws["F16"] = getdate(doc.invoice_date) if doc.invoice_date else None
	for cell in ("F14", "F16"):
		if isinstance(ws[cell].value, str):
			continue
		if ws[cell].number_format in (None, "General"):
			ws[cell].number_format = "D-MMM-YY"

	# clear everything from the first line row down
	for merged in list(ws.merged_cells.ranges):
		if merged.min_row >= ITEM_ROW:
			ws.unmerge_cells(str(merged))
	ws.delete_rows(ITEM_ROW, ws.max_row)

	row = ITEM_ROW
	for i, item in enumerate(doc.items, 1):
		# 2026-11-25: amount as the client's formula (=E*F), like their Excel Invoice Format
		# 2026-11-28: x bill % when the bill is under 100% (e.g. ATC Bill 90%), so the Excel total equals the invoice
		pct = flt(doc.bill_percent) or 100
		amount = f"=E{row}*F{row}" if pct == 100 else f"=ROUND(E{row}*F{row}*{pct:g}/100,2)"
		values = [i, item.description, as_number(item.hsn_sac), item.uom, flt(item.qty), flt(item.rate), amount]
		for c, value in enumerate(values, 1):
			cell = ws.cell(row, c, value)
			apply(cell, item_styles[c - 1])
		lines = max(1, -(-len(item.description or "") // 44))
		# 2026-11-25: at least the template's line height (79.8), taller for a long description
		ws.row_dimensions[row].height = max(item_height or 15, min(13.5 * lines + 4, 160))
		row += 1
	last_item = row - 1

	# 2026-11-25: totals as formulas, as in the client's format (=SUM, =G*9/100, =ROUND)
	rate = flt(frappe.db.get_single_value("UG Settings", "gst_rate")) or 18
	basic_row = row
	totals = [("basic", "Total Basic Amount :-", f"=SUM(G{ITEM_ROW}:G{last_item})")]
	taxable_ref = f"G{basic_row}"
	if flt(doc.penalty_amount):
		reason = f" ({doc.penalty_reason.strip()})" if doc.penalty_reason else ""
		totals += [("tax", f"Less: Penalty{reason} :-", -flt(doc.penalty_amount)),
		           ("basic", "Taxable Amount :-", f"=G{basic_row}+G{basic_row + 1}")]
		taxable_ref = f"G{basic_row + 2}"
	first_tax = basic_row + len(totals)
	if doc.tax_type == "IGST":
		totals.append(("tax", f"Total IGST {rate:g}% :-", f"={taxable_ref}*{rate:g}/100"))
	else:
		totals += [("tax", f"Total CGST {rate / 2:g}% :-", f"={taxable_ref}*{rate / 2:g}/100"),
		           ("tax", f"Total SGST {rate / 2:g}% :-", f"={taxable_ref}*{rate / 2:g}/100")]
	last_tax = basic_row + len(totals) - 1
	total_row = last_tax + 1
	totals += [("total", "Total Invoice Value :-", f"={taxable_ref}+" + "+".join(f"G{r}" for r in range(first_tax, last_tax + 1))),
	           ("round", "Round Total Invoice Value :-", f"=ROUND(G{total_row},0)")]
	for kind, label, value in totals:
		styles = total_styles[kind]
		for c in range(1, LAST_COL + 1):
			apply(ws.cell(row, c), styles[c - 1])
		ws.cell(row, 1, label)
		ws.cell(row, LAST_COL, value if isinstance(value, str) else flt(value))
		ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=LAST_COL - 1)
		row += 1

	words = (doc.amount_in_words or "").replace("INR - ", "")
	apply(ws.cell(row, 1, f"Amount: INR - {words}"), words_styles[0])
	for c in range(2, LAST_COL + 1):
		apply(ws.cell(row, c), words_styles[c - 1])
	ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=LAST_COL)
	row += 1

	if doc.irn:
		ack = " | ".join(filter(None, [f"Ack No: {doc.ack_no}" if doc.ack_no else "",
		                               f"Ack Date: {getdate(doc.ack_date).strftime('%d-%m-%Y')}" if doc.ack_date else ""]))
		for text in filter(None, [f"IRN: {doc.irn}", ack]):
			for c in range(1, LAST_COL + 1):
				apply(ws.cell(row, c), foot[0][c - 1])
			cell = ws.cell(row, 1, text)
			cell.font = cell.font.copy(sz=8)
			ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=LAST_COL)
			row += 1
		# 2026-12-11: the e-invoice QR (from India Compliance or entered by hand) in a row of its own
		qr = qr_image(doc.qr_code)
		if qr:
			for c in range(1, LAST_COL + 1):
				apply(ws.cell(row, c), foot[0][c - 1])
			ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=LAST_COL)
			ws.row_dimensions[row].height = 100
			ws.add_image(qr, f"A{row}")
			row += 1

	# signature box, as in the template (blank, "For ...", blank rows, "Authorised Signature")
	first = row
	for i, styles in enumerate(foot):
		for c in range(1, LAST_COL + 1):
			apply(ws.cell(row, c), styles[c - 1])
		if foot_heights[i]:
			ws.row_dimensions[row].height = foot_heights[i]
		row += 1
	sign_row = first + (SIGN_ROW - WORDS_ROW - 1)
	signature_row = first + (SIGNATURE_ROW - WORDS_ROW - 1)
	ws.cell(sign_row, 5, sign_text)
	ws.merge_cells(start_row=sign_row, start_column=5, end_row=sign_row, end_column=LAST_COL)
	ws.cell(signature_row, 5, signature_text)
	ws.merge_cells(start_row=signature_row, start_column=5, end_row=signature_row, end_column=LAST_COL)
	row = signature_row

	ws.print_area = f"A1:G{row}"
	# always one A4 page, whatever the number of lines
	from openpyxl.worksheet.properties import PageSetupProperties

	if ws.sheet_properties.pageSetUpPr is None:
		ws.sheet_properties.pageSetUpPr = PageSetupProperties()
	ws.sheet_properties.pageSetUpPr.fitToPage = True
	ws.page_setup.fitToWidth = 1
	ws.page_setup.fitToHeight = 1
	ws.page_setup.paperSize = ws.PAPERSIZE_A4
	ws.page_setup.orientation = "portrait"
	ws.page_margins.left = ws.page_margins.right = 0.3
	ws.page_margins.top = ws.page_margins.bottom = 0.3
	ws.print_options.horizontalCentered = True
	ws.title = "Invoice"  # 2026-11-25: sheet name as in the client's format
	out = io.BytesIO()
	book.save(out)
	return out.getvalue()
