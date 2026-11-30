# Last edited: 2026-11-05
"""ROW table rows keep their length in metres now (Length (m)); the old column was in km."""

import frappe


def execute():
	if frappe.db.has_column("UG Site ROW Authority", "row_length_km"):
		frappe.db.sql("""update `tabUG Site ROW Authority` set row_length_m = row_length_km * 1000
			where ifnull(row_length_m, 0) = 0 and ifnull(row_length_km, 0) > 0""")
	# Rows made before the authority type was asked for take it from their office.
	frappe.db.sql("""update `tabUG Site ROW Authority` r join `tabROW Authority` a on a.name = r.row_authority
		set r.authority_type = a.authority_type where ifnull(r.authority_type, '') = ''""")
