# Last edited: 2026-12-19  (new: Approved On filled for ROW budgets already approved)
"""2026-12-19: user - "in ROW budget add the date and time when it gets approved". Budgets approved before the field existed
get the CFO's decision time (the final approval)."""

import frappe


def execute():
	frappe.reload_doc("underground", "doctype", "ug_row_budget")  # 2026-12-19: new field approved_on
	for b in frappe.get_all("UG ROW Budget", filters={"status": "Approved", "approved_on": ["is", "not set"]},
	                        fields=["name", "cfo_on", "modified"]):  # 2026-12-19: approved, no date yet
		frappe.db.set_value("UG ROW Budget", b.name, "approved_on", b.cfo_on or b.modified, update_modified=False)  # 2026-12-19
