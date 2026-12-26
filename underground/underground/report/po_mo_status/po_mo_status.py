# Last edited: 2026-12-26  (PO MO Status: one row per site PO - is the Mobilization (MO) PO attached; counts on top)
# Copyright (c) 2026, huda and contributors
"""2026-12-26: user - "a report: in the POs, MO attached or not - the POs in which MO is available"."""

import frappe  # 2026-12-26: database access
from frappe import _  # 2026-12-26: translations
from frappe.utils import flt  # 2026-12-26: numbers

from underground.utils import site_filters  # 2026-12-26: the same Zone / PM / Work Type filters as the other site reports


def execute(filters=None):
	"""2026-12-26: rows, columns and the Attached / Not Attached counts."""
	filters = frappe._dict(filters or {})
	conditions = site_filters(filters)  # 2026-12-26: zone, district, PM, work type
	conditions["po_number"] = ["is", "set"]  # 2026-12-26: only sites that have a PO
	conditions["is_mobilization"] = 0  # 2026-12-26: a Mobilization site is itself the MO, not a PO that needs one
	sites = frappe.get_list("UG Site", filters=conditions, order_by="po_start_date desc", fields=[
		"name", "node_id", "po_number", "po_start_date", "po_end_date", "work_type", "zone", "po_amount",
		"mo_po_copy", "mo_po_number", "mo_po_date", "mo_po_amount"])
	# 2026-12-26: an MO can also come as Mobilization lines on the site's own PO
	mo_lines = {}
	for r in frappe.get_all("UG PO Line", filters={"parenttype": "UG Site", "parent": ["in", [s.name for s in sites] or [""]],
	                                               "scope": "Mobilization", "superseded": 0},
	                        fields=["parent", "airtel_po", "qty", "rate"]):  # 2026-12-26: summed here (v16: no sum() in fields)
		line = mo_lines.setdefault(r.parent, frappe._dict(airtel_po=r.airtel_po, amount=0))
		line.amount += flt(r.qty) * flt(r.rate)
	data = []
	for s in sites:
		line = mo_lines.get(s.name)
		attached = bool(s.mo_po_copy or s.mo_po_number or line)  # 2026-12-26: own MO PO, or MO lines on the PO
		s.update({
			"mo_status": _("Attached") if attached else _("Not Attached"),
			"mo_po_number": s.mo_po_number or (line and line.airtel_po) or None,
			"mo_po_amount": flt(s.mo_po_amount) or (line and flt(line.amount)) or None,
		})
		if not filters.mo_status or filters.mo_status == s.mo_status or _(filters.mo_status) == s.mo_status:
			data.append(s)
	yes = sum(1 for s in sites if s.mo_status == _("Attached"))  # 2026-12-26: counts over the filtered sites
	summary = [
		{"label": _("POs"), "value": len(sites), "indicator": "Blue", "datatype": "Int"},
		{"label": _("MO Attached"), "value": yes, "indicator": "Green", "datatype": "Int"},
		{"label": _("MO Not Attached"), "value": len(sites) - yes, "indicator": "Red", "datatype": "Int"},
	]
	return [{**c, "label": _(c["label"])} for c in COLUMNS], data, None, None, summary


def col(fieldname, label, fieldtype="Data", width=120, options=None):
	"""2026-12-26: one report column."""
	return {"fieldname": fieldname, "label": label, "fieldtype": fieldtype, "width": width, "options": options}


COLUMNS = [  # 2026-12-26: the report's columns
	col("name", "Site", "Link", 140, "UG Site"),
	col("node_id", "Node ID", width=130),
	col("po_number", "PO No", width=110),
	col("po_start_date", "PO Date", "Date", 100),
	col("po_end_date", "PO End Date", "Date", 100),
	col("work_type", "Work Type", width=100),
	col("zone", "Area", width=100),
	col("po_amount", "PO Amount", "Currency", 120, "INR"),
	col("mo_status", "MO", width=110),
	col("mo_po_number", "MO PO No", width=110),
	col("mo_po_date", "MO PO Date", "Date", 100),
	col("mo_po_amount", "MO Amount", "Currency", 120, "INR"),
]
