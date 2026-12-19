# Last edited: 2026-12-19  (new: nobody opens the full site in the app - the site opens on the Frappe desk)
"""2026-12-19: user - "no one can see site details in the app; they get a link to that site, tapping it opens Frappe -
for the PM also". UG Designation -> Full Site in App is switched off for every designation. Vendors are not affected:
they have their own vendor screen (PO, KMZ, Project Manager, Work Order, DPRs). The tick stays on the screen, so it can
be switched on again for a designation."""

import frappe  # 2026-12-19: framework


def execute():
	if not frappe.db.has_column("UG Designation", "full_site_in_app"):
		return  # 2026-12-19: field not there yet - nothing to switch off
	frappe.db.sql("update `tabUG Designation` set full_site_in_app = 0")  # 2026-12-19: every designation: desk link, not in-app
