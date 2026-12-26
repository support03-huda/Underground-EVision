# Last edited: 2026-12-26  (Job ID Approval Status removed from the site: its Field Checks rule goes too)
# Copyright (c) 2026, huda and contributors

import frappe  # 2026-12-26: database access


def execute():
	"""2026-12-26: user - "remove approval status from the Job ID". The UG Settings -> Required Before Next Step rule that
	read the removed field is deleted (it would point at a field that no longer exists)."""
	frappe.db.delete("UG Required Rule", {"parent": "UG Settings", "when_field": "job_id_approval_status"})  # 2026-12-26
