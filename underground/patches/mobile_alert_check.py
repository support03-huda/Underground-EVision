# Last edited: 2026-12-12
"""2026-12-12: starting value for how often the mobile app checks new bell alerts and shows them as phone
notifications (UG Settings decides from then on)."""

import frappe


def execute():
	if not frappe.db.get_single_value("UG Settings", "mobile_alert_check_seconds"):
		frappe.db.set_single_value("UG Settings", "mobile_alert_check_seconds", 60)
