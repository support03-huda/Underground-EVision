# Last edited: 2026-12-12
"""2026-12-12: user's ask - ATOC back (In-Building too). UG Settings -> Billing Stages gets the ATOC 40% stage,
billed as one with "ATC - Execution" (Same Stage As), unless an ATOC stage is already there."""

import frappe

from underground.underground.doctype.ug_invoice.ug_invoice import STANDARD_STAGES


def execute():
	settings = frappe.get_single("UG Settings")
	rows = settings.get("billing_milestones") or []
	if any(r.certificate == "ATOC" for r in rows):
		return
	for stage in STANDARD_STAGES:
		if stage["certificate"] == "ATOC":
			settings.append("billing_milestones", stage)
	settings.flags.ignore_mandatory = True
	settings.save(ignore_permissions=True)
