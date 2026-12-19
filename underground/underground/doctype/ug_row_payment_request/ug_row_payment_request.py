# Last edited: 2026-12-19  (authority must be one of the site's own ROW authorities; 2026-12-16: saving keeps it a Draft - it goes to the COO only with "Send for Approval"; 2026-12-15: new: ROW payment request - budget check, ROW Manager -> COO -> CFO -> Accounts release)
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
		self.check_site_authority()  # 2026-12-19: only the site's own ROW authorities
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

	def check_site_authority(self):
		"""2026-12-19: user - the Authority Type / Office must be one the site's ROW tab lists (e.g. only GP and NP)."""
		rows = frappe.get_all("UG Site ROW Authority", filters={"parent": self.ug_site, "parenttype": "UG Site"},
		                      fields=["authority_type", "row_authority"])  # 2026-12-19: the site's ROW rows
		if self.authority_type and self.authority_type not in {r.authority_type for r in rows}:  # 2026-12-19
			frappe.throw(_("Authority Type {0} is not in the ROW tab of site {1}.").format(self.authority_type, self.ug_site))
		offices = {r.row_authority for r in rows if r.row_authority}  # 2026-12-19: offices named on the site
		if self.row_authority and offices and self.row_authority not in offices:  # 2026-12-19
			frappe.throw(_("Authority Office {0} is not in the ROW tab of site {1}.").format(self.row_authority, self.ug_site))

	def on_update(self):
		row_money.after_sent(self)  # 2026-12-15: bell to the COO
		row_money.refresh(self.ug_site)

	def on_trash(self):
		if self.status != "Needs Correction" or self.payment_status == "Paid":
			frappe.throw(_("Only a request sent back for correction can be deleted."))

	def after_delete(self):
		row_money.refresh(self.ug_site)  # 2026-12-15: its amount no longer holds budget
