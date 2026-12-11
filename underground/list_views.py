# Last edited: 2026-12-10  (new: shared saved views on the main lists)
# Copyright (c) 2026, huda and contributors
"""2026-12-10: client - the lists should be easy: a few ready views for everyone (list sidebar -> Saved Filters),
instead of many filter boxes above the records. A view missing by its name is made on migrate; one already there
(even if edited) is left as it is."""

import json

import frappe

SAVED_VIEWS = {
	"UG Site": [
		("Active Sites", [["final_ug_status", "=", "Active"]]),
		("Past Stage SLA", [["final_ug_status", "=", "Active"], ["stage_overdue", "=", 1]]),
		("In Execution", [["current_stage", "=", "7 - Execution"]]),
		("On Hold", [["on_hold", "=", 1]]),
		("Completed", [["final_ug_status", "=", "Completed"]]),
	],
	"ROW Application": [
		("Permission Awaited", [["permission_status", "!=", "Received"]]),
		("Past SLA", [["sla_breached", "=", 1], ["permission_status", "!=", "Received"]]),
		("Permission Received", [["permission_status", "=", "Received"]]),
	],
	"Material Request": [
		("Open Requests", [["docstatus", "=", 1], ["status", "in", ["Pending", "Partially Ordered"]]]),
		("Drafts", [["docstatus", "=", 0]]),
	],
	"Stock Entry": [
		("Inward (Airtel Challan)", [["stock_entry_type", "=", "Material Receipt"]]),
		("Outward (Delivery Challan)", [["stock_entry_type", "=", "Material Transfer"]]),
		("Consumption", [["stock_entry_type", "=", "Material Issue"]]),
	],
	"UG Invoice": [
		("Waiting Approval", [["status", "=", "Pending Approval"]]),
		("Unpaid", [["docstatus", "=", 1], ["status", "not in", ["Paid", "Cancelled"]]]),
	],
}


def setup_saved_views():
	"""hooks after_migrate: the views above, for everyone (List Filter with no user)."""
	for doctype, views in SAVED_VIEWS.items():
		if not frappe.db.exists("DocType", doctype):
			continue
		for name, filters in views:
			if frappe.db.exists("List Filter", {"reference_doctype": doctype, "filter_name": name, "for_user": ("in", ["", None])}):
				continue
			frappe.get_doc({"doctype": "List Filter", "reference_doctype": doctype, "filter_name": name, "for_user": "",
			                "filters": json.dumps([[doctype, f, op, v, False] for f, op, v in filters])}).insert(ignore_permissions=True)
