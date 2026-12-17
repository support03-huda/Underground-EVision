# Last edited: 2026-12-17  (new: Site Projection report without the column-total row)
# 2026-12-17: user - "the column total at the bottom of Site Projection is of no use, remove it". The report file says
# add_total_row 0, but Frappe keeps a report's own add_total_row on update (frappe.modules.import_file.ignore_values),
# so the saved report is switched off here.
import frappe


def execute():
	if frappe.db.exists("Report", "Site Projection"):  # 2026-12-17: only when the report is on the site
		frappe.db.set_value("Report", "Site Projection", "add_total_row", 0, update_modified=False)  # 2026-12-17: no total row
