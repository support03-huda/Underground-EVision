# Last edited: 2026-11-05
"""RKBG logo on the login page (and desk) from the app, not an uploaded file.
Its size comes from public/css/underground_web.css."""

import frappe

LOGO = "/assets/underground/images/rkbg_logo_hd.png"


def execute():
	frappe.db.set_single_value("Website Settings", "app_logo", LOGO)
	frappe.clear_cache()
