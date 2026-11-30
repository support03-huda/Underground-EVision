# Last edited: 2026-11-25
# Copyright (c) 2026, huda and contributors
# 2026-11-25: Site Commercial - vendor rate x length = projected vendor cost, split into payment slabs.
# 2026-11-25: the rate is sent by the PM to Finance; once approved it is locked (see underground.vendor_billing).

from frappe.model.document import Document

from underground.vendor_billing import check_status_change, fill_commercial


class UGVendorCommercial(Document):
	def validate(self):
		check_status_change(self)  # 2026-11-25: Finance approval of the rate
		fill_commercial(self, exclude_payment=self.flags.exclude_payment)

	def onload(self):
		# 2026-11-25: always show today's eligibility (progress may have moved since the last save)
		fill_commercial(self)
