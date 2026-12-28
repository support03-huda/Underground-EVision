# Last edited: 2026-12-28  (+ Transportation Mode, TPT ID, Date of Supply, Consignee (Shipped To), Gate Entry No and Box Qty from the stamp; new: Airtel Delivery Challan read from a photo / scan - OCR text with its position on the page)
# Copyright (c) 2026, huda and contributors
"""2026-12-28: user - "when the challan is attached in Inward can we OCR it?" Airtel's challan comes on paper; a phone photo
(or a scanned PDF) is read with the app's offline OCR (photo_reader.ocr_boxes). A photo is never straight: a value sits a
little above or below its label, so each field is found by its label, the place right of it, and the shape of the value."""

import re  # 2026-12-28: patterns for the values

# 2026-12-28: how far (pixels, photo scaled to OCR_WIDTH) a value may sit above / below its label on a tilted photo
OCR_WIDTH = 900  # 2026-12-28: photos are scaled to this width first, so the distances below fit every phone
ABOVE, BELOW = 34, 14  # 2026-12-28: value up to 34 px above, 14 px below the label's middle
NEAR_X = 330  # 2026-12-28: a value starts at most this far right of its label's end
ROW_ABOVE = 30  # 2026-12-28: an item row's cells start up to 30 px above its item code (tilt to the right)
COL_GAP = 45  # 2026-12-28: a cell farther than this from every column we read (Taxable value, GST ...) is left out

PLATE = re.compile(r"\b([A-Z]{2}\s?\d{1,2}\s?[A-Z]{1,3}\s?\d{3,4})\b")  # 2026-12-28: MH26BE7594, MH14LX0218
DIGITS = re.compile(r"^\d{5,12}$")  # 2026-12-28: challan no, LR no
DATE = re.compile(r"\b(\d{1,2}[-/][A-Za-z]{3}[-/]\d{2,4}|\d{1,2}[-/]\d{1,2}[-/]\d{2,4})\b")  # 2026-12-28: 16-JUL-2026
WORDS = re.compile(r"^[A-Za-z][A-Za-z .&()-]{2,}$")  # 2026-12-28: transporter name
AMOUNT = re.compile(r"^\d[\d,]*\.\d{1,2}$|^\d{3,}$")  # 2026-12-28: 45666.00 / 45666 (not the lone 0 of the tax)
CODE = re.compile(r"^([A-Z]{3}\d{2,6})(.*)$")  # 2026-12-28: item code start, e.g. "DUC000HDPE Duct" -> DUC000 + rest
MODE = re.compile(r"(Road|Rail|Air|Sea|Ship)", re.I)  # 2026-12-28: Transportation Mode ("10996926ROAD" read as one)
TPT_ID = re.compile(r"^(?=.*[A-Z])(?=.*\d)[A-Z0-9-]{4,}$")  # 2026-12-28: an id with letters and digits (blank on most)
SMALL_NO = re.compile(r"^\d{1,6}$")  # 2026-12-28: gate entry no / box qty written on the stamp
COLUMNS = [  # 2026-12-28: header word on the challan -> our key (same keys as challan.table_rows)
	("S.N", "sn"), ("Item", "code"), ("Descriptio", "description"), ("HS", "hsn"), ("Lot", "lot"), ("Serial", "serial"),  # 2026-12-28: S.No own column
	("Qty", "qty"), ("UOM", "uom"), ("Rate", "rate"), ("Total", "total"),
]


def read(boxes):
	"""2026-12-28: (header dict, item rows) from OCR boxes [(x0, y, x1, text)] - y is the box middle, top of page = 0."""
	lines = [b[3] for b in sorted(boxes, key=lambda b: (b[1], b[0]))]  # 2026-12-28: reading order
	joined = re.sub(r"\s+", " ", " ".join(lines))
	header = {
		"challan_no": right_of(boxes, r"Challan\s*Number", DIGITS),
		"challan_date": to_iso(right_of(boxes, r"Challan\s*Date", DATE, search=True)),
		"vehicle_no": None, "lr_no": right_of(boxes, r"^LR\s*No", DIGITS),
		"transporter": right_of(boxes, r"TPT\s*Name", WORDS),
		"value": amount(right_of(boxes, r"Invoice\s*Total", AMOUNT) or right_of(boxes, r"Total\s*Taxable", AMOUNT)),
		"eway_bill_no": None, "irn": None,
		"shipped_from": below(boxes, r"Shipped\s*from"),
		"tpt_id": right_of(boxes, r"TPT\s*ID", TPT_ID),  # 2026-12-28
		"supply_date": to_iso(right_of(boxes, r"Time\s*of\s*Supply", DATE, search=True)),  # 2026-12-28
		"ship_to": ship_to(boxes),  # 2026-12-28: the consignee (our warehouse) address
		"box_qty": right_of(boxes, r"B.?X\s*QTY", SMALL_NO),  # 2026-12-28: "BOX QTY: 9" on the stamp, when it is read
		"gate_entry_no": under_stamp(boxes),  # 2026-12-28: "G.L.N. No 1696" on the OUTWARD stamp
	}
	mode = right_of(boxes, r"Transportation\s*Mode", MODE, search=True)
	header["transport_mode"] = mode.title() if mode else None  # 2026-12-28: ROAD -> Road
	vehicle = right_of(boxes, r"Vehicle\s*No", PLATE, search=True, whole=True) or ""  # 2026-12-28: "MH14LX0218-2030755" = vehicle-LR
	m = PLATE.search(vehicle.replace(" ", ""))
	header["vehicle_no"] = m.group(1) if m else None
	if not header["lr_no"]:
		m = re.search(r"-(\d{5,12})\b", vehicle)  # 2026-12-28: the LR printed after the vehicle number
		header["lr_no"] = m.group(1) if m else None
	m = re.search(r"PO\s*#\s*(\d{6,12})", joined)  # 2026-12-28: "Point/PO#10009214(3.691KM.)"
	header["po_no"] = m.group(1) if m else None
	m = re.search(r"CWIP\s*-\s*(\d{4,})", joined, re.I)  # 2026-12-28: "CWIP ID:CWIP-94680" (not the label "CWIP ID")
	header["cwip_id"] = f"CWIP-{m.group(1)}" if m else None
	header["node_id"] = None
	for text in lines:  # 2026-12-28: "ID:DAUND-Route-602/CWIP ID:..." - one OCR line holds the whole node
		m = re.search(r"\bID\s*:\s*([^:]+?)\s*/\s*CWIP", text, re.I)
		if m:
			header["node_id"] = m.group(1).strip()
			break
	return header, item_rows(boxes)


def right_of(boxes, label, shape, search=False, whole=False):
	"""2026-12-28: the value right of a label (nearest in height) that has the given shape (whole: the full OCR text)."""
	best = None
	for x0, y, x1, text in boxes:
		if not re.search(label, text, re.I):
			continue
		for vx0, vy, _vx1, vt in boxes:
			if vt == text or not (x1 - 15 <= vx0 <= x1 + NEAR_X and y - ABOVE <= vy <= y + BELOW):
				continue
			m = shape.search(vt.strip()) if search else shape.match(vt.strip())
			if m and (best is None or abs(vy - y) < best[0]):
				best = (abs(vy - y), m.group(0) if search and not whole else vt.strip())
	return best[1] if best else None


def ship_to(boxes):
	"""2026-12-28: the "Details of Consignee (Shipped to)" address - right of its Address label, down to its State row."""
	head = next((b for b in boxes if re.search(r"Consignee", b[3], re.I)), None)
	if not head:
		return None
	label = next((b for b in sorted(boxes, key=lambda b: b[1]) if b[1] > head[1] and b[0] >= head[0] - 150
	              and re.match(r"Address", b[3].strip(), re.I)), None)  # 2026-12-28: the consignee side's Address label
	state = next((b for b in sorted(boxes, key=lambda b: b[1]) if label and b[1] > label[1] and abs(b[0] - label[0]) < 40
	              and re.match(r"State", b[3].strip(), re.I)), None)  # 2026-12-28: its State row ends the address
	if not (label and state):
		return None
	parts = [b for b in sorted(boxes, key=lambda b: b[1]) if head[1] < b[1] < state[1] - 8 and b[0] > label[2] + 10]
	return "\n".join(b[3].strip() for b in parts) or None


def under_stamp(boxes):
	"""2026-12-28: the number written just under "OUTWARD" on Airtel's stamp (its G.L.N. / gate entry no)."""
	for x0, y, x1, text in boxes:
		if re.search(r"OUTWARD", text, re.I):
			near = [b for b in boxes if y < b[1] <= y + ABOVE + 10 and x0 - 60 <= b[0] <= x1 and SMALL_NO.match(b[3].strip())]
			return sorted(near, key=lambda b: b[1])[0][3].strip() if near else None
	return None


def below(boxes, label):
	"""2026-12-28: the line just under a label (e.g. the Airtel warehouse address under "Shipped from")."""
	for _x0, y, _x1, text in boxes:
		if re.search(label, text, re.I):
			under = sorted((b for b in boxes if y < b[1] <= y + ABOVE), key=lambda b: b[1])
			return under[0][3].strip() if under else None
	return None


def to_iso(value):
	"""2026-12-28: 16-JUL-2026 / 16-07-26 -> 2026-07-16 (day first, as Airtel prints it)."""
	if not value:
		return None
	try:
		from dateutil import parser

		return str(parser.parse(value, dayfirst=True).date())
	except (ValueError, OverflowError):
		return None


def amount(value):
	"""2026-12-28: "45,666.00" -> 45666.0."""
	try:
		return float((value or "").replace(",", "")) if value else 0
	except ValueError:
		return 0


def item_rows(boxes):
	"""2026-12-28: item rows of the table: columns from the header words, rows from the item codes down the code column."""
	head = {}
	for x0, y, x1, text in boxes:
		for word, key in COLUMNS:
			t = text.strip()
			# 2026-12-28: the leftmost match - "Rate" / "Total" also stand under CGST / SGST and in the totals box
			if t.upper().startswith(word.upper()) and len(t) <= len(word) + 6 and (key not in head or x0 < head[key][0]):
				head[key] = (x0, y, x1)
	if not {"code", "qty", "uom"} <= set(head):
		return []
	top = max(y for _x0, y, _x1 in head.values())
	end = min((y for _x0, y, _x1, t in boxes if y > top and re.search(r"Invoice\s*Value|Total\s*Taxable", t, re.I)), default=None)
	body = [b for b in boxes if b[1] > top + 10 and (end is None or b[1] < end)]
	centres = sorted(((x0 + x1) / 2, k) for k, (x0, _y, x1) in head.items())  # 2026-12-28: column middles
	code_x0 = head["code"][0]
	desc_x0 = head.get("description", (code_x0 + 60,))[0]
	starts = sorted({y for x0, y, _x1, t in body if code_x0 - 20 <= x0 < desc_x0 - 2 and CODE.match(t.strip())})
	rows = []
	for i, y0 in enumerate(starts):
		y1 = starts[i + 1] - ROW_ABOVE if i + 1 < len(starts) else (end or y0 + 200)
		cells = {}
		for x0, y, x1, t in body:
			if not (y0 - ROW_ABOVE <= y < y1):
				continue
			t = t.strip()
			m = CODE.match(t)
			if m and code_x0 - 20 <= x0 < desc_x0 - 2 and m.group(2).strip():
				cells.setdefault("code", []).append((y, m.group(1)))  # 2026-12-28: "DUC000HDPE Duct" - code and description
				cells.setdefault("description", []).append((y, m.group(2).strip()))
				continue
			mid = (x0 + x1) / 2
			gap, key = min((abs(c[0] - mid), c[1]) for c in centres)  # 2026-12-28: nearest column middle
			if gap <= COL_GAP:
				cells.setdefault(key, []).append((y, t))
		row = {}
		for key, bits in cells.items():
			bits.sort()
			row[key] = (" " if key == "description" else "").join(t for _y, t in bits).strip()
		rows.append(row)
	return rows
