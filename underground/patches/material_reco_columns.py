# Last edited: 2026-11-21
import frappe

# 2026-11-21: each material's column on Airtel's "Material Reco with Contractor" sheet, and its wastage norm
# (the client's approved reco of Job 205558: duct 805 m + 32 m wastage = 4%, 96F 885 m + 4 m = 0.5%)
COLUMNS = {
	"Duct": "Normal DUCT", "Duct Orange": "Normal DUCT", "96F": "96 Fiber", "24F": "24 Fiber", "96F FMS": "96FMS",
	"24F FMS": "24FMS", "96F Joint Closure": "J/C-96F", "24F Joint Closure": "J/C-24F", "End Plug": "End Plug",
	"Simplex": "Simple Plug", "Coupler": "Push Fit Coupler",
}
NORMS = {"Duct": 4, "Duct Orange": 4, "96F": 0.5, "24F": 0.5}


def execute():
	for item, column in COLUMNS.items():
		if frappe.db.exists("UG Material Item", item):
			values = {}
			if not frappe.db.get_value("UG Material Item", item, "reco_column"):
				values["reco_column"] = column
			if item in NORMS and not frappe.db.get_value("UG Material Item", item, "wastage_norm_percent"):
				values["wastage_norm_percent"] = NORMS[item]
			if values:
				frappe.db.set_value("UG Material Item", item, values)
