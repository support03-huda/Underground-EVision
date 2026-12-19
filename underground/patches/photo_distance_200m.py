# Last edited: 2026-12-16  (new: Photo Max Distance 200 m - survey photos farther from the KMZ are refused)
# Copyright (c) 2026, huda and contributors

import frappe
from frappe.utils import flt


def execute():
	# 2026-12-16: user's rule - survey photos within 200 m of the KMZ; only an unset value or the old 5 km starting value
	# is replaced, a value someone chose on UG Settings stays
	from underground.utils import SETTINGS_DEFAULTS

	if flt(frappe.db.get_single_value("UG Settings", "photo_max_distance_km")) in (0, 5):
		frappe.db.set_single_value("UG Settings", "photo_max_distance_km", SETTINGS_DEFAULTS["photo_max_distance_km"])
