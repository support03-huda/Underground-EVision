# Last edited: 2026-12-16  (one ROW length x rate for all authorities; 2026-12-15: new: a site's ROW budget - authority lines x rate, ROW Manager -> COO -> CFO)
# Copyright (c) 2026, huda and contributors
"""2026-12-15: one ROW Budget per site. The ROW Manager fills the authority lines (Get from Site brings them with
the ROW Authority Type's rate), sends it; COO then CFO approve it (underground.row_money)."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

from underground import row_money


class UGROWBudget(Document):
	def validate(self):
		row_money.lock(self)  # 2026-12-15: no changes once sent (until sent back)
		other = frappe.db.get_value(row_money.BUDGET, {"ug_site": self.ug_site, "name": ["!=", self.name]}, "name")
		if other:  # 2026-12-15: one budget per site - more money goes through a Budget Extension
			frappe.throw(_("Site {0} already has ROW Budget {1}. Use a ROW Budget Extension for more.").format(
				self.node_id or self.ug_site, other))
		if any(flt(line.row_length_m) for line in self.lines):
			# 2026-12-15: older budgets - a length x rate on each authority line
			rates = dict(frappe.get_all("ROW Authority Type", fields=["name", "rate_per_m"], as_list=True))
			for line in self.lines:
				if not flt(line.rate_per_m):  # 2026-12-15: rate from ROW Authority Type -> Rate / m when left empty
					line.rate_per_m = flt(rates.get(line.authority_type))
				line.amount = flt(line.row_length_m) * flt(line.rate_per_m)  # 2026-12-15: length x rate
			self.total_length_m = sum(flt(line.row_length_m) for line in self.lines)  # 2026-12-15
			self.projected_cost = sum(flt(line.amount) for line in self.lines)  # 2026-12-15: Total Projected ROW Cost
		else:
			# 2026-12-16: user - one ROW Length x Rate / m for all the site's authorities (from the site's ROW tab)
			self.projected_cost = flt(self.total_length_m) * flt(self.get("rate_per_m"))
		if self.flags.ug_row_send:  # 2026-12-15: "Send for Approval"
			if not self.lines or not flt(self.projected_cost):
				frappe.throw(_("Add the authorities with their length and rate first."))
			row_money.mark_sent(self)

	def on_update(self):
		row_money.after_sent(self)  # 2026-12-15: bell to the COO when sent
		row_money.refresh(self.ug_site)  # 2026-12-15: site's ROW Budget & Payments

	def on_trash(self):
		if self.status == "Approved" or frappe.db.exists(row_money.REQUEST, {"ug_site": self.ug_site}):
			frappe.throw(_("An approved budget, or one with payment requests, cannot be deleted."))
