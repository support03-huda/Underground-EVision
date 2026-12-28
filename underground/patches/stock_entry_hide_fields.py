# Last edited: 2026-12-28  (new: Add to Transit / Apply Putaway Rule / Inspection Required / Scan Barcode hidden on Stock Entry)
"""2026-12-28: user's ask - "in material outward remove these fields, in inward also same": Stock Entry (Inward = Material
Receipt, Outward = Material Transfer) hides Add to Transit, Apply Putaway Rule, Inspection Required and Scan Barcode. Property
Setters (as Customize Form would), so they can be shown again from Customize Form."""

import frappe

FIELDS = ("add_to_transit", "apply_putaway_rule", "inspection_required", "scan_barcode")  # 2026-12-28: the fields the user showed


def execute():
	meta = frappe.get_meta("Stock Entry")
	for field in FIELDS:
		if meta.has_field(field):  # 2026-12-28: only fields this ERPNext version has
			frappe.make_property_setter({"doctype": "Stock Entry", "fieldname": field, "property": "hidden",
			                             "value": "1", "property_type": "Check"}, validate_fields_for_doctype=False)
