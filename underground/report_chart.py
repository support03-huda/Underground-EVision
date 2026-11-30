# Last edited: 2026-11-19
# Copyright (c) 2026, huda and contributors
"""Charts for Report Maker: drawn with Pillow as a PNG (preview, PDF and Word) and added to the
Excel file as a native Excel chart. Input is plain labels and series, so it knows nothing of Frappe."""

import base64
import io
import math

CHART_TYPES = ("bar", "hbar", "stacked", "line", "pie", "donut")
# Categorical slots in fixed order (validated for colour-blind separation).
COLORS = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
OTHER = "#9a9a93"
INK = "#1f1f1d"
INK_2 = "#55554f"
GRID = "#e1e0d9"
BASE = "#c3c2b7"
S = 2  # drawn at twice the size, shown at half
W = 800 * S


def font(size):
	from PIL import ImageFont

	try:
		return ImageFont.load_default(size=size * S)
	except Exception:
		return ImageFont.load_default()


def text_size(draw, text, f):
	box = draw.textbbox((0, 0), text, font=f)
	return box[2] - box[0], box[3] - box[1]


def fit(draw, text, f, width):
	text = str(text)
	if text_size(draw, text, f)[0] <= width:
		return text
	while len(text) > 1 and text_size(draw, text + "...", f)[0] > width:
		text = text[:-1]
	return text + "..."


def short_number(value):
	"""1,250 / 12.5K / 3.4L / 2.1Cr — Indian style for axis ticks."""
	v = abs(value)
	sign = "-" if value < 0 else ""
	for limit, suffix in ((1e7, "Cr"), (1e5, "L"), (1e3, "K")):
		if v >= limit:
			return f"{sign}{v / limit:.1f}".rstrip("0").rstrip(".") + suffix
	return f"{sign}{v:,.2f}".rstrip("0").rstrip(".")


def full_number(value):
	return f"{value:,.2f}".rstrip("0").rstrip(".")


def nice_ticks(low, high, count=5):
	if high == low:
		high = low + 1
	raw = (high - low) / count
	power = 10 ** math.floor(math.log10(raw))
	step = next(m * power for m in (1, 2, 2.5, 5, 10) if m * power >= raw)
	start = math.floor(low / step) * step
	ticks = []
	value = start
	while value < high + step * 0.5:
		ticks.append(round(value, 10))
		value += step
	return ticks


def color(i, name=None):
	return OTHER if name == "Other" else COLORS[i % len(COLORS)]


# ------------------------------------------------------------ shaping
def limit(chart_type, labels, series):
	"""Fold extra series into "Other", keep pie to 8 slices, cap points. Returns (labels, series, note)."""
	note = ""
	series = [(name, [float(v or 0) for v in values]) for name, values in series]
	if chart_type in ("pie", "donut"):
		name, values = series[0]
		pairs = sorted(((v, l) for l, v in zip(labels, values) if v > 0), reverse=True)
		if len(pairs) > 8:
			rest = sum(v for v, _l in pairs[7:])
			pairs = pairs[:7] + [(rest, "Other")]
		return [l for _v, l in pairs], [(name, [v for v, _l in pairs])], note
	if len(series) > 8:
		rest = [sum(v[i] for _n, v in series[7:]) for i in range(len(labels))]
		series = series[:7] + [("Other", rest)]
	cap = 300 if chart_type == "line" else 40
	if len(labels) > cap:
		note = f"First {cap} of {len(labels)} shown"
		labels = labels[:cap]
		series = [(n, v[:cap]) for n, v in series]
	return labels, series, note


# ------------------------------------------------------------ PNG
def draw_png(chart_type, labels, series, caption=""):
	"""PNG bytes of the chart, plus (width, height) at display size."""
	from PIL import Image, ImageDraw

	labels = [str(l) if l not in (None, "") else "(blank)" for l in labels]
	labels, series, note = limit(chart_type, labels, series)
	if chart_type == "bar" and labels:
		probe = ImageDraw.Draw(Image.new("RGB", (10, 10)))
		widest = max(text_size(probe, l, font(11))[0] for l in labels)
		if widest > (W - 160 * S) / len(labels) - 6 * S:
			chart_type = "hbar"  # names too long to sit under the bars
	if chart_type in ("pie", "donut"):
		height = 380 * S
	elif chart_type == "hbar":
		row = max(22, 12 * len(series) + 10) * S
		height = 110 * S + row * len(labels)
	else:
		height = 400 * S
	image = Image.new("RGB", (W, height), "white")
	draw = ImageDraw.Draw(image)
	top = 16 * S
	if caption:
		draw.text((16 * S, top), fit(draw, caption, font(14), W - 32 * S), font=font(14), fill=INK)
		top += 26 * S
	if note:
		draw.text((16 * S, top), note, font=font(10), fill=INK_2)
		top += 18 * S
	if chart_type in ("pie", "donut"):
		draw_pie(draw, labels, series[0][1], top, height, chart_type == "donut")
	else:
		if len(series) > 1:
			top = draw_legend(draw, [n for n, _v in series], top)
		if chart_type == "hbar":
			draw_hbar(draw, labels, series, top, height)
		else:
			draw_columns(draw, labels, series, top, height, chart_type)
	image = image.crop((0, 0, W, height))
	out = io.BytesIO()
	image.save(out, "PNG", optimize=True)
	return out.getvalue(), (W // S, height // S)


def draw_legend(draw, names, top):
	f = font(11)
	x = 16 * S
	for i, name in enumerate(names):
		w = text_size(draw, name, f)[0] + 30 * S
		if x + w > W - 16 * S:
			x = 16 * S
			top += 20 * S
		draw.rounded_rectangle((x, top + 2 * S, x + 12 * S, top + 14 * S), radius=2 * S, fill=color(i, name))
		draw.text((x + 17 * S, top), name, font=f, fill=INK)
		x += w
	return top + 28 * S


def bar(draw, box, fill, rounded_end):
	"""A bar with a 4px rounded data end and a square end on the baseline."""
	x0, y0, x1, y1 = box
	if x1 - x0 < 1 or y1 - y0 < 1:
		return
	r = min(4 * S, int((x1 - x0) / 2), int((y1 - y0) / 2))
	if r < 1:
		draw.rectangle(box, fill=fill)
		return
	draw.rounded_rectangle(box, radius=r, fill=fill)
	if rounded_end == "top":
		draw.rectangle((x0, y1 - r, x1, y1), fill=fill)
	elif rounded_end == "bottom":
		draw.rectangle((x0, y0, x1, y0 + r), fill=fill)
	elif rounded_end == "right":
		draw.rectangle((x0, y0, x0 + r, y1), fill=fill)
	elif rounded_end == "left":
		draw.rectangle((x1 - r, y0, x1, y1), fill=fill)
	else:
		draw.rectangle(box, fill=fill)


def value_range(series, stacked):
	if stacked:
		n = len(series[0][1])
		highs = [sum(max(v[i], 0) for _n, v in series) for i in range(n)]
		lows = [sum(min(v[i], 0) for _n, v in series) for i in range(n)]
		return min(lows + [0]), max(highs + [0])
	values = [x for _n, v in series for x in v]
	return min(values + [0]), max(values + [0])


def draw_columns(draw, labels, series, top, height, chart_type):
	f = font(11)
	stacked = chart_type == "stacked"
	low, high = value_range(series, stacked)
	ticks = nice_ticks(low, high)
	low, high = ticks[0], ticks[-1]
	left = max(text_size(draw, short_number(t), f)[0] for t in ticks) + 26 * S
	right = W - 16 * S
	bottom = height - 30 * S
	plot_top = top + 6 * S

	def y(v):
		return bottom - (v - low) / (high - low) * (bottom - plot_top)

	for t in ticks:
		draw.line((left, y(t), right, y(t)), fill=GRID, width=1)
		tw, th = text_size(draw, short_number(t), f)
		draw.text((left - 8 * S - tw, y(t) - th / 2 - 2 * S), short_number(t), font=f, fill=INK_2)
	zero = y(0)
	n = len(labels)
	slot = (right - left) / max(n, 1)
	# x labels: every k-th so they do not overlap
	widest = max(text_size(draw, l, f)[0] for l in labels) if labels else 0
	every = max(1, math.ceil((widest + 8 * S) / slot))
	for i, label in enumerate(labels):
		if i % every:
			continue
		text = fit(draw, label, f, slot * every - 4 * S)
		tw = text_size(draw, text, f)[0]
		cx = left + slot * (i + 0.5)
		draw.text((cx - tw / 2, bottom + 8 * S), text, font=f, fill=INK_2)

	if chart_type == "line":
		markers = n <= 40
		for si, (name, values) in enumerate(series):
			c = color(si, name)
			points = [(left + slot * (i + 0.5), y(v)) for i, v in enumerate(values)]
			if len(points) > 1:
				draw.line(points, fill=c, width=2 * S, joint="curve")
			if markers:
				for px, py in points:
					r = 4 * S
					draw.ellipse((px - r - S, py - r - S, px + r + S, py + r + S), fill="white")
					draw.ellipse((px - r, py - r, px + r, py + r), fill=c)
	else:
		group = slot * 0.72
		gap = 2 * S
		if stacked:
			width = min(group, 44 * S)
			for i in range(n):
				cx = left + slot * (i + 0.5)
				up = down = 0.0
				last_up = max((si for si, (_n, v) in enumerate(series) if v[i] > 0), default=-1)
				last_down = max((si for si, (_n, v) in enumerate(series) if v[i] < 0), default=-1)
				for si, (name, values) in enumerate(series):
					v = values[i]
					if not v:
						continue
					if v > 0:
						y0, y1 = y(up + v), y(up)
						up += v
						end = "top" if si == last_up else None
					else:
						y0, y1 = y(down), y(down + v)
						down += v
						end = "bottom" if si == last_down else None
					inner = (y0, y1 - gap) if v > 0 and up - v > 0 else (y0, y1)
					bar(draw, (cx - width / 2, inner[0], cx + width / 2, inner[1]), color(si, name), end)
		else:
			k = len(series)
			width = min((group - gap * (k - 1)) / k, 36 * S)
			total = width * k + gap * (k - 1)
			for i in range(n):
				x = left + slot * (i + 0.5) - total / 2
				for si, (name, values) in enumerate(series):
					v = values[i]
					if v >= 0:
						bar(draw, (x, y(v), x + width, zero), color(si, name), "top")
					else:
						bar(draw, (x, zero, x + width, y(v)), color(si, name), "bottom")
					if k == 1 and n <= 20 and v:
						text = short_number(v)
						tw, th = text_size(draw, text, f)
						if tw <= slot:
							ty = y(v) - th - 8 * S if v >= 0 else y(v) + 4 * S
							draw.text((x + width / 2 - tw / 2, ty), text, font=f, fill=INK)
					x += width + gap
	draw.line((left, zero, right, zero), fill=BASE, width=S)


def draw_hbar(draw, labels, series, top, height):
	f = font(11)
	low, high = value_range(series, False)
	ticks = nice_ticks(low, high)
	low, high = ticks[0], ticks[-1]
	label_w = min(max(text_size(draw, l, f)[0] for l in labels), int(W * 0.32)) + 12 * S
	left = 16 * S + label_w
	right = W - 56 * S
	bottom = height - 30 * S
	plot_top = top + 4 * S
	n = len(labels)
	row = (bottom - plot_top) / max(n, 1)

	def x(v):
		return left + (v - low) / (high - low) * (right - left)

	for t in ticks:
		draw.line((x(t), plot_top, x(t), bottom), fill=GRID, width=1)
		tw = text_size(draw, short_number(t), f)[0]
		draw.text((x(t) - tw / 2, bottom + 8 * S), short_number(t), font=f, fill=INK_2)
	k = len(series)
	gap = 2 * S
	thick = min((row * 0.72 - gap * (k - 1)) / k, 18 * S)
	total = thick * k + gap * (k - 1)
	zero = x(0)
	for i, label in enumerate(labels):
		cy = plot_top + row * (i + 0.5)
		text = fit(draw, label, f, label_w - 12 * S)
		tw, th = text_size(draw, text, f)
		draw.text((left - 10 * S - tw, cy - th / 2 - 2 * S), text, font=f, fill=INK)
		yy = cy - total / 2
		for si, (name, values) in enumerate(series):
			v = values[i]
			if v >= 0:
				bar(draw, (zero, yy, x(v), yy + thick), color(si, name), "right")
			else:
				bar(draw, (x(v), yy, zero, yy + thick), color(si, name), "left")
			if k == 1 and v:
				vt = short_number(v)
				vw, vh = text_size(draw, vt, f)
				tx = x(v) + 6 * S if v >= 0 else x(v) - 6 * S - vw
				draw.text((tx, yy + thick / 2 - vh / 2 - 2 * S), vt, font=f, fill=INK)
			yy += thick + gap
	draw.line((zero, plot_top, zero, bottom), fill=BASE, width=S)


def draw_pie(draw, labels, values, top, height, donut):
	f = font(11)
	total = sum(values) or 1
	size = min(height - top - 20 * S, 300 * S)
	cx0 = 40 * S
	cy0 = top + (height - top - size) / 2 - 4 * S
	box = (cx0, cy0, cx0 + size, cy0 + size)
	start = -90.0
	for i, (label, v) in enumerate(zip(labels, values)):
		sweep = v / total * 360
		draw.pieslice(box, start, start + sweep, fill=color(i, label), outline="white", width=2 * S)
		start += sweep
	if donut:
		hole = size * 0.22
		cx, cy = cx0 + size / 2, cy0 + size / 2
		draw.ellipse((cx - size / 2 + hole, cy - size / 2 + hole, cx + size / 2 - hole, cy + size / 2 - hole), fill="white")
		text = short_number(total)
		big = font(20)
		tw, th = text_size(draw, text, big)
		draw.text((cx - tw / 2, cy - th / 2 - 8 * S), text, font=big, fill=INK)
		sw = text_size(draw, "Total", f)[0]
		draw.text((cx - sw / 2, cy + 10 * S), "Total", font=f, fill=INK_2)
	lx = cx0 + size + 48 * S
	ly = cy0 + max(0, (size - len(labels) * 26 * S) / 2)
	for i, (label, v) in enumerate(zip(labels, values)):
		draw.rounded_rectangle((lx, ly + 3 * S, lx + 12 * S, ly + 15 * S), radius=2 * S, fill=color(i, label))
		name = fit(draw, label, f, W - lx - 200 * S)
		draw.text((lx + 18 * S, ly), name, font=f, fill=INK)
		text = f"{full_number(v)}  ({v / total * 100:.1f}%)"
		tw = text_size(draw, text, f)[0]
		draw.text((min(W - 24 * S, lx + 440 * S) - tw, ly), text, font=f, fill=INK_2)
		ly += 26 * S


def data_uri(png):
	return "data:image/png;base64," + base64.b64encode(png).decode()


# ------------------------------------------------------------ Excel
def add_to_xlsx(xlsx, chart_type, labels, series, caption, label_header):
	"""The workbook with a "Chart" sheet: the chart's numbers and a native Excel chart beside them."""
	from openpyxl import load_workbook
	from openpyxl.chart import BarChart, DoughnutChart, LineChart, PieChart, Reference
	from openpyxl.chart.label import DataLabelList
	from openpyxl.chart.series import DataPoint

	labels = [str(l) if l not in (None, "") else "(blank)" for l in labels]
	labels, series, _note = limit(chart_type, labels, series)
	book = load_workbook(io.BytesIO(xlsx))
	sheet = book.create_sheet("Chart")
	sheet.append([label_header] + [name for name, _v in series])
	for i, label in enumerate(labels):
		sheet.append([label] + [values[i] for _n, values in series])
	sheet.column_dimensions["A"].width = min(max([len(label_header)] + [len(l) for l in labels]) + 2, 40)
	n = len(labels)
	categories = Reference(sheet, min_col=1, min_row=2, max_row=n + 1)
	data = Reference(sheet, min_col=2, max_col=len(series) + 1, min_row=1, max_row=n + 1)

	if chart_type in ("pie", "donut"):
		chart = DoughnutChart() if chart_type == "donut" else PieChart()
		chart.add_data(data, titles_from_data=True)
		chart.set_categories(categories)
		for i, label in enumerate(labels):
			point = DataPoint(idx=i)
			point.graphicalProperties.solidFill = color(i, label)[1:]
			point.graphicalProperties.line.solidFill = "FFFFFF"
			chart.series[0].dPt.append(point)
		chart.dataLabels = DataLabelList()
		chart.dataLabels.showPercent = True
	else:
		chart = LineChart() if chart_type == "line" else BarChart()
		if chart_type != "line":
			chart.type = "bar" if chart_type == "hbar" else "col"
			chart.gapWidth = 60
			if chart_type == "stacked":
				chart.grouping = "stacked"
				chart.overlap = 100
		chart.add_data(data, titles_from_data=True)
		chart.set_categories(categories)
		for i, s in enumerate(chart.series):
			c = color(i, series[i][0])[1:]
			if chart_type == "line":
				s.graphicalProperties.line.solidFill = c
				s.graphicalProperties.line.width = 22000
				s.smooth = False
			else:
				s.graphicalProperties.solidFill = c
				s.graphicalProperties.line.solidFill = c
		if len(series) == 1:
			chart.legend = None
		else:
			chart.legend.position = "b"
		chart.x_axis.delete = False
		chart.y_axis.delete = False
	chart.title = caption or None
	chart.width = 24
	chart.height = max(12, min(0.6 * n + 3, 40)) if chart_type == "hbar" else 12
	sheet.add_chart(chart, sheet.cell(row=1, column=len(series) + 3).coordinate)
	book.active = book.index(sheet)
	out = io.BytesIO()
	book.save(out)
	return out.getvalue()


# ------------------------------------------------------------ PDF without WeasyPrint
def png_pdf_page(png, title, landscape=True):
	"""A one-page A4 PDF with the chart image (used before the table pages)."""
	from PIL import Image, ImageDraw

	dpi = 150
	size = (1754, 1240) if landscape else (1240, 1754)
	page = Image.new("RGB", size, "white")
	draw = ImageDraw.Draw(page)
	margin = 70
	draw.text((margin, margin), title, font=font(14), fill=INK)
	chart = Image.open(io.BytesIO(png)).convert("RGB")
	room = (size[0] - 2 * margin, size[1] - 2 * margin - 60)
	scale = min(room[0] / chart.width, room[1] / chart.height, 1)
	chart = chart.resize((int(chart.width * scale), int(chart.height * scale)), Image.LANCZOS)
	page.paste(chart, (margin, margin + 60))
	out = io.BytesIO()
	page.save(out, "PDF", resolution=dpi)
	return out.getvalue()


def merge_pdfs(*parts):
	from pypdf import PdfReader, PdfWriter

	writer = PdfWriter()
	for part in parts:
		for p in PdfReader(io.BytesIO(part)).pages:
			writer.add_page(p)
	out = io.BytesIO()
	writer.write(out)
	return out.getvalue()


# ------------------------------------------------------------ Word (.doc as MHTML so the image travels inside)
def word_mht(html, png):
	boundary = "----=_UGReportPart"
	html_b64 = base64.encodebytes(html.encode("utf-8")).decode()
	png_b64 = base64.encodebytes(png).decode()
	return (
		"MIME-Version: 1.0\r\n"
		f'Content-Type: multipart/related; boundary="{boundary}"; type="text/html"\r\n\r\n'
		f"--{boundary}\r\n"
		'Content-Type: text/html; charset="utf-8"\r\n'
		"Content-Transfer-Encoding: base64\r\n"
		"Content-Location: file:///C:/report.htm\r\n\r\n"
		f"{html_b64}\r\n"
		f"--{boundary}\r\n"
		"Content-Type: image/png\r\n"
		"Content-Transfer-Encoding: base64\r\n"
		"Content-Location: file:///C:/chart.png\r\n\r\n"
		f"{png_b64}\r\n"
		f"--{boundary}--\r\n"
	).encode("utf-8")
