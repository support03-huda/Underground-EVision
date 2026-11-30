# Last edited: 2026-11-05
"""KMZ Type for sites whose KMZ was read before the field existed, from the saved route map:
a tapping point in it means Both Points, the site alone Single Point."""

import json

import frappe


def execute():
	for site in frappe.get_all("UG Site", filters={"kmz_map": ("is", "set"), "kmz_type": ("in", ("", None))},
	                           fields=["name", "kmz_map"]):
		try:
			kinds = {f["properties"].get("kind") for f in json.loads(site.kmz_map).get("features", [])}
		except (ValueError, AttributeError, KeyError):
			continue
		if "Site" not in kinds:
			continue
		kmz_type = "Both Points" if "Tapping Point" in kinds else "Single Point"
		frappe.db.set_value("UG Site", site.name, "kmz_type", kmz_type, update_modified=False)
