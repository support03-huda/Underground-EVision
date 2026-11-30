# Last edited: 2026-11-19
# Copyright (c) 2026, huda and contributors
"""Reads the DoT / Gati Shakti portal ROW application PDF (OFC - ROW, e.g. "MH Zilla Parishad
Raigad"): authority (ULB), land, duct, depth, execution mode, start / end lat-long and the fee.

The portal PDF is often a printed web page with no text layer, so pages without text are read
by OCR. Values are cut out between the known labels, so the label order does not matter."""

import io
import re

# (label as printed, field) — field None: only marks where the previous value ends.
LABELS = [
	("Applied For", "applied_for"),
	("State Name", "state_name"),
	("Infrastructure Type Name", "infra_type"),
	("Land Type", "land_type"),
	("Area Type", "area_type"),
	("Special Project", None),
	("U L B Type", "ulb_type"),
	("U L B Name", "ulb_name"),
	("Geographical Level", None),
	("District", "portal_district"),
	("User Data", None),
	("Name", None),
	("Email", None),
	("Mobile", None),
	("Pan No", None),
	("Business Entity Name", None),
	("Business Entity Type", None),
	("License Number", None),
	("License Expiry Date", None),
	("App Info Data", None),
	("Application Type", None),
	("Form Type", None),
	("Details Of Infrastructure", None),
	("Drainage Sewer Lines Present On", None),
	("Other Structures On The Land", None),
	("Current Use Of Land", None),
	("Electricity Lines Passing", None),
	("Postal / Physical Address", None),
	("Footpath / Pavements Present On", None),
	("Nature Of Land", "nature_of_land"),
	("Mode Of Execution", "mode_of_execution"),
	("Restoration / Compensation", "restoration"),
	("Distance Of The Land Applied For", None),
	("R O W From Roads In Feet", None),
	("Length Of The Duct In Mtr", "duct_length_m"),
	("Diameter Of The Duct", "duct_diameter_mm"),
	("No Of The Duct Numbers", "duct_count"),
	("If Pucca The Nature Of The Land", None),
	("Depth At Which Infrastructure Is To", "depth_m"),
	("Width Of The R O W Required In", "row_width_m"),
	("The Land", None),
	("Execution Timeline", "execution_timeline_days"),
	("Length Of Land In Km", "land_length_km"),
	("Latitude To", "end_latitude"),
	("Longitude To", "end_longitude"),
	("Latitude", "start_latitude"),
	("Longitude", "start_longitude"),
	("Application Fee Summary", None),
	("Total cable length", None),
	("Rate/km", None),
	("Total fee", "_fee_row"),
	("Initial payable fee", "_initial"),
	("Balance fee to be paid on approval", "_balance"),
	("Essential Parameters", None),
]
NUMBERS = {"duct_length_m", "duct_diameter_mm", "depth_m", "row_width_m", "land_length_km", "start_latitude",
           "start_longitude", "end_latitude", "end_longitude"}
INTS = {"duct_count", "execution_timeline_days"}
NUM_RE = re.compile(r"-?\d[\d,]*(?:\.\d+)?")


def label_re(label):
	# any spacing (OCR drops or adds spaces: "U L B Type", "ULBType"), optional colon after it
	chars = [re.escape(ch) for ch in label if not ch.isspace()]
	return r"\s*".join(chars)


PATTERN = re.compile(
	r"(?<![A-Za-z])(" + "|".join(label_re(l) for l, _f in sorted(LABELS, key=lambda x: -len(x[0]))) + r")\s*:?",
	re.I,
)
FIELD_BY_KEY = {re.sub(r"\s", "", l).lower(): f for l, f in LABELS}


def number(text):
	m = NUM_RE.search(text or "")
	return float(m.group(0).replace(",", "")) if m else None


def numbers(text):
	return [float(m.replace(",", "")) for m in NUM_RE.findall(text or "")]


def read_text(content):
	"""Text of the PDF; pages without a text layer are OCR-read."""
	from pypdf import PdfReader

	parts = []
	reader = PdfReader(io.BytesIO(content))
	for index, page in enumerate(reader.pages):
		text = page.extract_text() or ""
		if len(text.strip()) < 40:
			text = ocr_page(content, index)
		parts.append(text)
	return "\n".join(parts)


def ocr_page(content, index):
	import pypdfium2

	from underground.photo_reader import ocr_lines

	pdf = pypdfium2.PdfDocument(content)
	try:
		image = pdf[index].render(scale=2.5).to_pil()
	finally:
		pdf.close()
	return "\n".join(ocr_lines(image))


def parse_row_text(text):
	text = " ".join((text or "").split())
	found = list(PATTERN.finditer(text))
	raw = {}
	for i, match in enumerate(found):
		key = re.sub(r"\s", "", match.group(1)).lower()
		field = FIELD_BY_KEY.get(key)
		if not field or field in raw:
			continue
		end = found[i + 1].start() if i + 1 < len(found) else len(text)
		raw[field] = text[match.end():end].strip(" :|-")

	data = {}
	for field, value in raw.items():
		if field.startswith("_"):
			continue
		if field in NUMBERS:
			data[field] = number(value)
		elif field in INTS:
			n = number(value)
			data[field] = int(n) if n is not None else None
		else:
			data[field] = value[:140] or None

	# Geographical Level repeats the local body as a label ("District: Raigad  M H Zilla Parishad: Raigad"):
	# the district ends where the ULB type starts.
	district = data.get("portal_district")
	if district:
		ulb = data.get("ulb_type")
		cut = re.search(label_re(ulb), district, re.I) if ulb else None
		cut = cut or re.search(r"\s(M\s*H\s|[A-Z][A-Za-z ]+:)", district)
		if cut and cut.start() > 0:
			data["portal_district"] = district[:cut.start()].strip(" :") or None

	# fee row: "10000 km ₹1000.0 ₹10000000"
	fee = numbers(raw.get("_fee_row"))
	if len(fee) >= 3:
		data["fee_length_km"], data["fee_rate_per_km"], data["total_fee"] = fee[0], fee[1], fee[2]
	for key, field, pct_field in (("_initial", "initial_fee", "initial_fee_percent"),
	                              ("_balance", "balance_fee", "balance_fee_percent")):
		value = raw.get(key) or ""
		pct = re.search(r"@\s*(\d{1,3})\s*%", value)
		if pct:
			data[pct_field] = float(pct.group(1))
			value = value[pct.end():]
		amounts = numbers(value)
		if amounts:
			data[field] = amounts[-1]
	return {k: v for k, v in data.items() if v not in (None, "")}


def check(data, route_length_m=None):
	"""Mistakes worth a second look before the application is used."""
	notes = []
	duct, land_km = data.get("duct_length_m"), data.get("land_length_km")
	if duct and land_km and abs(land_km * 1000 - duct) > max(50, duct * 0.2):
		if abs(land_km - duct) < 1:
			notes.append(f"Length of Land is {land_km:g} km but the duct is {duct:g} m: the metres look entered as km.")
		else:
			notes.append(f"Length of Land {land_km:g} km does not match the duct length {duct:g} m.")
	rate, km, total = data.get("fee_rate_per_km"), data.get("fee_length_km"), data.get("total_fee")
	if rate and km and total and abs(rate * km - total) > 1:
		notes.append(f"Fee: {km:g} km x {rate:g} = {rate * km:g}, but the total fee says {total:g}.")
	if duct and km and abs(km * 1000 - duct) > max(50, duct * 0.2):
		notes.append(f"Fee is charged on {km:g} km, but the duct is {duct:g} m ({duct / 1000:g} km).")
	if duct and route_length_m and duct > route_length_m * 1.2:
		notes.append(f"Duct length {duct:g} m is more than the site route {route_length_m:g} m.")
	for a, b in (("start_latitude", "start_longitude"), ("end_latitude", "end_longitude")):
		lat, lon = data.get(a), data.get(b)
		if lat is not None and lon is not None and not (6 <= lat <= 37 and 68 <= lon <= 98):
			notes.append(f"{a.split('_')[0].title()} point {lat}, {lon} is not in India: check the lat / long.")
	return notes
