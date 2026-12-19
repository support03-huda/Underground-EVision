# Last edited: 2026-11-19
import frappe

from underground.underground.doctype.ug_site.ug_site import refresh_site


def execute():
	"""ROW Stage, work window, restoration and ROW cost on the existing applications and sites."""
	sites = set()
	for name in frappe.get_all("ROW Application", pluck="name"):
		doc = frappe.get_doc("ROW Application", name)
		doc.set_calculated()
		doc.db_update()
		sites.add(doc.ug_site)
	for site in sites:
		refresh_site(site)
