# Last edited: 2026-11-19
import frappe


def execute():
	"""Downloads start restricted (the meeting asked for it); the admin can untick it in UG Settings."""
	if not frappe.db.sql("select 1 from `tabSingles` where doctype = 'UG Settings' and field = 'restrict_downloads'"):
		frappe.db.set_single_value("UG Settings", "restrict_downloads", 1)
