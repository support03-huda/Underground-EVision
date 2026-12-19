# Last edited: 2026-12-14  (new: office latitude / longitude keep all their digits)
"""2026-12-14: user's ask - "take all digits": Shift Location latitude / longitude were rounded to the system's 3
decimals (about 100 m); they now keep 8 decimals so the exact office point can be entered."""

import frappe

DIGITS = "8"  # 2026-12-14: decimals kept for latitude / longitude (8 = about 1 mm)


def execute():
	if not frappe.db.exists("DocType", "Shift Location"):  # 2026-12-14: only where Frappe HR is installed
		return
	for field in ("latitude", "longitude"):
		frappe.make_property_setter({"doctype": "Shift Location", "fieldname": field, "property": "precision",
		                             "value": DIGITS, "property_type": "Select"}, validate_fields_for_doctype=False)
