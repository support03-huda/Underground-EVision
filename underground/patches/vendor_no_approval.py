# Last edited: 2026-11-25
import frappe
from frappe.utils import today


def execute():
	"""2026-11-25: the vendor approves nothing: vendor assignments left Pending become In Progress."""
	frappe.db.sql("""update `tabUG Site` set vendor_approval_status='In Progress',
		vendor_approved_on=coalesce(vendor_approved_on, %s)
		where ifnull(execution_vendor, '') != '' and vendor_approval_status='Pending'""", today())
