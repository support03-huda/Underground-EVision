# Last edited: 2026-12-16  (new: ROW length / rate / amount moved from each authority row to the site, once)
"""2026-12-16: user - ROW length, rate and amount are one figure for all of a site's authorities. Sites that had them
on the authority rows get the site-level figures: the largest row length and the largest row rate (the same figure was
typed on every row), then ROW Amount = length x rate. ROW Budgets already made are not touched."""

import frappe
from frappe.utils import flt


def execute():  # 2026-12-16: fill UG Site -> ROW Length / Rate / m / ROW Amount from the old authority rows
	frappe.reload_doc("underground", "doctype", "ug_site")  # 2026-12-16: new site fields
	frappe.reload_doc("underground", "doctype", "ug_site_row_authority")  # 2026-12-16: old row fields kept, hidden
	rows = frappe.get_all("UG Site ROW Authority", fields=["parent", "row_length_m", "rate_per_m"],
		filters={"parenttype": "UG Site"})  # 2026-12-16: every authority row of every site
	best = {}  # 2026-12-16: site -> [largest length, largest rate]
	for r in rows:  # 2026-12-16: one pass over the rows
		b = best.setdefault(r.parent, [0.0, 0.0])  # 2026-12-16: start at zero
		b[0] = max(b[0], flt(r.row_length_m))  # 2026-12-16: largest length
		b[1] = max(b[1], flt(r.rate_per_m))  # 2026-12-16: largest rate
	for site, b in best.items():  # 2026-12-16: only sites with no site-level length yet
		if flt(frappe.db.get_value("UG Site", site, "row_length_m")) or not (b[0] or b[1]):  # 2026-12-16: set already / nothing to move
			continue
		frappe.db.set_value("UG Site", site, {"row_length_m": b[0], "row_rate_per_m": b[1],
			"row_projected_cost": b[0] * b[1]}, update_modified=False)  # 2026-12-16: amount = length x rate
