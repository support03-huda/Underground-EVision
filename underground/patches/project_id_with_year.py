# Last edited: 2026-11-19
import re

import frappe
from frappe.model.naming import getseries
from frappe.utils import getdate

OLD = re.compile(r"^([A-Z]+-[A-Z0-9]+)-(\d{2})-(\d{4})$")


def execute():
	"""MH-UG-11-0001 becomes MH-UG-2026-11-0001 (year of the site's creation), keeping its number;
	each new month prefix's counter then continues after the highest number used."""
	highest = {}
	for site in frappe.get_all("UG Site", fields=["name", "creation"], order_by="creation asc"):
		match = OLD.match(site.name)
		if not match:
			continue
		head, month, number = match.groups()
		prefix = f"{head}-{getdate(site.creation).year}-{month}-"
		new = prefix + number
		if frappe.db.exists("UG Site", new):
			# a site was already made in the new format with this number: take the next free one
			for p, current in highest.items():
				set_series(p, current)
			highest = {}
			new = prefix + getseries(prefix, 4)
			print(f"UG Site {site.name} renamed to {new} (number {number} was taken)")
		else:
			highest[prefix] = max(highest.get(prefix, 0), int(number))
		frappe.rename_doc("UG Site", site.name, new, force=True, show_alert=False)

	for prefix, current in highest.items():
		set_series(prefix, current)
	frappe.db.commit()


def set_series(prefix, current):
	if frappe.db.sql("select name from `tabSeries` where name = %s", prefix):
		frappe.db.sql("update `tabSeries` set current = greatest(current, %s) where name = %s", (current, prefix))
	else:
		frappe.db.sql("insert into `tabSeries` (name, current) values (%s, %s)", (prefix, current))
	frappe.db.commit()
