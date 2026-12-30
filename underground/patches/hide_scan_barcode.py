# Last edited: 2026-12-30  (new: Scan Barcode hidden on every stock / material form)
"""2026-12-30: user - "remove scan barcode from every material". Every form that has ERPNext's Scan Barcode field
(Stock Entry, Material Request, Purchase Receipt ...) gets it hidden by a Property Setter - the list comes from the forms
themselves, nothing named here."""

import frappe
from frappe.custom.doctype.property_setter.property_setter import make_property_setter


def execute():
	for doctype in frappe.get_all("DocField", filters={"fieldname": "scan_barcode", "parenttype": "DocType"}, pluck="parent"):
		make_property_setter(doctype, "scan_barcode", "hidden", 1, "Check", validate_fields_for_doctype=False)  # 2026-12-30
		frappe.clear_cache(doctype=doctype)  # 2026-12-30: the form shows it hidden at once
