# Last edited: 2026-12-16  (saving keeps it a Draft - it goes to the COO only with "Send for Approval"; 2026-12-15: new: ROW payment request - budget check, ROW Manager -> COO -> CFO -> Accounts release)
# Copyright (c) 2026, huda and contributors
"""2026-12-15: a ROW payment request goes to the COO when saved - after the ERP budget check (blocked when more than
the available budget). Sent back (Needs Correction) it can be changed and saved again (underground.row_money)."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from underground import row_money


class UGROWPaymentRequest(Document):
	def validate(self):
		row_money.lock(self)  # 2026-12-15: no changes after sending (until sent back)
		if self.flags.ug_row_step:  # 2026-12-15: COO / CFO decision or Accounts release - checks done there
			return
		if flt(self.amount) <= 0:
			frappe.throw(_("Enter the amount."))
		if not (self.justification or "").strip():  # 2026-12-15: mandatory purpose and justification
			frappe.throw(_("Write the justification."))
		purpose = frappe.db.get_value("UG ROW Payment Purpose", self.purpose, ["counts_against_budget", "refundable"],
		                              as_dict=True) or {}
		self.counts_against_budget = purpose.get("counts_against_budget") or 0  # 2026-12-15: from the purpose list
		self.refundable = purpose.get("refundable") or 0
		self.row_budget = row_money.budget_of(self.ug_site)
		row_money.check_budget(self)  # 2026-12-15: blocks a request over the available budget
		# 2026-12-16: user's rule - saving keeps it (Draft / Needs Correction); only the "Send for Approval" button
		# (row_money.send_for_approval) sends it to the COO, and from then on it cannot be changed
		if self.flags.ug_row_send:
			row_money.mark_sent(self)

	def on_update(self):
		row_money.after_sent(self)  # 2026-12-15: bell to the COO
		row_money.refresh(self.ug_site)

	def on_trash(self):
		if self.status != "Needs Correction" or self.payment_status == "Paid":
			frappe.throw(_("Only a request sent back for correction can be deleted."))

	def after_delete(self):
		row_money.refresh(self.ug_site)  # 2026-12-15: its amount no longer holds budget
