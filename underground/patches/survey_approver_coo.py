# Last edited: 2026-12-12  (new: surveys go to the COO for approval)
"""2026-12-12: user's ask - a submitted survey goes to the COO; approved -> the site moves on, rejected -> done again.
UG Settings -> Approve Survey becomes UG COO + UG Admin (was UG MIS + UG Admin). Change it there if needed later."""

import frappe


def execute():
	s = frappe.get_single("UG Settings")
	if not s.meta.has_field("roles_survey_approve"):
		return
	s.set("roles_survey_approve", [{"role": r} for r in ("UG COO", "UG Admin") if frappe.db.exists("Role", r)])
	s.flags.ignore_permissions = True
	s.flags.ignore_mandatory = True
	s.save()
	# sites whose survey is not approved yet go back to the survey stage
	for name in frappe.get_all("UG Site", {"site_feasibility": "Feasible", "survey_approval_status": ["!=", "Approved"],
	                                       "final_ug_status": ["not in", ["Completed", "Truncated", "Billing Only"]]}, pluck="name"):
		doc = frappe.get_doc("UG Site", name)
		stage = doc.get_stage()
		if stage != doc.current_stage:
			frappe.db.set_value("UG Site", name, "current_stage", stage, update_modified=False)
