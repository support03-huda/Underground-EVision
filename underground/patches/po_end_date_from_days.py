# Last edited: 2026-12-26  (PO End Date of every site = PO Date + UG Settings -> PO End Date: Days After PO Date)
# Copyright (c) 2026, huda and contributors

import frappe  # 2026-12-26: database access
from frappe.utils import add_days, cint  # 2026-12-26: date + days, whole number

from underground.utils import get_setting  # 2026-12-26: the days come from UG Settings (default 180)


def execute():
	"""2026-12-26: user - "PO end date should be 180 days": the sites' PO End Date (was the latest line Need By) set to
	PO Date + the days in UG Settings; sites with no PO Date keep no end date."""
	days = cint(get_setting("po_end_days"))  # 2026-12-26: from UG Settings
	for name, start in frappe.get_all("UG Site", filters={"po_start_date": ["is", "set"]}, fields=["name", "po_start_date"],
	                                  as_list=True):  # 2026-12-26: every site with a PO Date
		frappe.db.set_value("UG Site", name, "po_end_date", add_days(start, days), update_modified=False)  # 2026-12-26
