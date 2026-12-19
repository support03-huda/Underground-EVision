# Last edited: 2026-12-11  (new)
# Copyright (c) 2026, huda and contributors
"""2026-12-11: user's ask - no mail to anyone for now: UG Settings -> Stop All Emails on (untick it to send again)."""

import frappe


def execute():
	frappe.db.set_single_value("UG Settings", "stop_all_emails", 1)
