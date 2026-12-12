# Last edited: 2026-12-12
"""2026-12-12: user's ask - a site does not move to the next stage while approvals are waiting or alerts are open.
Starting values for UG Settings -> Stage Hold (UG Settings decides from then on)."""

import frappe


def execute():
	if not frappe.db.get_single_value("UG Settings", "stage_hold_waiting_statuses"):
		frappe.db.set_single_value("UG Settings", "stage_hold_on_alerts", 1)
		frappe.db.set_single_value("UG Settings", "stage_hold_waiting_statuses",
		                           "Not Sent\nWith COO\nPending\nRequested")
