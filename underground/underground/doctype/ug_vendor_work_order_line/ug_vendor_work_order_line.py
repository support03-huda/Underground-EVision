# Last edited: 2026-12-17  (new: one node (site) of a Vendor Work Order)
# Copyright (c) 2026, huda and contributors
"""2026-12-17: user - one Work Order covers several nodes of the same vendor; each row is one node (UG Site)."""

from frappe.model.document import Document


class UGVendorWorkOrderLine(Document):
	pass  # 2026-12-17: filled and checked by the Work Order (ug_vendor_work_order.fill_lines)
