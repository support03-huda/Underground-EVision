# Last edited: 2026-11-28
import frappe


def execute():
	"""2026-11-28: an ERPNext Supplier for every existing UG Vendor."""
	if "erpnext" not in frappe.get_installed_apps():
		return
	from underground.erp import sync_supplier

	for name in frappe.get_all("UG Vendor", pluck="name"):
		sync_supplier(frappe.get_doc("UG Vendor", name))
