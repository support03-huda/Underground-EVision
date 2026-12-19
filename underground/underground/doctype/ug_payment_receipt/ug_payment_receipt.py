# Last edited: 2026-11-28
# Copyright (c) 2026, huda and contributors
"""UG Payment Receipt — money received from Airtel (one bank credit can pay several invoices). Each
allocation line records, for one invoice: amount received, TDS, penalty, reward, other deductions and
whether it releases the retention. Submitting updates the invoices' payments, outstanding and retention."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class UGPaymentReceipt(Document):
	def validate(self):
		# 2026-11-28: payer = the ERPNext customer (UG Settings → Airtel Customer), no fixed name in the doctype
		if not self.payer:
			from underground.parties import customer_details

			self.payer = customer_details().name
		seen = set()
		for row in self.allocations:
			inv = frappe.db.get_value("UG Invoice", row.invoice, ["docstatus", "outstanding_amount", "grand_total"], as_dict=True)
			if not inv or inv.docstatus != 1:
				frappe.throw(_("Row {0}: invoice {1} is not approved.").format(row.idx, row.invoice))
			if row.invoice in seen and not row.against_retention:
				frappe.throw(_("Row {0}: invoice {1} is twice; use one line per invoice (and one for its retention).").format(
					row.idx, row.invoice))
			seen.add(row.invoice)
			for field in ("amount", "tds", "penalty", "reward", "other_deduction"):
				if flt(row.get(field)) < 0:
					frappe.throw(_("Row {0}: amounts cannot be negative.").format(row.idx))
			row.outstanding = flt(inv.outstanding_amount)
			settles = flt(row.amount) + flt(row.tds) + flt(row.penalty) + flt(row.other_deduction) - flt(row.reward)
			if settles > flt(row.outstanding) + 1:
				frappe.throw(_("Row {0}: settles {1}, but invoice {2} has only {3} outstanding.").format(
					row.idx, frappe.format_value(settles, "Currency"), row.invoice_no or row.invoice,
					frappe.format_value(row.outstanding, "Currency")))
		self.check_atc_penalty()
		self.allocated_total = flt(sum(flt(r.amount) for r in self.allocations), 2)
		if self.allocated_total > flt(self.amount_received) + 1:
			frappe.throw(_("Allocated {0} is more than the amount received {1}.").format(
				frappe.format_value(self.allocated_total, "Currency"), frappe.format_value(self.amount_received, "Currency")))
		self.unallocated = flt(flt(self.amount_received) - self.allocated_total, 2)

	def check_atc_penalty(self):
		"""2026-11-28 B1: the ATC penalty is deducted once per certificate - warn when this receipt takes more
		penalty for a certificate than is still pending (already on an invoice or an earlier receipt)."""
		by_cert = {}
		for row in self.allocations:
			if flt(row.penalty) <= 0:
				continue
			cert = frappe.db.get_value("UG Invoice", row.invoice, "billing_certificate")
			if cert:
				by_cert.setdefault(cert, []).append(row)
		for cert, rows in by_cert.items():
			pending = atc_penalty_pending(cert, receipt=self.name)
			taken = sum(flt(r.penalty) for r in rows)
			if pending["penalty"] and taken > pending["pending"] + 1:
				frappe.msgprint(_("Certificate {0}: penalty {1} here, but only {2} of its ATC penalty {3} is still pending "
				                  "(the rest is already on an invoice / earlier receipt). Check it is not a double deduction.").format(
					cert, frappe.format_value(taken, "Currency"), frappe.format_value(pending["pending"], "Currency"),
					frappe.format_value(pending["penalty"], "Currency")), indicator="orange", title=_("Penalty"))

	def on_submit(self):
		refresh_invoices({r.invoice for r in self.allocations})

	def on_cancel(self):
		refresh_invoices({r.invoice for r in self.allocations})


def refresh_invoices(invoices):
	"""Rebuild each invoice's receipt lines from the submitted allocations, then its payment status."""
	for name in filter(None, invoices):
		rows = frappe.db.sql(
			"""select r.name as receipt, r.receipt_date, r.bank_reference, a.amount, a.tds, a.penalty, a.reward,
				a.other_deduction, a.against_retention
			from `tabUG Payment Allocation` a join `tabUG Payment Receipt` r on r.name = a.parent
			where a.parenttype = 'UG Payment Receipt' and r.docstatus = 1 and a.invoice = %s
			order by r.receipt_date, r.creation""",
			name, as_dict=True,
		)
		doc = frappe.get_doc("UG Invoice", name)
		doc.set("payments", [])
		for r in rows:
			doc.append("payments", r)
		doc.flags.ignore_permissions = True
		doc.save()


@frappe.whitelist()
def open_invoices(job_id=None, ug_site=None):
	"""Approved invoices with something outstanding, to allocate a receipt."""
	filters = {"docstatus": 1, "outstanding_amount": [">", 0]}
	if job_id:
		filters["job_id"] = job_id
	if ug_site:
		filters["ug_site"] = ug_site
	return frappe.get_list("UG Invoice", filters=filters, order_by="invoice_date asc",
	                       fields=["name", "invoice_no", "job_id", "ug_site", "invoice_date", "grand_total", "outstanding_amount",
	                               "retention_balance"])


def atc_penalty_pending(certificate, receipt=None):
	"""2026-11-28 B1: the ATC certificate's penalty (quality + performance) and how much of it is still to be
	deducted: minus penalties already put on its invoices and on other submitted receipts."""
	c = frappe.db.get_value("UG Billing Certificate", certificate,
	                        ["quality_penalty", "performance_penalty", "quality_penalty_reason", "performance_penalty_reason"],
	                        as_dict=True) or {}
	penalty = flt(c.get("quality_penalty")) + flt(c.get("performance_penalty"))
	invoices = frappe.get_all("UG Invoice", filters={"billing_certificate": certificate, "docstatus": 1},
	                          fields=["name", "penalty_amount"])
	on_invoices = sum(flt(i.penalty_amount) for i in invoices)
	names = [i.name for i in invoices] or [""]
	on_receipts = flt(frappe.db.sql(
		"""select sum(a.penalty) from `tabUG Payment Allocation` a join `tabUG Payment Receipt` r on r.name = a.parent
		where a.parenttype = 'UG Payment Receipt' and r.docstatus = 1 and r.name != %s and a.invoice in %s""",
		(receipt or "", tuple(names)))[0][0])
	reason = "; ".join(filter(None, [c.get("quality_penalty_reason"), c.get("performance_penalty_reason")]))
	return {"penalty": flt(penalty, 2), "pending": flt(max(penalty - on_invoices - on_receipts, 0), 2), "reason": reason,
	        "certificate": certificate}


@frappe.whitelist()
def expected_penalty(invoice, receipt=None):
	"""2026-11-28 B1: for a receipt line: the ATC penalty of the invoice's certificate still to deduct (once)."""
	frappe.has_permission("UG Invoice", "read", invoice, throw=True)
	cert = frappe.db.get_value("UG Invoice", invoice, "billing_certificate")
	return atc_penalty_pending(cert, receipt) if cert else {"penalty": 0, "pending": 0, "reason": ""}
