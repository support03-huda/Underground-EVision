# Last edited: 2026-11-19
import frappe

# The client's material list (Material_Inventory.xlsx): name, group, unit.
ITEMS = [
	("24F", "Cable", "Mtr"),
	("24F FMS", "FDMS", "Nos"),
	("24F Joint Closure", "Closure", "Nos"),
	("96F", "Cable", "Mtr"),
	("96F FMS", "FDMS", "Nos"),
	("96F Joint Closure", "Closure", "Nos"),
	("Coupler", "Coupler", "Nos"),
	("Duct Orange", "Duct", "Mtr"),
	("End Plug", "Simplex / End Plug", "Nos"),
	("Simplex", "Simplex / End Plug", "Nos"),
]


def execute():
	for name, group, uom in ITEMS:
		if not frappe.db.exists("UG Material Item", name):
			frappe.get_doc({"doctype": "UG Material Item", "item_name": name, "item_group": group, "uom": uom}).insert(
				ignore_permissions=True)
