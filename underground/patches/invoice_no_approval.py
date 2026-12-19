# Last edited: 2026-11-24
import frappe


def execute():
	"""2026-11-24: invoices are issued without approval: drafts left "Pending Approval" / "Returned" go back to Draft."""
	frappe.db.sql("""update `tabUG Invoice` set status='Draft'
		where docstatus=0 and status in ('Pending Approval', 'Returned')""")
