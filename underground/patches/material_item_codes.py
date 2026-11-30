# Last edited: 2026-11-19
import frappe

# Airtel item codes, from the client's Airtel material dump (Material_Inward Report Data 2024 to 2026.xlsx)
CODES = {
	"24F": "OFC000018", "96F": "OFC000020", "24F FMS": "FDM000003", "96F FMS": "FDM000005",
	"24F Joint Closure": "JCL000004", "96F Joint Closure": "JCL000008", "Coupler": "DUC000029",
	"Duct Orange": "DUC000060", "End Plug": "DUC000004", "Simplex": "DUC000021",
}


def execute():
	"""Airtel material codes on the client's materials, and DWC pipe (on their outward challans)."""
	for name, code in CODES.items():
		if frappe.db.exists("UG Material Item", name) and not frappe.db.get_value("UG Material Item", name, "material_code"):
			frappe.db.set_value("UG Material Item", name, "material_code", code)
	if not frappe.db.exists("UG Material Item", "DWC"):
		frappe.get_doc({"doctype": "UG Material Item", "item_name": "DWC", "item_group": "Duct", "uom": "Mtr"}).insert(
			ignore_permissions=True)
