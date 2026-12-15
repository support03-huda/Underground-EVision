# Last edited: 2026-12-14  (new: who sees the team attendance dashboard in the app)
"""2026-12-14: user's ask - manager dashboard for Admin and COO. Starting roles; edited in UG Settings later."""

import frappe

START = ["UG Admin", "UG COO"]  # 2026-12-14: starting values


def execute():
	frappe.reload_doc("underground", "doctype", "ug_settings")  # 2026-12-14: new field
	s = frappe.get_single("UG Settings")
	if not s.get("roles_team_dashboard"):
		for r in START:
			if frappe.db.exists("Role", r):
				s.append("roles_team_dashboard", {"role": r})
		s.save(ignore_permissions=True)
