# Last edited: 2026-12-15
"""2026-12-15: starting value for how often the mobile app checks new bell alerts while it is closed (Android / iOS
background task - the phone may run it later than this; 15 minutes is the shortest the phone allows). UG Settings
decides from then on; 0 = off."""

import frappe


def execute():
	if not frappe.db.exists("Singles", {"doctype": "UG Settings", "field": "mobile_background_check_minutes"}):  # 2026-12-15: only once (0 = off is kept)
		frappe.db.set_single_value("UG Settings", "mobile_background_check_minutes", 15)  # 2026-12-15: starting value
