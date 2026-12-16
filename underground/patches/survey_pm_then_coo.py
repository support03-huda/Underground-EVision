# Last edited: 2026-12-16  (new: survey approval PM -> COO - "Pending COO" also holds the stage)
# Copyright (c) 2026, huda and contributors

import frappe


def execute():
	# 2026-12-16: a survey waiting for the COO (after the PM) keeps the site's stage waiting, like "Pending" does
	value = frappe.db.get_single_value("UG Settings", "stage_hold_waiting_statuses") or ""
	lines = [v.strip() for v in value.splitlines() if v.strip()]
	if "Pending COO" not in lines:
		frappe.db.set_single_value("UG Settings", "stage_hold_waiting_statuses", "\n".join(lines + ["Pending COO"]))
