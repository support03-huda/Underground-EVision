# Last edited: 2026-12-14  (new: mobile app access and home tiles on the UG Designation master)
"""2026-12-14: user approved the role-based app plan (Roles_visibility.docx). Fills App Access + Home Tiles of each
designation once; after that they are edited in UG Designation. A designation not listed stays View Only."""

import frappe

# 2026-12-14: starting tiles per designation (from the approved mapping) - starting values only
PM = ["my_work", "assigned_sites", "my_sites", "assign_survey", "survey", "material_request", "payment_request",
      "dpr", "row_status", "punch_points", "alerts"]  # 2026-12-14: Project Manager menu
START = {
	"Project Manager": PM,  # 2026-12-14: PM menu
	"Survey": ["my_surveys", "alerts"],  # 2026-12-14: survey team
	"Supervisor": ["dpr", "punch_points", "alerts"],  # 2026-12-14: site supervisor
	"Execution SPOC": ["dpr", "punch_points", "alerts"],  # 2026-12-14: execution SPOC
	"ROW & ATC Manager": ["row_sites", "alerts"],  # 2026-12-14: ROW / ATC
	"ROW / ATC": ["row_sites", "alerts"],  # 2026-12-14: ROW / ATC
	"COO": ["approvals", "project_review", "alerts"],  # 2026-12-14: COO
	"Management Coordinator": ["progress", "pending_actions", "escalations", "alerts"],  # 2026-12-14: MR
}


def execute():
	frappe.reload_doc("underground", "doctype", "ug_designation_tile")  # 2026-12-14: new child table
	frappe.reload_doc("underground", "doctype", "ug_designation")  # 2026-12-14: new fields
	for name, tiles in START.items():  # 2026-12-14: only rows that exist and have no tiles yet
		if not frappe.db.exists("UG Designation", name):
			continue
		doc = frappe.get_doc("UG Designation", name)
		if doc.tiles:
			continue
		doc.app_access = "Field Work"
		for t in tiles:
			doc.append("tiles", {"tile": t})
		doc.save(ignore_permissions=True)
