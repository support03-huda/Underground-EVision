# Last edited: 2026-12-29  (new: starting rows for UG Settings -> Route Specs, from the Airtel route connectivity table; every site's Route Spec filled)
"""2026-12-29: user - "read the item code and display the number of ducts ... and number of chambers as per the distance".
Rows of the Airtel BB / LM / Intracity route connectivity table; changed on the settings screen afterwards. Filled only
when the table is empty."""

import frappe

ROWS = [  # 2026-12-29: (town category, type, range, from km, to km (0 = no limit), chamber spacing m, ducts, cable, item codes, for work type)
	("Top-7 / Top-100", "LM", "0 - 3.5", 0, 3.5, 150, 1, "96F", "NET005415, NET005416, NET005417, NET005418", None),
	("Top-7 / Top-100", "Intracity Route", "> 3 - 20 <", 3, 20, 150, 2, "96F", "B0STDDTA2, B0STDDTC5", None),
	("Top-2k", "LM", "0 - 3.5", 0, 3.5, 500, 1, "96F", "NET005419, NET005420", None),
	("Top-2k", "Intracity Route", "> 3 - 20 <", 3, 20, 500, 2, "96F", "B0STDDTA3", None),
	("Intercity (ROI)", "LM", "0 - 5", 0, 5, 2000, 1, "48F", "ICW000004", None),
	("Intercity (ROI) - Backbone", "BB", "> 3.5", 3.5, 0, 2000, 1, "96F", "NET004956", None),
	("Aerial", "All", "NA", 0, 0, 0, 0, "ADSS - 48F/96F", "ICW000097, ICW000098", None),
	("New Smart City Project (B2B)", "All", "NA", 0, 0, 150, 2, "2*96F", "", None),
	("Quality Capex", "All", "NA", 0, 0, 0, 2, "96F", "", "Quality Patch")  # 2026-12-29: ducts as Quality Capex, spacing as per town category,
]


def execute():
	for dt in ("ug_route_spec", "ug_settings", "ug_site"):  # 2026-12-29: new table + its UG Settings / UG Site fields
		frappe.reload_doc("underground", "doctype", dt)
	seed()
	frappe.clear_document_cache("UG Settings", "UG Settings")  # 2026-12-29: the new rows, not the cached settings
	fill_sites()


def fill_sites():
	"""2026-12-29: every UG Site's Route Spec worked out now (not on its next save), without saving the site."""
	fields = ("spec_item_code", "spec_town_category", "spec_route_type", "spec_range", "spec_ducts", "spec_cable_type",
	          "spec_chamber_spacing", "spec_distance", "spec_chambers", "spec_chambers_done", "spec_range_check")
	for name in frappe.get_all("UG Site", pluck="name"):
		doc = frappe.get_doc("UG Site", name)
		doc.set_route_spec(warn=False)  # 2026-12-29: no pop-up during migrate
		frappe.db.set_value("UG Site", name, {f: doc.get(f) for f in fields}, update_modified=False)


def seed():
	"""2026-12-29: the Airtel table rows, only when UG Settings -> Route Specs is empty."""
	s = frappe.get_single("UG Settings")
	if s.get("route_specs"):
		return  # 2026-12-29: already filled (by hand or an earlier run)
	keys = ("town_category", "route_type", "range_km", "range_from_km", "range_to_km", "chamber_spacing", "ducts",
	        "cable_type", "item_codes", "work_type")
	for row in ROWS:
		row = dict(zip(keys, row))  # 2026-12-29: one Town Category / Type row
		if row["work_type"] and not frappe.db.exists("UG Work Type", row["work_type"]):
			row["work_type"] = None  # 2026-12-29: that Work Type not set up on this site
		s.append("route_specs", row)
	if not s.get("chamber_length_fields"):  # 2026-12-29: the site length the chambers are counted on - first one filled
		s.chamber_length_fields = "final_civil_length, survey_length, kmz_route_length, po_civil_length"
	s.flags.ignore_mandatory = True
	s.save(ignore_permissions=True)
