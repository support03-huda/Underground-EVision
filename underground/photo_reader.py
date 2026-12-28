# Last edited: 2026-12-28  (ocr_boxes - OCR text with its place on the page, for the challan photo; 2026-12-03)
# Copyright (c) 2026, huda and contributors
"""Where a geo-tagged site photo was taken.

1. The EXIF GPS tags of a photo straight from the camera.
2. Otherwise the text a geo-tag camera app (NoteCam, GPS Map Camera ...) prints on the photo,
   e.g. "Latitude: 19.162774 / Longitude: 74.23267 / Note: ANE3692 Tower 500 mtr". Photos sent on
   WhatsApp lose their EXIF, so this is how most survey photos arrive. The text is read with
   RapidOCR (offline; models ship with the package) when it is installed.
"""

import io
import re

_engine = None

LAT_RE = re.compile(r"\blat(?:itude)?\b\s*[:=]?\s*(-?\d{1,2}[.,]\d{3,})", re.I)
LON_RE = re.compile(r"\b(?:lon|lng|long|longitude)\b\s*[:=]?\s*(-?\d{1,3}[.,]\d{3,})", re.I)
# 'Lat 19.162774° Long 74.23267°' without labels on the same line: '19.162774°N 74.23267°E'
PAIR_RE = re.compile(r"(\d{1,2}\.\d{4,})\s*°?\s*([NS])\b[\s,]+(\d{1,3}\.\d{4,})\s*°?\s*([EW])\b", re.I)
# 2026-12-03: GPS Map Camera style '18.66684, 72.86850 (±7m)' - a bare pair, no labels and no N / E
BARE_RE = re.compile(r"(?<![\d.])(-?\d{1,2}\.\d{4,})\s*,\s*(-?\d{1,3}\.\d{4,})(?![\d.])")
NOTE_RE = re.compile(r"^\s*note\s*[:\-]\s*(.+)$", re.I | re.M)


def read_photo(content):
	"""{latitude, longitude, note} of a photo (bytes); latitude / longitude are None when unknown."""
	from PIL import Image

	with Image.open(io.BytesIO(content)) as image:
		found = exif_location(image)
		if found:
			return {"latitude": found[0], "longitude": found[1], "note": None}
		return stamped_location(image)


def exif_location(image):
	gps = image.getexif().get_ifd(0x8825)
	if not gps or 2 not in gps or 4 not in gps:
		return None

	def degrees(value, ref):
		d, m, s = (float(x) for x in value)
		return round((-1 if ref in ("S", "W") else 1) * (d + m / 60 + s / 3600), 6)

	return degrees(gps[2], gps.get(1)), degrees(gps[4], gps.get(3))


def stamped_location(image):
	empty = {"latitude": None, "longitude": None, "note": None}
	lines = ocr_lines(image)
	return parse_stamp("\n".join(lines)) if lines else empty


def ocr_lines(image):
	global _engine
	try:
		# 2026-11-30: numpy also optional (OCR is an optional install on Frappe Cloud)
		import numpy
		from rapidocr import RapidOCR
	except ImportError:
		return []

	if _engine is None:
		_engine = RapidOCR()
	result = _engine(numpy.array(image.convert("RGB")))
	return list(result.txts or [])


def ocr_boxes(image, width):
	"""2026-12-28: OCR text with its place [(x0, y_middle, x1, text)], the page scaled to `width` (read at full size)."""
	try:
		import numpy
		from PIL import ImageOps
		from rapidocr import RapidOCR
	except ImportError:
		return []  # 2026-12-28: OCR not installed - nothing read
	global _engine
	if _engine is None:
		_engine = RapidOCR()
	image = ImageOps.exif_transpose(image).convert("RGB")  # 2026-12-28: phone photos turned upright first
	scale = width / image.width  # 2026-12-28: same distances for every phone's photo size
	result = _engine(numpy.array(image))
	out = []
	for box, text in zip(result.boxes if result.boxes is not None else [], result.txts or []):
		xs, ys = [p[0] for p in box], [p[1] for p in box]
		out.append((min(xs) * scale, sum(ys) / len(ys) * scale, max(xs) * scale, text))
	return out


def parse_stamp(text):
	"""Latitude, longitude and note from the text printed on a geo-tagged photo."""
	lat = LAT_RE.search(text)
	lon = LON_RE.search(text)
	latitude = longitude = None
	if lat and lon:
		latitude, longitude = (float(m.group(1).replace(",", ".")) for m in (lat, lon))
	else:
		pair = PAIR_RE.search(text)
		if pair:
			latitude = float(pair.group(1)) * (-1 if pair.group(2).upper() == "S" else 1)
			longitude = float(pair.group(3)) * (-1 if pair.group(4).upper() == "W" else 1)
		else:
			bare = BARE_RE.search(text)  # 2026-12-03
			if bare:
				latitude, longitude = float(bare.group(1)), float(bare.group(2))
	if latitude is not None and not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
		latitude = longitude = None
	note = NOTE_RE.search(text)
	return {"latitude": latitude, "longitude": longitude, "note": note and note.group(1).strip()}
