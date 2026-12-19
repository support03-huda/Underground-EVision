# Last edited: 2026-11-21
# Copyright (c) 2026, huda and contributors
"""2026-11-21: a test UG Site for the client's sample ATOC certificate 185395, to try the billing flow.

Run once on the server:
    bench --site ug.local execute underground.billing_example.make_example

From the certificate: Job ID 185395, Own-LM, MA3216 to TP, PO 10005934 (start 13-08-2024), civil 180 m,
IBD 12 m, optical 286 m. The PO line's rate is not on the certificate: 485 / m is assumed (attach the real
PO with "Attach Revised PO" to replace it)."""

import frappe
from frappe.utils import flt

JOB_ID = "185395"


def make_example(rate=485):
	existing = frappe.db.get_value("UG Site", {"job_id": JOB_ID}, "name")
	if existing:
		print(f"Already there: UG Site {existing} (Job ID {JOB_ID})")
		return existing
	work_type = "LM" if frappe.db.exists("UG Work Type", "LM") else frappe.db.get_value("UG Work Type", {}, "name")
	site = frappe.get_doc({
		"doctype": "UG Site",
		"work_type": work_type,
		"po_number": "10005934",
		"po_receipt_date": "2024-08-13",
		"po_start_date": "2024-08-13",
		"node_id": "MA3216",
		"node_name": "MA3216 - TP",
		"job_id": JOB_ID,
		"vlc_code": "61027.TNGC.TEST185395.CONT1252",
		"row_required": "No",
		"row_not_required_reason": "Test site for the billing trial (certificate 185395)",
		"po_lines": [{
			"line_item": "1",
			"item_code": "NET005419",
			"scope": "T&D",
			"description": "End to End Execution node/LM/Quality/FTTB Connectivity in ROI Towns (Top2K) - MA3216 to TP (test line)",
			"qty": 180,
			"uom": "Meter",
			"civil_length": 180,
			"optical_length": 286,
			"rate": flt(rate),
			"amount": flt(rate) * 180,
		}],
	})
	site.flags.ignore_permissions = True
	site.insert()
	frappe.db.commit()
	print(f"Made UG Site {site.name} for Job ID {JOB_ID} (PO 10005934, 180 m x {flt(rate):g})")
	return site.name
