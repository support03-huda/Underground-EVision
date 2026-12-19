# Last edited: 2026-12-15  (new: ROW budget extension - ROW Manager -> COO -> CFO, then the budget goes up)
# Copyright (c) 2026, huda and contributors
"""2026-12-15: more ROW budget for a site. Saved = sent to the COO; the figures are taken from the budget at that
moment; CFO approval adds the amount to the site's approved budget (underground.row_money)."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from underground import row_money


class UGROWBudgetExtension(Document):
	def validate(self):
		row_money.lock(self)  # 2026-12-15: no changes after sending (until sent back)
		if self.flags.ug_row_step:  # 2026-12-15: COO / CFO decision
			return
		budget = frappe.db.get_value(row_money.BUDGET, {"ug_site": self.ug_site},
		                             ["name", "status", "original_budget", "approved_budget"], as_dict=True)
		if not budget or budget.status != "Approved":  # 2026-12-15: extends an approved budget only
			frappe.throw(_("Site {0} has no approved ROW budget to extend.").format(self.node_id or self.ug_site))
		if flt(self.additional_budget) <= 0:
			frappe.throw(_("Enter the additional budget required."))
		if not (self.reason or "").strip() or not self.supporting_document:  # 2026-12-15: both mandatory
			frappe.throw(_("Write the reason and attach the supporting calculations / documents."))
		approved, t, free = row_money.available(self.ug_site)
		self.row_budget = budget.name
		self.original_budget, self.current_budget = flt(budget.original_budget), approved  # 2026-12-15: auto-fetch
		self.actual_expenditure, self.pending_commitments, self.available_budget = t.paid, t.pending, free
		self.revised_projected_cost = approved + flt(self.additional_budget)  # 2026-12-15: auto-calculated
		base = flt(self.original_budget) or approved
		self.deviation_pct = (self.revised_projected_cost - base) / base * 100 if base else 0  # 2026-12-15: vs original
		row_money.mark_sent(self)  # 2026-12-15: saving sends it to the COO

	def on_update(self):
		row_money.after_sent(self)  # 2026-12-15: bell to the COO
