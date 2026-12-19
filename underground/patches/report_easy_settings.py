# Last edited: 2026-12-18  (new: starting values of the report switches in UG Settings)
"""2026-12-18: user - "make all the reports easy and better": columns fit their text, widest column, column search row.
Starting values come from utils.SETTINGS_DEFAULTS; changed later in UG Settings, never in code."""

import frappe


def execute():
	from underground.utils import SETTINGS_DEFAULTS
	frappe.reload_doc("underground", "doctype", "ug_settings")  # 2026-12-18: the new fields
	# 2026-12-18: new fields, so this one-time patch sets them (an unset tick box reads 0, not empty - no "keep" check)
	for field in ("report_fit_columns", "report_col_max_width", "report_column_search", "report_column_totals"):  # 2026-12-18: each new switch
		frappe.db.set_single_value("UG Settings", field, SETTINGS_DEFAULTS[field])
