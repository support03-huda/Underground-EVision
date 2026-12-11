# Last edited: 2026-12-11  (new)
# Copyright (c) 2026, huda and contributors
"""2026-12-11: user's report - ERPNext's "set up your Stock module, 0/7 steps" guide showed on the stock pages. The
stock is set up by this app, so ERPNext's onboarding guides are switched off (System Settings -> Enable Onboarding)
and marked done."""

import frappe


def execute():
	frappe.db.set_single_value("System Settings", "enable_onboarding", 0)
	if frappe.db.has_column("Module Onboarding", "is_complete"):
		frappe.db.sql("update `tabModule Onboarding` set is_complete = 1")
	frappe.clear_cache()
