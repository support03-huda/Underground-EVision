# Last edited: 2026-11-28
import frappe


def execute():
	"""2026-11-28: Daily Progress now needs PM approval to count. DPRs entered before this change are taken
	as approved, so the site totals and vendor billing stay as they were."""
	frappe.db.sql("""update `tabUG Daily Progress` set approval_status='Approved'
		where ifnull(approval_status, '') in ('', 'Pending')""")
