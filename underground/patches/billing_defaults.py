# Last edited: 2026-11-19
import frappe

DEFAULTS = {
	"invoice_prefix": "BAL/UG", "default_sac": "998734", "supplier_gstin": "27AACCE5593K1Z7",
	"supplier_pan": "AACCE5593K", "supplier_state_code": "27", "billed_to_gstin": "27AAACB2894G1ZN",
	"billed_to_state_code": "27", "gst_rate": 18, "retention_years": 1,
}
# From the 18 Nov billing meeting; the client is to confirm the percentages (UG Settings > Payment Milestones).
MILESTONES = [
	("Advance", 20, "Invoice", 30),
	("After ATC", 50, "ATC", 30),
	("Final", 20, "Handover", 30),
	("Retention", 10, "Retention Period", 0),
]


def execute():
	"""Invoice settings and payment milestones, filled once when still empty."""
	settings = frappe.get_single("UG Settings")
	for field, value in DEFAULTS.items():
		if settings.get(field) in (None, "", 0):
			settings.set(field, value)
	settings.flags.ignore_mandatory = True
	settings.save(ignore_permissions=True)
