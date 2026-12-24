# Last edited: 2026-12-24  (new: existing vendor rates move from the survey length to the PO / LA PO length)
import frappe  # 2026-12-24: database access
from frappe.utils import flt  # 2026-12-24: safe numbers

from underground.vendor_billing import po_length, site_data  # 2026-12-24: the same rule the form uses


def execute():
	"""2026-12-24: user - "use PO length, LA PO length if there": PO Length, Total Length and the projected / ROW cost of
	every vendor rate worked out again from the site's PO (no save - approval status and payments untouched)."""
	frappe.reload_doc("underground", "doctype", "ug_vendor_commercial")  # 2026-12-24: new label before the update
	for d in frappe.get_all("UG Vendor Commercial", fields=["name", "site", "extn_length", "vendor_rate", "approved_rate",
	                                                         "approval_status", "row_rate"]):  # 2026-12-24: every vendor rate
		length = po_length(site_data(d.site))  # 2026-12-24: LA PO length, else PO civil length
		total = length + flt(d.extn_length)  # 2026-12-24: + Extn Length typed by hand
		rate = flt(d.approved_rate) if d.approval_status == "Approved" else flt(d.vendor_rate)  # 2026-12-24: as fill_commercial
		frappe.db.set_value("UG Vendor Commercial", d.name, {  # 2026-12-24: straight to the table, modified kept
			"survey_length": length, "total_length": total, "projected_cost": rate * total,
			"row_cost": flt(d.row_rate) * total, "row_balance": flt(d.row_rate) * total}, update_modified=False)  # 2026-12-24: row_paid is 0
