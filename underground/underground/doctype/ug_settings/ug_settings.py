# Last edited: 2026-12-19  (on_update: role access sync; 2026-11-25: slab check)
# Copyright (c) 2026, huda and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class UGSettings(Document):
	def validate(self):
		# 2026-11-25: vendor billing slabs must add up to 100% (blank = the default percent)
		from underground.vendor_billing import EXECUTION, TOP

		def total(slabs):
			return sum(default if self.get(field) in (None, "") else flt(self.get(field)) for _n, field, default in slabs)

		if abs(total(TOP) - 100) > 0.01:
			frappe.throw(_("Vendor Billing: Mobilisation + Execution + Route Offer + ATC must be 100% (now {0}%).").format(total(TOP)))
		if abs(total(EXECUTION) - 100) > 0.01:
			frappe.throw(_("Vendor Billing: T&D + Cable Blowing + OTDR must be 100% (now {0}%).").format(total(EXECUTION)))

	def on_update(self):
		# 2026-12-19: role lists changed on this screen apply at once (money mask, ERPNext view-only rights)
		from underground.role_access import sync_access

		sync_access()
