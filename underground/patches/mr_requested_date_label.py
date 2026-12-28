# Last edited: 2026-12-28  (new: Material Request "Transaction Date" shown as "Material Requested Date")
"""2026-12-28: user's ask - "in material req rename Transaction Date -> Material requested date". A Property Setter on
the label only (as Customize Form would): the field stays transaction_date, so reports and code are untouched, and the
label can be changed again from Customize Form."""

import frappe

LABEL = "Material Requested Date"  # 2026-12-28: the label the user asked for (seed; editable in Customize Form)


def execute():
	frappe.make_property_setter({"doctype": "Material Request", "fieldname": "transaction_date", "property": "label",
	                             "value": LABEL, "property_type": "Data"}, validate_fields_for_doctype=False)  # 2026-12-28
