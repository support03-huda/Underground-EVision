# Last edited: 2026-11-19
import frappe

from underground.underground.doctype.ug_invoice.ug_invoice import STANDARD_STAGES


def execute():
	"""The client's billing structure: ATOC 40%, ATC Service 30% + Material Reconciliation 10% + SD/BG 10%
	+ Retention 10% (paid after one year). Replaces the earlier draft milestones (Advance / After ATC ...)."""
	settings = frappe.get_single("UG Settings")
	rows = settings.get("billing_milestones") or []
	if rows and all(r.get("certificate") for r in rows):
		return
	settings.set("billing_milestones", [])
	for stage in STANDARD_STAGES:
		settings.append("billing_milestones", stage)
	if not settings.get("payment_follow_up_days"):
		settings.payment_follow_up_days = 30
	settings.flags.ignore_mandatory = True
	settings.save(ignore_permissions=True)
