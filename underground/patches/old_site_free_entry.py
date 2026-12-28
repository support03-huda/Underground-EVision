# Last edited: 2026-12-28  (new: UG Settings -> Old Site (data entry): No Restrictions switched on)
import frappe  # 2026-12-28: Frappe API


def execute():  # 2026-12-28: runs once on migrate
	frappe.reload_doc("underground", "doctype", "ug_settings")  # 2026-12-28: the new check field must exist first
	frappe.db.set_single_value("UG Settings", "old_site_free_entry", 1)  # 2026-12-28: user - old sites typed in freely
