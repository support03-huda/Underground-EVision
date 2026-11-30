# Last edited: 2026-11-24
import frappe


def execute():
	"""2026-11-24: ROW Stage "Fee Paid" is now called "DN Paid" (demand note paid)."""
	frappe.db.sql("update `tabROW Application` set row_stage='DN Paid' where row_stage='Fee Paid'")
