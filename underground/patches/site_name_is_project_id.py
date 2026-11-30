# Last edited: 2026-11-19
import re

import frappe

from underground.underground.doctype.ug_site.ug_site import make_project_id

PATTERN = re.compile(r"^[A-Z]+-[A-Z0-9]+-(\d{4}-)?\d{2}-\d{4}$")


def execute():
	"""Old UG Sites (UG-2026-0001...) get the Project ID as their name, oldest first, numbered by the
	month each was created. Every link to the site (ROW, DPR, material, punch points...) follows."""
	has_project_id = frappe.db.has_column("UG Site", "project_id")
	fields = ["name", "creation", "work_type"] + (["project_id"] if has_project_id else [])
	for site in frappe.get_all("UG Site", fields=fields, order_by="creation asc"):
		if PATTERN.match(site.name):
			continue
		new = (site.get("project_id") or "").strip() or make_project_id(site.creation, site.work_type)
		if frappe.db.exists("UG Site", new):
			new = make_project_id(site.creation, site.work_type)
		frappe.rename_doc("UG Site", site.name, new, force=True, show_alert=False)
	frappe.db.commit()
