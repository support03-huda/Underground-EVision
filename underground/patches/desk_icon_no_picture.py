# Last edited: 2026-12-11  (new: the Underground desk tile keeps its name, no picture)
"""2026-12-11: user's ask - remove the app icon picture on the desk (not the icon itself)."""

import frappe


def execute():
	for name in frappe.get_all("Desktop Icon", {"app": "underground", "icon_type": "App"}, pluck="name"):
		frappe.db.set_value("Desktop Icon", name, {"logo_url": None, "icon_image": None}, update_modified=False)
	frappe.clear_cache()
