# Last edited: 2026-12-31  (Employees: only the teams shown in Underground; 2026-12-14: Employees = Employee; ROW Application removed)
# Copyright (c) 2026, huda and contributors
"""Report Maker: any UG list (sites, POs, ROW, progress, material, cable, punch points, masters)
or any of the ready UG reports, with the columns, filters, sorting, grouping and totals the user
picks, with an optional bar / line / pie chart; previewed on screen and downloaded as Excel, PDF,
Word or CSV. Every row goes through the
user's normal permissions, so a Project Manager still gets only their own sites."""

import csv
import io
import json
import re

import frappe
from frappe import _
from frappe.model import no_value_fields, table_fields
from frappe.utils import cint, flt, fmt_money, format_datetime, formatdate, now_datetime, strip_html

# Lists: (label, doctype, parent doctype for child tables)
SOURCES = [
	("Sites", "UG Site", None),
	("Site PO Lines", "UG PO Line", "UG Site"),
	("Site ROW Authorities", "UG Site ROW Authority", "UG Site"),
	("Site Material (Received / Consumed)", "UG Site Material", "UG Site"),
	("Fibre Cable Laid (Cable ID, Readings)", "UG Site Cable", "UG Site"),
	("Depth Deviations", "UG Depth Deviation", "UG Site"),
	("Follow-ups with Airtel", "UG Followup Log", "UG Site"),
	("PO's", "Airtel PO", None),
	("PO Lines", "Airtel PO Line", "Airtel PO"),
	("Daily Progress", "UG Daily Progress", None),
	("Material Requests", "UG Material Request", None),
	("Material Request Items", "UG Material Request Item", "UG Material Request"),
	("Material Orders", "UG Material Order", None),
	("Inward (GRN)", "UG GRN", None),
	("Inward (GRN) Items", "UG GRN Item", "UG GRN"),
	("Material Order Items", "UG Material Order Item", "UG Material Order"),
	("Material Dispatches", "UG Material Dispatch", None),
	("Material Dispatch Items (Cable ID, Readings)", "UG Material Dispatch Item", "UG Material Dispatch"),
	("Punch Points", "UG Punch Point", None),
	("Invoices", "UG Invoice", None),
	("Invoice Lines", "UG Invoice Item", "UG Invoice"),
	("Invoice Payments", "UG Invoice Payment", "UG Invoice"),
	("ATC Certificates", "UG Billing Certificate", None),  # 2026-11-28
	("Payment Receipts", "UG Payment Receipt", None),
	("Payment Allocations", "UG Payment Allocation", "UG Payment Receipt"),
	("Employees", "Employee", None),  # 2026-12-14: UG Employee retired
	("Vendors", "UG Vendor", None),
	("Zones / Areas", "UG Zone", None),
]
REPORT_PREFIX = "report:"
NUMERIC = ("Int", "Float", "Currency", "Percent")
MAX_ROWS = 50000
PREVIEW_ROWS = 200
FORMATS = {
	"xlsx": ("xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
	"pdf": ("pdf", "application/pdf"),
	"doc": ("doc", "application/msword"),
	"csv": ("csv", "text/csv"),
}


# ------------------------------------------------------------ what can be reported
@frappe.whitelist()
def get_sources():
	lists = [
		{"value": doctype, "label": _(label)}
		for label, doctype, parent in SOURCES
		if frappe.has_permission(parent or doctype, "read")
	]
	reports = []
	for name in frappe.get_all("Report", {"module": "Underground", "disabled": 0}, pluck="name", order_by="name"):
		if frappe.get_doc("Report", name).is_permitted():
			reports.append({"value": REPORT_PREFIX + name, "label": _(name)})
	return {"lists": lists, "reports": reports}


def resolve(source):
	"""(label, doctype, parent) of a list source, after the read permission check."""
	for label, doctype, parent in SOURCES:
		if doctype == source:
			if not frappe.has_permission(parent or doctype, "read"):
				frappe.throw(_("Not permitted to read {0}.").format(_(parent or doctype)), frappe.PermissionError)
			return label, doctype, parent
	frappe.throw(_("Unknown report source {0}.").format(source))


def parent_title_field(parent):
	meta = frappe.get_meta(parent)
	return meta.title_field if meta.title_field and meta.title_field != "name" else None


@frappe.whitelist()
def get_fields(source):
	"""Columns that can be picked for a list source (a ready report's columns come from running it)."""
	if source.startswith(REPORT_PREFIX):
		return []
	_label, doctype, parent = resolve(source)
	meta = frappe.get_meta(doctype)
	# "default": ticked when the source is picked (ID plus the list-view columns).
	fields = []
	if parent:
		fields.append({"fieldname": "parent", "label": _(parent), "fieldtype": "Link", "options": parent, "default": 1})
		title = parent_title_field(parent)
		if title:
			label = frappe.get_meta(parent).get_label(title)
			fields.append({"fieldname": "parent_title", "label": f"{_(parent)}: {_(label)}", "fieldtype": "Data",
			               "default": 1})
	else:
		fields.append({"fieldname": "name", "label": _("ID"), "fieldtype": "Link", "options": doctype, "default": 1})
	for df in meta.fields:
		if df.fieldtype in no_value_fields or df.fieldtype in table_fields or df.hidden:
			continue
		fields.append({"fieldname": df.fieldname, "label": _(df.label or df.fieldname), "fieldtype": df.fieldtype,
		               "options": df.options, "default": df.in_list_view})
	if not parent:
		fields += [
			{"fieldname": "creation", "label": _("Created On"), "fieldtype": "Datetime"},
			{"fieldname": "modified", "label": _("Last Updated"), "fieldtype": "Datetime"},
		]
	return fields


# ------------------------------------------------------------ fetching rows
def parse(value, default):
	if value in (None, ""):
		return default
	return json.loads(value) if isinstance(value, str) else value


def fetch(source, columns=None, filters=None, order_by=None, sort_order="asc", limit=MAX_ROWS):
	"""(title, columns, rows) — columns as dicts, rows as dicts keyed by fieldname."""
	columns = parse(columns, [])
	filters = parse(filters, [] if not (source or "").startswith(REPORT_PREFIX) else {})
	if source.startswith(REPORT_PREFIX):
		return fetch_report(source[len(REPORT_PREFIX):], columns, filters, order_by, sort_order, limit)

	label, doctype, parent = resolve(source)
	allowed = {f["fieldname"]: f for f in get_fields(source)}
	columns = [c for c in columns if c in allowed] or [f for f in allowed if f not in ("creation", "modified")][:8]
	direction = "desc" if sort_order == "desc" else "asc"
	order = f"`tab{doctype}`.`{order_by}` {direction}" if order_by in allowed and order_by != "parent_title" else None
	query_fields = [c for c in columns if c != "parent_title"]
	if "parent_title" in columns and "parent" not in query_fields:
		query_fields.append("parent")

	if parent:
		parents = frappe.get_list(parent, pluck="name", limit_page_length=0)
		rows = []
		if parents:
			rows = frappe.get_all(
				doctype,
				filters=[*filters, [doctype, "parenttype", "=", parent], [doctype, "parent", "in", parents]],
				fields=query_fields,
				order_by=order or "parent asc, idx asc",
				limit_page_length=limit,
			)
		title = parent_title_field(parent)
		if "parent_title" in columns and title and rows:
			titles = dict(frappe.get_all(parent, {"name": ["in", list({r.parent for r in rows})]}, ["name", title],
			                             as_list=True))
			for row in rows:
				row["parent_title"] = titles.get(row.parent)
	else:
		if doctype == "Employee":  # 2026-12-31: only the teams shown in Underground
			from underground.employee_team import ug_team_filter  # 2026-12-31: Fiber Team, not the gas pipeline team

			filters = [*filters, *([doctype, k, *v] for k, v in ug_team_filter().items())]  # 2026-12-31
		rows = frappe.get_list(doctype, fields=query_fields, filters=filters, order_by=order or "creation desc",
		                       limit_page_length=limit)
	return _(label), [allowed[c] for c in columns], rows


def fetch_report(report_name, columns, filters, order_by, sort_order, limit):
	from frappe.desk.query_report import run

	report = frappe.get_doc("Report", report_name)
	if report.module != "Underground" or not report.is_permitted():
		frappe.throw(_("Not permitted to run report {0}.").format(report_name), frappe.PermissionError)
	result = run(report_name, filters=filters, ignore_prepared_report=True, are_default_filters=False)
	all_columns = [normalize_column(c) for c in result.get("columns") or []]
	frappe.flags.ug_report_columns = all_columns
	data = result.get("result") or []
	if result.get("add_total_row") and data and isinstance(data[-1], list | tuple):
		data = data[:-1]  # the report's own total row; ours is added on request
	rows = [
		frappe._dict(row) if isinstance(row, dict) else frappe._dict(zip([c["fieldname"] for c in all_columns], row))
		for row in data
	]
	picked = [c for c in all_columns if c["fieldname"] in columns] or all_columns
	if order_by in {c["fieldname"] for c in all_columns}:
		rows.sort(key=lambda r: sort_key(r.get(order_by)), reverse=sort_order == "desc")
	return _(report_name), picked, rows[:limit]


def normalize_column(column):
	if isinstance(column, str):  # "Label:Fieldtype/Options:Width"
		parts = column.split(":")
		fieldtype = (parts[1].split("/")[0] if len(parts) > 1 and parts[1] else "Data") or "Data"
		return {"fieldname": frappe.scrub(parts[0]), "label": parts[0], "fieldtype": fieldtype}
	fieldname = column.get("fieldname") or frappe.scrub(column.get("label") or "")
	return {"fieldname": fieldname, "label": column.get("label") or fieldname,
	        "fieldtype": column.get("fieldtype") or "Data", "options": column.get("options")}


def sort_key(value):
	if value is None or value == "":
		return (0, "")
	if isinstance(value, int | float):
		return (1, value)
	return (2, str(value).lower())


def pivot(columns, rows, group_by, pivot_by, pivot_value=None):
	"""Cross table: one row per Group By value, one column per Pivot value, each cell the count of
	rows (or the sum of the Pivot Value column), with a Total column."""
	by_name = {c["fieldname"]: c for c in columns}
	value_col = by_name.get(pivot_value) if pivot_value and by_name.get(pivot_value, {}).get("fieldtype") in NUMERIC else None
	keys = sorted({row.get(pivot_by) for row in rows}, key=sort_key)
	slot = {key: f"_p{i}" for i, key in enumerate(keys)}
	groups = {}
	for row in rows:
		g = row.get(group_by)
		group = groups.setdefault(g, {group_by: g, "_total": 0, **{f: 0 for f in slot.values()}})
		add = flt(row.get(value_col["fieldname"])) if value_col else 1
		group[slot[row.get(pivot_by)]] += add
		group["_total"] += add
	cell_type = value_col["fieldtype"] if value_col else "Int"
	columns = [by_name[group_by]] + [
		{"fieldname": slot[k], "label": str(k) if k not in (None, "") else _("(blank)"), "fieldtype": cell_type}
		for k in keys
	] + [{"fieldname": "_total", "label": _("Total"), "fieldtype": cell_type}]
	return columns, sorted(groups.values(), key=lambda g: sort_key(g[group_by]))


def shape(columns, rows, group_by=None, total_row=False, pivot_by=None, pivot_value=None):
	"""Group the rows (count and sums of the number columns), or pivot them, and add a total row if asked."""
	names = {c["fieldname"] for c in columns}
	if group_by in names and pivot_by in names and pivot_by != group_by:
		columns, rows = pivot(columns, rows, group_by, pivot_by, pivot_value)
	elif group_by and group_by in names:
		key_col = next(c for c in columns if c["fieldname"] == group_by)
		numeric = [c for c in columns if c["fieldtype"] in NUMERIC and c["fieldname"] != group_by]
		groups = {}
		for row in rows:
			key = row.get(group_by)
			group = groups.setdefault(key, {group_by: key, "_count": 0, **{c["fieldname"]: 0 for c in numeric}})
			group["_count"] += 1
			for c in numeric:
				group[c["fieldname"]] += flt(row.get(c["fieldname"]))
		columns = [key_col, {"fieldname": "_count", "label": _("Count"), "fieldtype": "Int"}] + [
			{**c, "label": _("Total {0}").format(c["label"])} for c in numeric
		]
		rows = sorted(groups.values(), key=lambda g: sort_key(g[group_by]))
	if total_row and rows:
		total = {c["fieldname"]: sum(flt(r.get(c["fieldname"])) for r in rows) for c in columns if c["fieldtype"] in NUMERIC}
		first = columns[0]["fieldname"]
		total[first] = _("Total")
		rows = [*rows, {**total, "_is_total": 1}]
	return columns, rows


def chart_data(columns, rows, chart_type, chart_value=None):
	"""Labels, series and caption for the chart, from the table as it will print (grouped or pivoted)."""
	from underground.report_chart import CHART_TYPES

	if chart_type not in CHART_TYPES:
		return None
	rows = [r for r in rows if not r.get("_is_total")]
	if not rows or len(columns) < 2:
		return None
	key = columns[0]
	numeric = [c for c in columns[1:] if c["fieldtype"] in NUMERIC]
	pivoted = any(c["fieldname"].startswith("_p") for c in columns)
	if pivoted:
		picked = [c for c in numeric if c["fieldname"] != "_total"]
	elif chart_value:
		picked = [c for c in numeric if c["fieldname"] == chart_value] or numeric[:1]
	elif any(c["fieldname"] == "_count" for c in numeric):
		picked = [c for c in numeric if c["fieldname"] == "_count"]
	else:
		picked = numeric
	if not picked:
		return {"error": _("A chart needs numbers: pick Group by (to count rows) or tick a number column.")}
	if chart_type in ("pie", "donut"):
		# a pie shows one series: the row totals of a pivot, else the first number column
		picked = [c for c in numeric if c["fieldname"] == "_total"] if pivoted else picked[:1]
	labels = [display(r.get(key["fieldname"]), key) for r in rows]
	series = [(c["label"], [flt(r.get(c["fieldname"])) for r in rows]) for c in picked]
	if chart_type in ("pie", "donut") and not any(v > 0 for v in series[0][1]):
		return {"error": _("Nothing above zero to show in a pie chart.")}
	if pivoted:
		caption = _("{0} by {1}").format(_("Count") if all(c["fieldtype"] == "Int" for c in picked) else _("Total"), key["label"])
	elif len(picked) == 1:
		caption = _("{0} by {1}").format(picked[0]["label"], key["label"])
	else:
		caption = _("By {0}").format(key["label"])
	return {"labels": labels, "series": series, "caption": caption, "label_header": key["label"]}


def chart_png(chart):
	from underground.report_chart import draw_png

	return draw_png(chart["type"], chart["labels"], chart["series"], chart["caption"])


def display(value, column):
	"""The value as text for PDF, Word and CSV."""
	if value is None or value == "":
		return ""
	if value == _("Total"):  # the total row's label, whatever the first column's type
		return value
	fieldtype = column.get("fieldtype")
	if fieldtype == "Check":
		return _("Yes") if cint(value) else _("No")
	if fieldtype == "Date":
		return formatdate(value)
	if fieldtype == "Datetime":
		return format_datetime(value)
	if fieldtype == "Currency":
		return fmt_money(value, precision=2)
	if fieldtype == "Float":
		return fmt_money(value, precision=3).rstrip("0").rstrip(".")
	if fieldtype == "Int":
		return str(cint(value)) if isinstance(value, int | float) else str(value)
	if fieldtype in ("Small Text", "Text", "Long Text", "Text Editor", "HTML Editor"):
		return strip_html(str(value)).strip()
	return str(value)


def describe_filters(source, filters):
	"""Readable filter lines for the top of the PDF / Word file."""
	filters = parse(filters, {})
	if source.startswith(REPORT_PREFIX):
		return [f"{frappe.unscrub(k)}: {v}" for k, v in (filters or {}).items() if v not in (None, "", 0)]
	_label, doctype, _parent = resolve(source)
	lines = []
	for f in filters or []:
		dt, field, op, value = (f + [None] * 4)[:4] if isinstance(f, list) else (None, None, None, None)
		if not field:
			continue
		label = frappe.get_meta(dt or doctype).get_label(field)
		value = ", ".join(map(str, value)) if isinstance(value, list) else value
		lines.append(f"{_(label)} {op} {value}")
	return lines


# ------------------------------------------------------------ preview and download
@frappe.whitelist()
def preview(source, columns=None, filters=None, order_by=None, sort_order="asc", group_by=None, total_row=0,
            pivot_by=None, pivot_value=None, chart_type=None, chart_value=None):
	from underground.report_chart import data_uri

	title, cols, rows = fetch(source, columns, filters, order_by, sort_order)
	cols, rows = shape(cols, rows, group_by, cint(total_row), pivot_by, pivot_value)
	chart = chart_data(cols, rows, chart_type, chart_value)
	chart_image = chart_error = None
	if chart and chart.get("error"):
		chart_error = chart["error"]
	elif chart:
		chart_image = data_uri(chart_png({**chart, "type": chart_type})[0])
	return {
		"chart": chart_image,
		"chart_error": chart_error,
		"title": title,
		"columns": cols,
		"rows": [[display(r.get(c["fieldname"]), c) for c in cols] for r in rows[:PREVIEW_ROWS]],
		"total": len(rows),
		"numeric": [c["fieldtype"] in NUMERIC for c in cols],
		"available": frappe.flags.get("ug_report_columns"),
	}


@frappe.whitelist()
def download(source, fmt="xlsx", columns=None, filters=None, order_by=None, sort_order="asc", group_by=None,
             total_row=0, title=None, pivot_by=None, pivot_value=None, chart_type=None, chart_value=None):
	from underground.access import check_download

	check_download()
	if fmt not in FORMATS:
		frappe.throw(_("Unknown file format {0}.").format(fmt))
	default_title, cols, rows = fetch(source, columns, filters, order_by, sort_order)
	cols, rows = shape(cols, rows, group_by, cint(total_row), pivot_by, pivot_value)
	title = (title or "").strip() or default_title
	stamp = now_datetime()
	subtitle = [
		_("Generated on {0} by {1}").format(format_datetime(stamp), frappe.utils.get_fullname()),
		_("Rows: {0}").format(len([r for r in rows if not r.get("_is_total")])),
		*[_("Filter: {0}").format(line) for line in describe_filters(source, filters)],
	]
	if group_by:
		subtitle.append(_("Grouped by {0}").format(cols[0]["label"]))
	if pivot_by and group_by:
		subtitle.append(_("Pivot: one column per {0}").format(frappe.unscrub(pivot_by)))
	headers = [c["label"] for c in cols]
	numeric = [c["fieldtype"] in NUMERIC for c in cols]
	text_rows = [[display(r.get(c["fieldname"]), c) for c in cols] for r in rows]
	chart = chart_data(cols, rows, chart_type, chart_value) if fmt != "csv" else None
	if chart and chart.get("error"):
		frappe.throw(chart["error"])
	png = chart_png({**chart, "type": chart_type}) if chart and fmt != "xlsx" else None

	if fmt == "xlsx":
		content = make_xlsx(title, headers, cols, rows)
		if chart:
			from underground.report_chart import add_to_xlsx

			content = add_to_xlsx(content, chart_type, chart["labels"], chart["series"], chart["caption"],
			                      chart["label_header"])
	elif fmt == "csv":
		buffer = io.StringIO()
		writer = csv.writer(buffer)
		writer.writerow(headers)
		writer.writerows(text_rows)
		content = buffer.getvalue().encode("utf-8-sig")
	elif fmt == "pdf":
		content = make_pdf(title, subtitle, headers, text_rows, numeric, png)
	else:
		content = make_word(title, subtitle, headers, text_rows, numeric, png)

	extension, _content_type = FORMATS[fmt]
	safe = re.sub(r"[^A-Za-z0-9]+", "_", title).strip("_") or "report"
	frappe.response.filename = f"{safe}_{stamp.strftime('%Y%m%d_%H%M')}.{extension}"
	frappe.response.filecontent = content
	frappe.response.type = "download"


@frappe.whitelist()
def chart_download(title, chart_type, labels, series, fmt="png", scope=None):
	"""One dashboard chart as a PNG, a one-page PDF or an Excel file with a native chart.
	`series` is [{name, values}] as the dashboard drew it."""
	from frappe.utils.xlsxutils import make_xlsx as frappe_xlsx

	from underground.access import check_download
	from underground.report_chart import CHART_TYPES, add_to_xlsx, draw_png, png_pdf_page

	check_download()
	if chart_type not in CHART_TYPES or fmt not in ("png", "pdf", "xlsx"):
		frappe.throw(_("Unknown chart or file type."))
	labels = [str(l) if l not in (None, "") else _("(blank)") for l in parse(labels, [])][:500]
	series = [
		(str(s.get("name") or _("Value")), [flt(v) for v in (s.get("values") or [])][: len(labels)])
		for s in parse(series, [])[:20]
	]
	series = [(name, values + [0] * (len(labels) - len(values))) for name, values in series]
	if not labels or not series:
		frappe.throw(_("The chart has no data."))
	if chart_type in ("pie", "donut") and not any(v > 0 for v in series[0][1]):
		frappe.throw(_("Nothing above zero to show in a pie chart."))
	title = (title or _("Chart")).strip()[:140]
	caption = f"{title} ({scope})" if scope else title
	stamp = now_datetime()
	if fmt == "xlsx":
		data = [[_("Label")] + [name for name, _v in series]] + [
			[label] + [values[i] for _n, values in series] for i, label in enumerate(labels)
		]
		sheet = re.sub(r"[\[\]:*?/\\]+", " ", title).strip()[:31] or "Data"
		content = add_to_xlsx(frappe_xlsx(data, sheet).getvalue(), chart_type, labels, series, caption, _("Label"))
	else:
		png, _size = draw_png(chart_type, labels, series, caption)
		content = png if fmt == "png" else png_pdf_page(
			png, _("UG Dashboard - {0}").format(format_datetime(stamp)), True)
	safe = re.sub(r"[^A-Za-z0-9]+", "_", title).strip("_") or "chart"
	frappe.response.filename = f"{safe}_{stamp.strftime('%Y%m%d_%H%M')}.{fmt}"
	frappe.response.filecontent = content
	frappe.response.type = "download"


def make_xlsx(title, headers, cols, rows):
	from frappe.utils.xlsxutils import make_xlsx as frappe_xlsx

	data = [headers]
	for row in rows:
		line = []
		for c in cols:
			value = row.get(c["fieldname"])
			if c["fieldtype"] in NUMERIC and value not in (None, "") and not isinstance(value, str):
				line.append(flt(value))
			else:
				line.append(display(value, c))
		data.append(line)
	sheet = re.sub(r"[\[\]:*?/\\]+", " ", title).strip()[:31] or "Report"  # characters Excel refuses
	return frappe_xlsx(data, sheet).getvalue()


def table_html(headers, rows, numeric):
	head = "".join(f"<th>{frappe.utils.escape_html(h)}</th>" for h in headers)
	body = "".join(
		"<tr>" + "".join(
			f'<td{" class=num" if is_num else ""}>{frappe.utils.escape_html(v)}</td>' for v, is_num in zip(row, numeric)
		) + "</tr>"
		for row in rows
	)
	return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


TABLE_CSS = """
body { font-family: Arial, Helvetica, sans-serif; font-size: 8pt; color: #1f2933; }
h1 { font-size: 14pt; color: #1D4E89; margin: 0 0 4pt; }
p.sub { color: #555; margin: 0 0 2pt; font-size: 8pt; }
div.chart { margin: 8pt 0 4pt; page-break-inside: avoid; }
table { border-collapse: collapse; width: 100%; margin-top: 8pt; }
th { background: #1D4E89; color: #fff; text-align: left; padding: 3pt 4pt; border: 0.5pt solid #1D4E89; }
td { padding: 3pt 4pt; border: 0.5pt solid #c8ccd4; vertical-align: top; }
tr:nth-child(even) td { background: #f2f5f9; }
td.num { text-align: right; }
thead { display: table-header-group; }
"""


def chart_img(png, max_width_mm, max_height_mm):
	"""<img> of the chart sized in mm, keeping its shape."""
	from underground.report_chart import data_uri

	data, (w, h) = png
	width = min(max_width_mm, max_height_mm * w / h)
	return f"<div class='chart'><img src='{data_uri(data)}' style='width:{width:.0f}mm'></div>"


def make_pdf(title, subtitle, headers, rows, numeric, png=None):
	"""WeasyPrint when the server has it working; otherwise the built-in table writer.
	`png` is (bytes, (width, height)) of a chart printed above the table."""
	orientation = "landscape" if len(headers) > 6 else "portrait"
	try:
		from weasyprint import HTML

		size = "A4 landscape" if orientation == "landscape" else "A4"
		chart = chart_img(png, 250 if orientation == "landscape" else 180, 160) if png else ""
		html = (
			f"<html><head><meta charset='utf-8'><style>@page {{ size: {size}; margin: 12mm; "
			f"@bottom-right {{ content: 'Page ' counter(page) ' of ' counter(pages); font-size: 7pt; color: #777; }} }}"
			f"{TABLE_CSS}</style></head><body><h1>{frappe.utils.escape_html(title)}</h1>"
			+ "".join(f"<p class='sub'>{frappe.utils.escape_html(s)}</p>" for s in subtitle)
			+ chart + table_html(headers, rows, numeric) + "</body></html>"
		)
		return HTML(string=html).write_pdf()
	except Exception:
		from underground.pdf_table import make_pdf as table_pdf

		content = table_pdf(title, subtitle, headers, rows, ["right" if n else "left" for n in numeric], orientation,
		                    footer=title)
		if png:
			from underground.report_chart import merge_pdfs, png_pdf_page

			content = merge_pdfs(png_pdf_page(png[0], title, orientation == "landscape"), content)
		return content


def make_word(title, subtitle, headers, rows, numeric, png=None):
	"""An HTML document Word opens as a .doc, landscape when the table is wide. With a chart it is
	saved as a web archive (MHT) so the picture travels inside the one file."""
	landscape = len(headers) > 6
	page = "size: 841.9pt 595.3pt; mso-page-orientation: landscape;" if landscape else "size: 595.3pt 841.9pt;"
	chart = ""
	if png:
		w, h = png[1]
		width = min(960 if landscape else 640, (560 if landscape else 860) * w / h)
		chart = f"<p><img src='file:///C:/chart.png' width='{width:.0f}' height='{width * h / w:.0f}'></p>"
	html = (
		"<html xmlns:o='urn:schemas-microsoft-com:office:office' xmlns:w='urn:schemas-microsoft-com:office:word' "
		"xmlns='http://www.w3.org/TR/REC-html40'><head><meta charset='utf-8'>"
		f"<title>{frappe.utils.escape_html(title)}</title><style>@page Section1 {{ {page} margin: 36pt; }} "
		f"div.Section1 {{ page: Section1; }} {TABLE_CSS}</style></head><body><div class='Section1'>"
		f"<h1>{frappe.utils.escape_html(title)}</h1>"
		+ "".join(f"<p class='sub'>{frappe.utils.escape_html(s)}</p>" for s in subtitle)
		+ chart + table_html(headers, rows, numeric) + "</div></body></html>"
	)
	if not png:
		return html.encode("utf-8")
	from underground.report_chart import word_mht

	return word_mht(html, png[0])


# ------------------------------------------------------------ saved reports
@frappe.whitelist()
def get_templates():
	"""The user's own saved reports and everyone's public ones."""
	return frappe.get_all(
		"UG Report Template",
		filters=[["owner", "=", frappe.session.user]],
		fields=["name", "template_name", "source", "config", "is_public", "owner"],
		order_by="template_name asc",
	) + frappe.get_all(
		"UG Report Template",
		filters=[["is_public", "=", 1], ["owner", "!=", frappe.session.user]],
		fields=["name", "template_name", "source", "config", "is_public", "owner"],
		order_by="template_name asc",
	)


@frappe.whitelist()
def save_template(template_name, source, config, is_public=0, name=None):
	template_name = (template_name or "").strip()
	if not template_name:
		frappe.throw(_("Give the report a name."))
	if source.startswith(REPORT_PREFIX):
		if not frappe.get_doc("Report", source[len(REPORT_PREFIX):]).is_permitted():
			frappe.throw(_("Not permitted."), frappe.PermissionError)
	else:
		resolve(source)
	values = {"template_name": template_name, "source": source,
	          "config": config if isinstance(config, str) else json.dumps(config), "is_public": cint(is_public)}
	if name and frappe.db.exists("UG Report Template", name):
		doc = frappe.get_doc("UG Report Template", name)
		doc.check_permission("write")
		doc.update(values)
		doc.save()
	else:
		doc = frappe.get_doc({"doctype": "UG Report Template", **values}).insert()
	return doc.name


@frappe.whitelist()
def delete_template(name):
	frappe.delete_doc("UG Report Template", name)
