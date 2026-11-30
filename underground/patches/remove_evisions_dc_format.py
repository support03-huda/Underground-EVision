# Last edited: 2026-11-28
import frappe


def execute():
	"""2026-11-28: the Delivery Challan print is "RKBG Delivery Challan" now; the old Evisions one goes."""
	if frappe.db.exists("Print Format", "Evisions Delivery Challan"):
		frappe.delete_doc("Print Format", "Evisions Delivery Challan", force=True, ignore_permissions=True)
