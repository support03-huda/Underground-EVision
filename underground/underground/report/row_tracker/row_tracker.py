# Last edited: 2026-12-12  (ROW Application removed: one line per row of the sites' ROW tables, with its documents and stage)
# Copyright (c) 2026, huda and contributors
"""ROW Tracker - one line per authority row of the sites' ROW tables (UG Site, ROW tab): documents, dates and stage."""

import frappe
from frappe import _

from underground.dashboard import ROW_STAGES, site_row_rows
from underground.utils import filtered_sites


def execute(filters=None):
	filters = frappe._dict(filters or {})
	sites = filtered_sites(filters)
	if sites is None:
		sites = frappe.get_list("UG Site", filters={"row_required": ["!=", "No"]}, pluck="name")
	rows = site_row_rows(sites)
	if filters.authority_type:
		rows = [r for r in rows if r.authority_type == filters.authority_type]
	if filters.stage:
		rows = [r for r in rows if r.stage == filters.stage]
	order = {s: i for i, s in enumerate(ROW_STAGES)}
	rows.sort(key=lambda r: (order.get(r.stage, 0), r.label))
	for r in rows:
		r.ug_site, r.node_id = r.parent, r.label
	return get_columns(), rows


def get_columns():
	return [
		{"fieldname": "ug_site", "label": _("Site"), "fieldtype": "Link", "options": "UG Site", "width": 140},
		{"fieldname": "node_id", "label": _("Node ID"), "fieldtype": "Data", "width": 120},
		{"fieldname": "authority_type", "label": _("Type"), "fieldtype": "Data", "width": 100},
		{"fieldname": "row_authority", "label": _("Authority"), "fieldtype": "Link", "options": "ROW Authority", "width": 170},
		{"fieldname": "stage", "label": _("Stage"), "fieldtype": "Data", "width": 150},
		{"fieldname": "application_pdf", "label": _("Application"), "fieldtype": "Data", "width": 140},
		{"fieldname": "demand_note_pdf", "label": _("Demand Note"), "fieldtype": "Data", "width": 140},
		{"fieldname": "demand_note_received_date", "label": _("DN Received"), "fieldtype": "Date", "width": 105},
		{"fieldname": "demand_note_paid_date", "label": _("DN Paid"), "fieldtype": "Date", "width": 105},
		{"fieldname": "permission_received", "label": _("Permission Received"), "fieldtype": "Check", "width": 100},
	]
