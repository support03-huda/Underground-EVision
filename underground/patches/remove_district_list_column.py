# Last edited: 2026-12-28  (new: District column taken off the UG Site list - shared list settings and each user's saved columns)
import json  # 2026-12-28: list settings are stored as JSON

import frappe  # 2026-12-28: Frappe API

DOCTYPE, FIELD = "UG Site", "district"  # 2026-12-28: user - "remove district" (District was dropped from the PO / site)


def execute():  # 2026-12-28: runs once on migrate
	if frappe.db.exists("List View Settings", DOCTYPE):  # 2026-12-28: the list's column settings (Settings -> List Settings)
		doc = frappe.get_doc("List View Settings", DOCTYPE)
		cols = json.loads(doc.fields or "[]")
		kept = [c for c in cols if c.get("fieldname") != FIELD]  # 2026-12-28: every column but District
		if len(kept) != len(cols):
			doc.fields = json.dumps(kept)
			doc.save(ignore_permissions=True)
	for user, data in frappe.db.sql("select user, data from __UserSettings where doctype=%s", DOCTYPE):  # 2026-12-28: per user
		try:
			settings = json.loads(data or "{}")
		except ValueError:
			continue  # 2026-12-28: unreadable - left alone
		changed = False
		for view in settings.values() if isinstance(settings, dict) else []:  # 2026-12-28: List / Report views
			if isinstance(view, dict) and isinstance(view.get("fields"), list):
				kept = [f for f in view["fields"] if FIELD not in (f if isinstance(f, str) else json.dumps(f))]
				if len(kept) != len(view["fields"]):
					view["fields"], changed = kept, True
		if changed:
			frappe.db.sql("update __UserSettings set data=%s where user=%s and doctype=%s", (json.dumps(settings), user, DOCTYPE))
	frappe.clear_cache(doctype=DOCTYPE)  # 2026-12-28: the list reads the new columns
