# Last edited: 2026-11-28
import frappe


def execute():
	"""2026-11-28: invoices made before bill kinds existed are stage bills (ATC)."""
	frappe.db.sql("update `tabUG Invoice` set invoice_kind = 'Stage Bill' where ifnull(invoice_kind, '') = ''")
