# Last edited: 2026-12-21  (tax invoice attached -> IRN / Ack read in the background after save; 2026-12-19: issue (submit) not by the one who made the invoice; print_pdf shared with the Vendor Work Order; 2026-12-15: Billing does the after-issue work (IRN, portal) - only the approver submits; Invoice Date editable, filled with the day the invoice is made; ATOC certificate back - ATOC - Execution 40% is the same stage as ATC - Execution; Enter IRN by hand from the IRP portal, QR made here; earlier 2026-12-11: a Stage Bill needs a submitted ATC certificate)
# Copyright (c) 2026, huda and contributors
"""UG Invoice — Airtel UG invoicing as per the client's process:

ATC certificate received (UG Billing Certificate) → Job ID and PO selection (lines of the latest
approved PO revision) → Invoice Draft (billing stages of that certificate, from UG Settings: ATC - Execution 40%,
ATC Service 30% + Material Reconciliation 10% + SD/BG 10% + Retention 10%) → Submit (2026-11-24: no
approval step; invoice no and system date are given then) → E-Invoice / IRN (from Tally) →
Document compilation (one PDF: invoice, certificate, PO, reconciliation) → Airtel portal submission →
Payment tracking (UG Payment Receipt allocations: received, TDS, penalty, reward, other deductions,
retention release) → Financial closure on the UG Site.

Checks: a billing stage is billed once per PO line (2026-11-28, was once per job); cumulative billing never exceeds a PO line; GSTIN / PAN /
state; one IRN per invoice; an issued invoice is changed only by cancel and amend, with a reason."""

import os
import re

import frappe

from underground.utils import can, check_not_own_entry  # 2026-12-19: + approval safety
from underground import einvoice_reader  # 2026-12-21: IRN / Ack read from the attached tax invoice
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_days, add_years, cint, flt, getdate, in_words, now_datetime, today

GSTIN_RE = re.compile(r"^\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
PAN_RE = re.compile(r"^[A-Z]{5}\d{4}[A-Z]$")
# 2026-11-28: approver roles from UG Settings -> Who Can Do What (roles_invoice_approver)
# Last-resort fallbacks only, when UG Settings is blank (the real values live in UG Settings).
# 2026-11-28: GSTIN / PAN / state codes removed from here - they come from ERPNext (underground.parties)
DEFAULTS = {
	"invoice_prefix": "BAL/UG", "default_sac": "998734", "gst_rate": 18, "retention_years": 1, "payment_follow_up_days": 30,
}
# Billing stages when UG Settings has none (the client's standard Airtel UG structure).
STANDARD_STAGES = [
	# 2026-11-28: ATC only - the old ATOC 40% stage is "ATC - Execution" on the ATC certificate
	{"milestone": "ATC - Execution", "percent": 40, "certificate": "ATC", "condition": "", "is_retention": 0, "retention_years": 0},
	# 2026-12-12: user's ask - ATOC back (In-Building too): the 40% on the ATOC, the same stage as "ATC - Execution"
	{"milestone": "ATOC - Execution", "percent": 40, "certificate": "ATOC", "same_as": "ATC - Execution", "condition": "",
	 "is_retention": 0, "retention_years": 0},
	{"milestone": "ATC - Service", "percent": 30, "certificate": "ATC", "condition": "ROW Permissions Received", "is_retention": 0,
	 "retention_years": 0},
	{"milestone": "ATC - Material Reconciliation", "percent": 10, "certificate": "ATC",
	 "condition": "Material Reconciliation Approved", "is_retention": 0, "retention_years": 0},
	{"milestone": "ATC - SD/BG Clearance", "percent": 10, "certificate": "ATC", "condition": "SD / BG Cleared",
	 "is_retention": 0, "retention_years": 0},
	{"milestone": "ATC - Retention", "percent": 10, "certificate": "ATC", "condition": "", "is_retention": 1, "retention_years": 1},
]
DOCUMENTS = [
	("Final Invoice / E-Invoice", 1),
	("ATC Certificate", 1),
	("PO Copy", 1),
	("Material Reconciliation Approval", 0),
]


def setting(field):
	value = frappe.db.get_single_value("UG Settings", field)
	return DEFAULTS.get(field) if value in (None, "") else value


def billing_stages():
	rows = frappe.get_all("UG Billing Milestone", filters={"parent": "UG Settings", "parenttype": "UG Settings"},
	                      fields=["milestone", "percent", "certificate", "same_as", "condition", "is_retention", "retention_years"],
	                      order_by="idx asc")
	return [frappe._dict(r) for r in rows] or [frappe._dict(r) for r in STANDARD_STAGES]


class UGInvoice(Document):
	def get_print_settings(self):
		"""2026-11-28: the "Signature" tick box in the print view, below Letter Head (Print Settings field)."""
		return ["ug_print_signature"]

	def onload(self):
		# 2026-12-11: "Generate e-Invoice" (India Compliance) is offered only when e-Invoice is on in GST Settings
		self.set_onload("ic_einvoice", ic_einvoice_on())

	def validate(self):
		self.set_from_certificate()
		self.set_defaults()
		self.set_milestones()
		self.set_po_details()
		self.calculate()
		self.check_gst()
		self.set_documents()
		self.set_payment_fields()
		self.set_status()
		einvoice_reader.queue_read(self)  # 2026-12-21: a new tax invoice file -> IRN / Ack read in the background

	def before_submit(self):
		"""Submit = issue the invoice: number, invoice date (2026-12-12: as entered, else today), statutory checks.
		2026-11-24: no approval step any more (client's choice): whoever may submit (UG Billing Invoicing, Billing
		Approver, Admin) issues it directly; the "Send for Approval" step is gone."""
		# 2026-12-15: Billing has the submit right only for the work after issue (IRN, portal); issuing stays with the approver
		if not can("roles_invoice_approver"):
			frappe.throw(_("Only the Billing Approver issues (submits) an invoice."), frappe.PermissionError)
		check_not_own_entry([self.owner], _("invoice"))  # 2026-12-19: issuing = approving: not by its maker
		if not self.items or not self.milestones:
			frappe.throw(_("The invoice needs billing stages and PO lines."))
		errors = self.gst_errors()
		if errors:
			frappe.throw("<br>".join(errors), title=_("GST / PAN Check"))
		self.check_duplicate_stages()
		# 2026-12-12: user's ask - the date the invoice was made (filled on creation), changeable before submit
		self.invoice_date = self.invoice_date or today()
		self.invoice_no = next_invoice_no(self.invoice_date)
		self.approved_by = frappe.session.user
		self.approved_on = now_datetime()
		self.calculate()
		self.set_payment_fields()
		self.status = "Approved"

	def on_submit(self):
		self.link_certificate()
		update_site_billing(self.ug_site)
		# 2026-12-04: test run on live - no approval step, so the CFO never heard of an issued bill
		from underground.utils import get_role_users, roles_for

		users = [u for role in roles_for("roles_invoice_approver") for u in get_role_users(role)]
		notify(users, self, _("Invoice {0} issued: {1}").format(self.invoice_no or self.name, self.node_id or self.ug_site),
		       _("{0} for {1} issued, grand total {2}.").format(self.bill_type or _("Bill"), self.node_id or self.ug_site,
		                                                          frappe.utils.fmt_money(self.grand_total, currency="INR")))

	def before_update_after_submit(self):
		self.check_irn()
		self.check_portal()
		self.set_documents()
		self.set_payment_fields()
		self.set_status()
		einvoice_reader.queue_read(self)  # 2026-12-21: same after submit (Documents can be added then)

	def on_update_after_submit(self):
		self.link_certificate()
		update_site_billing(self.ug_site)

	def before_cancel(self):
		if not can("roles_invoice_approver"):
			frappe.throw(_("Only the Billing Approver cancels an invoice."), frappe.PermissionError)
		if not (self.cancel_reason or "").strip():
			frappe.throw(_("An issued invoice is corrected only by cancelling it with a reason (and a credit note / "
			               "IRN cancellation in Tally). Enter the Cancellation Reason and update first."))
		if frappe.db.exists("UG Payment Allocation", {"invoice": self.name, "docstatus": 1}):
			frappe.throw(_("Payments are allocated to this invoice: cancel those receipts first."))

	def on_cancel(self):
		self.db_set("status", "Cancelled")
		self.link_certificate()
		update_site_billing(self.ug_site)

	# ------------------------------------------------------------ build
	def set_from_certificate(self):
		kind = self.invoice_kind or "Stage Bill"
		self.invoice_kind = kind
		# 2026-11-28 B4/B6: a Mobilization bill needs no ATC certificate; a Rate Difference bill may have none
		if kind != "Stage Bill" and not self.billing_certificate:
			if not self.ug_site:
				frappe.throw(_("Select the Project ID (UG Site)."))
			self.certificate_type = None
			self.bill_type = _("Mobilization Bill") if kind == "Mobilization" else _("Rate Difference")
			self.reward_amount = 0
			self.set_po_header()
			return
		cert = frappe.db.get_value("UG Billing Certificate", self.billing_certificate,
		                           ["ug_site", "certificate_type", "po_check", "performance_reward", "docstatus"], as_dict=True)
		if not cert:
			frappe.throw(_("Select the ATC / ATOC certificate."))  # 2026-12-12: ATOC back
		# 2026-12-11: Save -> Submit -> Invoice on the certificate
		if cert.docstatus != 1:
			frappe.throw(_("Submit the certificate {0} first.").format(self.billing_certificate))
		self.ug_site = cert.ug_site
		self.certificate_type = cert.certificate_type
		self.bill_type = f"{cert.certificate_type} Bill" if kind == "Stage Bill" else _("Rate Difference")
		# 2026-11-28 B1: the certificate's penalty is no longer put on the invoice by itself (Airtel deducts it at
		# payment, as on the client's own invoices): it is offered once on the Payment Receipt instead
		# (ug_payment_receipt.expected_penalty). The invoice penalty stays a manual, optional field.
		self.reward_amount = flt(cert.performance_reward)
		if cert.po_check == "Mismatch":
			frappe.msgprint(_("The PO number on the certificate does not match the site's PO: check it before billing."),
			                indicator="orange", alert=True)
		self.set_po_header()

	def set_po_header(self):
		if self.airtel_po:
			po = frappe.db.get_value("Airtel PO", self.airtel_po, ["po_no", "po_number", "rev_no", "po_date", "total_basic"],
			                         as_dict=True) or {}
			self.po_number = po.get("po_no") or po.get("po_number")
			self.po_revision = str(po.get("rev_no") or 0)
			self.po_date = po.get("po_date")
			self.po_value = flt(po.get("total_basic"))

	def set_defaults(self):
		# 2026-11-28: our GSTIN / PAN / state code from the ERPNext company + its address, Airtel's from the
		# customer's Billed To address (underground.parties), no longer from UG Settings
		from underground.parties import company_details, customer_details

		co, cust = company_details(), customer_details()
		self.supplier_gstin, self.supplier_pan, self.supplier_state_code = co.gstin, co.pan, co.state_code
		if not self.billed_to_gstin:
			self.billed_to_gstin = cust.gstin
		if not self.billed_to_state_code:
			self.billed_to_state_code = cust.state_code
		site = frappe.db.get_value("UG Site", self.ug_site, ["node_name", "node_id", "po_civil_length", "job_id",
		                                                     "po_number", "po_start_date", "po_amount"], as_dict=True) or {}
		if not self.site_label:
			length = flt(site.get("po_civil_length"))
			self.site_label = (site.get("node_name") or site.get("node_id") or self.ug_site) + (f"={length:g}Mts" if length else "")
		self.job_id = self.job_id or site.get("job_id")
		self.po_number = self.po_number or site.get("po_number")
		self.po_date = self.po_date or site.get("po_start_date")
		self.po_value = self.po_value or flt(site.get("po_amount"))
		sac = setting("default_sac")
		for row in self.items:
			row.hsn_sac = row.hsn_sac or sac

	def set_milestones(self):
		"""The stages of the certificate that are billable now; a draft keeps its picked stages."""
		# 2026-11-28 B4/B6: a Mobilization / Rate Difference bill is one 100% stage of its own lines
		if self.invoice_kind in ("Mobilization", "Rate Difference"):
			label = KIND_STAGE[self.invoice_kind]
			if [m.milestone for m in self.milestones] != [label]:
				self.set("milestones", [])
				self.append("milestones", {"milestone": label, "percent": 100})
			self.bill_percent = 100
			return
		if not self.milestones:
			for stage in eligible_stages(self.ug_site, self.certificate_type, exclude=self.name,
			                             certificate=self.billing_certificate):
				if stage.eligible:
					self.append("milestones", {"milestone": stage.milestone, "percent": stage.percent,
					                           "is_retention": stage.is_retention, "retention_years": stage.retention_years,
					                           "condition": stage.condition})
		if not self.milestones:
			frappe.throw(_("Nothing to bill on this {0}: its stages are already billed or their conditions are not met.").format(
				self.certificate_type))
		self.bill_percent = flt(sum(flt(m.percent) for m in self.milestones), 2)

	def check_duplicate_stages(self):
		"""2026-11-28 B5: a stage is billed once per PO LINE (not once per job), so lines of a later LA / extension
		PO can still be billed for stages already billed on the original lines."""
		billed = billed_pairs(self.ug_site, exclude=self.name)
		stages = {s.milestone: s for s in billing_stages()}
		again = []
		for m in self.milestones:
			# 2026-12-12: and its "Same Stage As" (ATOC - Execution / ATC - Execution)
			names = {m.milestone} | (same_stages(stages[m.milestone], stages.values()) if m.milestone in stages else set())
			for row in self.items:
				if any((row.po_line or "") in billed.get(n, set()) for n in names):
					again.append(f"{m.milestone} - {row.line_item or row.item_code or row.idx}")
		if again:
			frappe.throw(_("Already billed for these PO lines: {0}.").format(", ".join(dict.fromkeys(again))),
			             title=_("Duplicate Billing"))
		# 2026-11-28 B3: retention is claimed only after the ATC date + retention years
		if self.invoice_kind == "Stage Bill":
			claim = retention_claim_date(self.billing_certificate, self.milestones)
			if claim and getdate(today()) < getdate(claim):
				frappe.throw(_("Retention can be claimed from {0}.").format(frappe.format_value(claim, "Date")),
				             title=_("Retention Not Due"))

	def set_po_details(self):
		"""What each PO line was billed on other invoices, and no billing beyond the line."""
		billed = billed_by_line(self.ug_site, exclude=self.name)
		numbers = list(dict.fromkeys(row.po_number for row in self.items if row.po_number))
		if numbers:
			self.po_number = ", ".join(numbers)
		# 2026-11-28 B8: every PO's date, in the same order as the PO numbers
		dates = []
		for po in dict.fromkeys(row.airtel_po for row in self.items if row.airtel_po):
			date = frappe.db.get_value("Airtel PO", po, "po_date")
			if date:
				dates.append(frappe.utils.formatdate(date, "dd-MM-yyyy"))
		if not dates and self.po_date:
			dates = [frappe.utils.formatdate(self.po_date, "dd-MM-yyyy")]
		self.po_dates = ", ".join(dict.fromkeys(dates)) or None
		over = []
		for row in self.items:
			if not row.po_line:
				continue
			row.billed_before = flt(billed.get(row.po_line), 2)
			amount = flt(flt(row.qty) * flt(row.rate) * flt(self.bill_percent) / 100, 2)
			if flt(row.po_amount) and row.billed_before + amount > flt(row.po_amount) + 1:
				over.append(_("{0}: PO amount {1}, already billed {2}, this bill {3}").format(
					row.line_item or row.item_code or row.idx, frappe.format_value(row.po_amount, "Currency"),
					frappe.format_value(row.billed_before, "Currency"), frappe.format_value(amount, "Currency")))
		if over:
			frappe.throw("<br>".join(over), title=_("More than the PO"))

	def calculate(self):
		pct = flt(self.bill_percent)
		for row in self.items:
			row.amount = flt(flt(row.qty) * flt(row.rate) * pct / 100, 2)
		self.basic_amount = flt(sum(flt(r.amount) for r in self.items), 2)
		full = sum(flt(r.qty) * flt(r.rate) for r in self.items)
		for m in self.milestones:
			m.amount = flt(full * flt(m.percent) / 100, 2)
		if flt(self.penalty_amount) > self.basic_amount:
			frappe.throw(_("The penalty is more than the basic amount."))
		self.taxable_amount = flt(self.basic_amount - flt(self.penalty_amount), 2)
		rate = flt(setting("gst_rate"))
		same_state = (self.supplier_state_code or "").strip() == (self.billed_to_state_code or "").strip()
		self.tax_type = "CGST + SGST" if same_state else "IGST"
		if same_state:
			self.cgst_amount = self.sgst_amount = flt(self.taxable_amount * rate / 200, 2)
			self.igst_amount = 0
		else:
			self.cgst_amount = self.sgst_amount = 0
			self.igst_amount = flt(self.taxable_amount * rate / 100, 2)
		self.total_amount = flt(self.taxable_amount + self.cgst_amount + self.sgst_amount + self.igst_amount, 2)
		self.grand_total = flt(round(self.total_amount), 2)
		self.rounding_adjustment = flt(self.grand_total - self.total_amount, 2)
		self.amount_in_words = amount_words(self.grand_total)

	def gst_errors(self):
		errors = []
		for label, gstin, state, pan in (
			(_("Our"), self.supplier_gstin, self.supplier_state_code, self.supplier_pan),
			(_("Airtel"), self.billed_to_gstin, self.billed_to_state_code, None),
		):
			gstin = (gstin or "").strip().upper()
			if not GSTIN_RE.match(gstin):
				errors.append(_("{0} GSTIN {1} is not a valid GSTIN.").format(label, gstin or "-"))
				continue
			if state and gstin[:2] != str(state).strip().zfill(2):
				errors.append(_("{0} GSTIN {1} starts with {2}, but the state code is {3}.").format(label, gstin, gstin[:2], state))
			if pan is not None:
				if not PAN_RE.match((pan or "").strip().upper()):
					errors.append(_("Our PAN {0} is not a valid PAN.").format(pan or "-"))
				elif gstin[2:12] != pan.strip().upper():
					errors.append(_("Our PAN {0} does not match the GSTIN {1}.").format(pan, gstin))
		return errors

	def check_gst(self):
		errors = self.gst_errors()
		self.gst_check = "\n".join(errors) if errors else _("GSTIN, PAN and state codes OK ({0}).").format(self.tax_type)

	def set_documents(self):
		if not self.documents:
			for document_type, required in DOCUMENTS:
				if document_type == "Material Reconciliation Approval":
					required = int(any("Reconciliation" in (m.milestone or "") for m in self.milestones))
				self.append("documents", {"document_type": document_type, "required": required})
		cert_file = frappe.db.get_value("UG Billing Certificate", self.billing_certificate, "attachment") \
			if self.billing_certificate else None
		# 2026-11-28 B7: the copies of ALL POs of the job (main, LA / extension, revised, MOB), not only the main one
		po_files = job_po_files(self.ug_site, [row.airtel_po for row in self.items] + [self.airtel_po])
		po_file = po_files[0] if po_files else None
		have = {row.attachment for row in self.documents if row.document_type == "PO Copy" and row.attachment}
		for extra in po_files[1:]:
			if extra not in have:
				self.append("documents", {"document_type": "PO Copy", "required": 0, "attachment": extra})
				have.add(extra)
		# 2026-11-21: the Airtel-approved Material Reco mail of the job (made by the system) joins the pack
		reco = frappe.db.get_value("UG Material Reco", {"ug_site": self.ug_site, "status": "Approved"},
		                           ["approval_mail", "approval_pdf"], as_dict=True, order_by="approved_on desc")
		reco_file = reco and (reco.approval_mail or reco.approval_pdf)
		auto = {"ATC Certificate": cert_file, "PO Copy": po_file, "Final Invoice / E-Invoice": self.signed_invoice,
		        "Material Reconciliation Approval": reco_file}
		for row in self.documents:
			# 2026-11-23: a signed e-invoice attached later replaces the system's own invoice PDF in the pack
			if row.document_type == "Final Invoice / E-Invoice" and self.signed_invoice:
				row.attachment = self.signed_invoice
			elif not row.attachment and auto.get(row.document_type):
				row.attachment = auto[row.document_type]
		self.documents_complete = int(all(row.attachment for row in self.documents
		                                  if row.required and row.document_type != "Final Invoice / E-Invoice"))

	def check_irn(self):
		irn = (self.irn or "").strip()
		if not irn:
			return
		if len(irn) != 64:
			frappe.throw(_("The IRN has {0} characters; an e-invoice IRN has 64.").format(len(irn)))
		other = frappe.db.get_value("UG Invoice", {"irn": irn, "name": ["!=", self.name], "docstatus": ["<", 2]}, "invoice_no")
		if other:
			frappe.throw(_("This IRN is already on invoice {0}.").format(other), title=_("Duplicate IRN"))
		previous = self.get_doc_before_save()
		if previous and not previous.irn:
			self.einvoice_log = "\n".join(filter(None, [self.einvoice_log, _("{0}: IRN recorded by {1}").format(
				now_datetime().strftime("%d-%m-%Y %H:%M"), frappe.session.user)]))

	def check_portal(self):
		previous = self.get_doc_before_save()
		changed = previous and previous.portal_status != self.portal_status
		# 2026-11-21: the portal pack is made by itself when the signed e-invoice from Tally is attached
		if self.signed_invoice and (not previous or previous.signed_invoice != self.signed_invoice):
			self.set_documents()
			self.document_pack = build_pack(self)["file_url"]
		# 2026-11-23: once the IRN is in, the system's own invoice PDF (with IRN and QR) is the final invoice
		# and the portal pack is made at once; a signed PDF attached later replaces it
		elif self.irn and (not previous or previous.irn != self.irn) and not self.signed_invoice:
			self.set_documents()
			self.document_pack = build_pack(self)["file_url"]
		if self.portal_status in ("Submitted", "Accepted") and changed:
			if not self.irn:
				frappe.throw(_("Enter the IRN of the e-invoice before submitting on the portal."))
			if not self.document_pack:
				self.set_documents()
				self.document_pack = build_pack(self)["file_url"]
		if not changed:
			return
		if self.portal_status == "Submitted":
			self.portal_submitted_on = today()
			if previous.portal_status == "Rejected":
				self.resubmission_count = cint(self.resubmission_count) + 1
		if self.portal_status == "Accepted" and not self.portal_accepted_on:
			self.portal_accepted_on = today()
		self.append("portal_log", {"log_date": today(), "portal_status": self.portal_status, "portal_ref_no": self.portal_ref_no,
		                           "remarks": self.rejection_reason if self.portal_status == "Rejected" else None})

	# ------------------------------------------------------------ payments
	def set_payment_fields(self):
		rows = self.payments or []
		self.received_total = flt(sum(flt(p.amount) for p in rows), 2)
		self.tds_total = flt(sum(flt(p.tds) for p in rows), 2)
		self.penalty_deducted = flt(sum(flt(p.penalty) for p in rows), 2)
		self.reward_total = flt(sum(flt(p.reward) for p in rows), 2)
		self.other_deduction_total = flt(sum(flt(p.other_deduction) for p in rows), 2)
		settled = self.received_total + self.tds_total + self.penalty_deducted + self.other_deduction_total - self.reward_total
		self.outstanding_amount = flt(flt(self.grand_total) - settled, 2) if self.docstatus == 1 else flt(self.grand_total)
		ret_pct = sum(flt(m.percent) for m in self.milestones if m.is_retention)
		self.retention_amount = flt(flt(self.grand_total) * ret_pct / flt(self.bill_percent), 2) if flt(self.bill_percent) else 0
		years = max([cint(m.retention_years) for m in self.milestones if m.is_retention] or [0]) or cint(setting("retention_years")) or 1
		signoff = frappe.db.get_value("UG Billing Certificate", self.billing_certificate,
		                              ["at_clearance_date", "certificate_date"], as_dict=True) if self.billing_certificate else None
		start = (signoff and (signoff.at_clearance_date or signoff.certificate_date)) or self.invoice_date
		self.retention_due_date = add_years(start, years) if ret_pct and start else None
		self.retention_released = flt(sum(flt(p.amount) + flt(p.tds) + flt(p.penalty) + flt(p.other_deduction) - flt(p.reward)
		                                  for p in rows if p.against_retention), 2)
		# 2026-12-04: test run on live - Airtel paid the whole invoice (outstanding 0) but retention still showed
		# 46,070 due. Retention held is part of what is still outstanding, so it can never be more than that.
		held = self.retention_amount - self.retention_released
		if self.docstatus == 1:
			held = min(held, self.outstanding_amount)
		self.retention_balance = flt(max(held, 0), 2)
		dates = [getdate(p.receipt_date) for p in rows if p.receipt_date]
		self.last_payment_date = max(dates) if dates else None
		if self.docstatus == 1:
			self.payment_status = "Paid" if self.outstanding_amount <= 1 else "Partly Paid" if settled > 0 else "Unpaid"
			due_now = self.outstanding_amount - self.retention_balance
			start = self.last_payment_date or self.portal_submitted_on or self.invoice_date
			self.follow_up_date = add_days(start, cint(setting("payment_follow_up_days")) or 30) if due_now > 1 and start else None

	def set_status(self):
		if self.docstatus == 2:
			self.status = "Cancelled"
		elif self.docstatus == 0:
			self.status = "Draft"  # 2026-11-24: no Pending Approval / Returned any more
		elif self.payment_status == "Paid":
			self.status = "Paid"
		elif self.payment_status == "Partly Paid":
			self.status = "Partly Paid"
		elif self.portal_status == "Accepted":
			self.status = "Accepted"
		elif self.portal_status == "Rejected":
			self.status = "Rejected"
		elif self.portal_status == "Submitted":
			self.status = "On Portal"
		elif self.irn:
			self.status = "E-Invoiced"
		else:
			self.status = "Approved"

	def link_certificate(self):
		if not self.billing_certificate:  # 2026-11-28 B4: a Mobilization bill has no certificate
			return
		frappe.db.set_value("UG Billing Certificate", self.billing_certificate,
		                    {"invoice": None if self.docstatus == 2 else self.name, "invoice_status": self.status},
		                    update_modified=False)


# ------------------------------------------------------------ helpers
def financial_year(date):
	"""2026-11-16 -> '2627' (April to March)."""
	d = getdate(date)
	start = d.year if d.month >= 4 else d.year - 1
	return f"{start % 100:02d}{(start + 1) % 100:02d}"


def next_invoice_no(date):
	prefix = f"{(setting('invoice_prefix') or 'BAL/UG').strip().rstrip('/')}/{financial_year(date)}/"
	used = frappe.db.sql("select invoice_no from `tabUG Invoice` where invoice_no like %s and docstatus > 0",
	                     (prefix.replace("%", "\\%") + "%",))
	highest = max((cint(no.rsplit("/", 1)[-1]) for (no,) in used if no), default=0)
	if financial_year(date) == financial_year(today()):
		highest = max(highest, cint(frappe.db.get_single_value("UG Settings", "last_invoice_no")))
	return f"{prefix}{highest + 1}"


def amount_words(amount):
	words = in_words(cint(round(flt(amount))), in_million=False).replace(" and ", " ").replace(",", "").replace("-", " ")
	return f"INR - {words.title()} Only"


def line_key(line):
	return f"{line.get('airtel_po') or ''}|{line.get('line_item') or line.get('item_code') or ''}|{(line.get('description') or '')[:60]}"


def billed_by_line(site, exclude=None):
	rows = frappe.db.sql(
		"""select i.po_line, sum(i.amount) from `tabUG Invoice Item` i join `tabUG Invoice` v on v.name = i.parent
		where i.parenttype = 'UG Invoice' and v.docstatus = 1 and v.ug_site = %s and v.name != %s and ifnull(i.po_line, '') != ''
		group by i.po_line""",
		(site, exclude or ""),
	)
	return {k: flt(v) for k, v in rows}


def billed_stages(site, exclude=None):
	"""Billing stages already on an invoice of the job (drafts awaiting approval included)."""
	rows = frappe.db.sql(
		"""select m.milestone from `tabUG Invoice Milestone` m join `tabUG Invoice` v on v.name = m.parent
		where m.parenttype = 'UG Invoice' and v.docstatus < 2 and v.ug_site = %s and v.name != %s""",
		(site, exclude or ""),
	)
	return {r[0] for r in rows}


def same_stages(stage, stages):
	"""2026-12-12: the stages billed as one with this one (UG Settings -> Billing Stages -> Same Stage As, both ways)."""
	out = {stage.same_as} if stage.get("same_as") else set()
	out |= {s.milestone for s in stages if s.get("same_as") == stage.milestone}
	out.discard(stage.milestone)
	return out


def billed_pairs(site, exclude=None):
	"""2026-11-28 B5: {stage: {po_line keys}} already on an invoice of the job (drafts included) - a stage is
	billed once per PO line."""
	rows = frappe.db.sql(
		"""select m.milestone, ifnull(i.po_line, '') from `tabUG Invoice Milestone` m
		join `tabUG Invoice` v on v.name = m.parent
		join `tabUG Invoice Item` i on i.parent = v.name and i.parenttype = 'UG Invoice'
		where m.parenttype = 'UG Invoice' and v.docstatus < 2 and v.ug_site = %s and v.name != %s""",
		(site, exclude or ""),
	)
	out = {}
	for milestone, po_line in rows:
		out.setdefault(milestone, set()).add(po_line)
	return out


def is_mobilization_line(line, site_is_mob=False):
	return site_is_mob or (line.get("scope") or "") == "Mobilization"


def stage_lines(site):
	"""2026-11-28 B5: the job's current PO lines that stage bills apply to (not replaced, not mobilization)."""
	doc = frappe.get_doc("UG Site", site)
	return [line_key(l.as_dict()) for l in doc.get("po_lines") or []
	        if not cint(l.superseded) and not is_mobilization_line(l, cint(doc.is_mobilization))]


def retention_with_atc():
	"""2026-11-28: UG Settings "Bill Retention with ATC" (on until changed): the client bills 100% on the ATC
	(Service Bill 100%, e.g. BAL/UG/2627/06) and Airtel holds the retention at payment - then no 1-year gate."""
	row = frappe.db.sql("select value from `tabSingles` where doctype='UG Settings' and field='retention_with_atc'")
	return True if not row or row[0][0] in (None, "") else bool(cint(row[0][0]))


def retention_claim_date(certificate, stages):
	"""2026-11-28 B3: the day the retention stage(s) may be billed: ATC (AT clearance / certificate) date +
	the stage's retention years (UG Settings), else None when no retention stage is in `stages`."""
	years = [cint(s.get("retention_years")) for s in stages if cint(s.get("is_retention"))]
	if not years or not certificate or retention_with_atc():
		return None
	c = frappe.db.get_value("UG Billing Certificate", certificate, ["at_clearance_date", "certificate_date"], as_dict=True)
	start = c and (c.at_clearance_date or c.certificate_date)
	return add_years(start, max(years) or cint(setting("retention_years")) or 1) if start else None


def job_po_files(site, airtel_pos=None):
	"""2026-11-28 B7: PO PDFs of every PO of the job: the picked lines' POs first, then the site's PO, PO History
	(original, LA / extension, revised, MOB) and Mobilization PO - each file once."""
	files = []
	for po in filter(None, airtel_pos or []):
		files.append(frappe.db.get_value("Airtel PO", po, "po_file"))
	s = frappe.db.get_value("UG Site", site, ["po_copy", "mo_po_copy"], as_dict=True) or {}
	files.append(s.get("po_copy"))
	files += frappe.get_all("UG PO History", filters={"parent": site, "parenttype": "UG Site"}, pluck="po_copy",
	                        order_by="idx asc")
	files.append(s.get("mo_po_copy"))
	files += frappe.get_all("Airtel PO", filters={"name": ["in", list({l for l in frappe.get_all(
		"Airtel PO Line", filters={"ug_site": site}, pluck="parent")}) or [""]]}, pluck="po_file")
	return list(dict.fromkeys(f for f in files if f))


def stage_condition_met(site, condition):
	if not condition:
		return True, ""
	s = frappe.db.get_value("UG Site", site, ["reconciliation_status", "sd_bg_recovery_status", "sd_bg_outstanding",
	                                          "row_overall_status"], as_dict=True) or {}
	if condition == "ROW Permissions Received":
		return s.get("row_overall_status") in ("All Received", "Not Required"), _("ROW permissions are {0}").format(
			s.get("row_overall_status") or "Pending")
	if condition == "Material Reconciliation Approved":
		return s.get("reconciliation_status") == "Approved", _("material reconciliation is {0}").format(s.get("reconciliation_status") or "Pending")
	if condition == "SD / BG Cleared":
		ok = s.get("sd_bg_recovery_status") in ("Recovered", "NA") or not flt(s.get("sd_bg_outstanding"))
		return ok, _("SD / BG outstanding {0}").format(frappe.format_value(s.get("sd_bg_outstanding"), "Currency"))
	return True, ""


def eligible_stages(site, certificate_type, exclude=None, certificate=None):
	# 2026-11-28 B5: a stage stays billable while any current PO line has not had it yet (LA lines added later)
	billed = billed_pairs(site, exclude)
	lines = stage_lines(site)
	out = []
	stages = billing_stages()
	for stage in stages:
		# each stage is billed on its own certificate (2026-12-12: ATC or ATOC)
		if stage.certificate != certificate_type:
			continue
		ok, why = stage_condition_met(site, stage.condition)
		# 2026-12-12: a stage and its "Same Stage As" (ATOC - Execution / ATC - Execution) are billed once between them
		done = set(billed.get(stage.milestone, set()))
		for other in same_stages(stage, stages):
			done |= billed.get(other, set())
		stage.pending_lines = [k for k in lines if k not in done]
		stage.billed = bool(done) and not stage.pending_lines
		# 2026-11-28 B3: retention only from the ATC date + retention years
		claim = retention_claim_date(certificate, [stage]) if cint(stage.is_retention) else None
		if ok and claim and getdate(today()) < getdate(claim):
			ok, why = False, _("Retention claim from {0}").format(frappe.format_value(claim, "Date"))
		stage.claim_date = claim
		stage.eligible = ok and not stage.billed
		stage.reason = _("already billed") if stage.billed else ("" if ok else why)
		out.append(stage)
	return out


@frappe.whitelist()
def get_billing_options(certificate, invoice=None):
	"""For the invoice form: the job, its billing stages (eligible or why not), and its POs with lines."""
	cert = frappe.get_doc("UG Billing Certificate", certificate)
	cert.check_permission("read")
	site = frappe.get_doc("UG Site", cert.ug_site)
	stages = eligible_stages(site.name, cert.certificate_type, exclude=invoice, certificate=certificate)
	billed = billed_by_line(site.name, exclude=invoice)
	pairs = billed_pairs(site.name, exclude=invoice)
	pos = {}
	for line in site.get("po_lines") or []:
		# 2026-11-28 B4: mobilization lines are billed on a Mobilization bill (100%, no ATC), not on ATC stages
		if is_mobilization_line(line, cint(site.is_mobilization)):
			continue
		po = line.airtel_po or ""
		entry = pos.setdefault(po, {"airtel_po": po, "lines": []})
		key = line_key(line.as_dict())
		amount = flt(line.amount) or flt(line.qty) * flt(line.rate)
		entry["lines"].append({
			"po_line": key, "airtel_po": line.airtel_po, "line_item": line.line_item, "item_code": line.item_code, "scope": line.scope,
			"description": line.description, "qty": flt(line.qty), "uom": line.uom, "rate": flt(line.rate),
			"amount": flt(amount, 2), "billed": flt(billed.get(key), 2), "balance": flt(amount - flt(billed.get(key)), 2),
			"superseded": cint(line.superseded),
			# 2026-11-28 B2 / B5: PO lengths of the line (for the ATC length) and the stages it already had
			"civil_length": flt(line.civil_length), "optical_length": flt(line.optical_length),
			"billed_stages": sorted(m for m, keys in pairs.items() if key in keys),
		})
	for po, entry in pos.items():
		meta = frappe.db.get_value("Airtel PO", po, ["po_no", "rev_no", "po_date", "po_type", "total_basic"], as_dict=True) if po else None
		entry.update(meta or {"po_no": site.po_number, "rev_no": site.po_rev_no})
		for l in entry["lines"]:
			l["po_number"] = entry.get("po_no") or po
	return {
		"ug_site": site.name, "job_id": site.job_id, "node_id": site.node_id, "site_label": site.node_name,
		"certificate_type": cert.certificate_type, "po_on_certificate": cert.po_number_on_certificate, "po_check": cert.po_check,
		"stages": [dict(s) for s in stages], "pos": list(pos.values()),
		# 2026-11-28 B2: billed qty defaults to the lengths on the ATC
		"cert_civil_length": flt(cert.civil_length), "cert_optical_length": flt(cert.optical_length),
	}


# 2026-11-28 B4/B6: the single 100% stage of a Mobilization / Rate Difference bill
KIND_STAGE = {"Mobilization": "Mobilization", "Rate Difference": "Rate Difference"}


@frappe.whitelist()
def get_kind_options(site, kind, invoice=None):
	"""2026-11-28 B4/B6: the lines a Mobilization or Rate Difference bill can take.
	Mobilization: the job's mobilization PO lines (100%, no ATC), with what is billed already.
	Rate Difference: for each line billed on stage bills at an old rate, the current (revised PO) line of the same
	item at a higher rate: qty = billed qty x billed %, rate = new rate - old rate."""
	frappe.has_permission("UG Site", "read", site, throw=True)
	doc = frappe.get_doc("UG Site", site)
	pairs = billed_pairs(site, exclude=invoice)
	done = pairs.get(KIND_STAGE.get(kind), set())
	po_no = lambda po: (frappe.db.get_value("Airtel PO", po, "po_no") if po else None) or doc.po_number  # noqa: E731
	lines = []
	if kind == "Mobilization":
		billed = billed_by_line(site, exclude=invoice)
		for l in doc.get("po_lines") or []:
			if cint(l.superseded) or not is_mobilization_line(l, cint(doc.is_mobilization)):
				continue
			key = line_key(l.as_dict())
			amount = flt(l.amount) or flt(l.qty) * flt(l.rate)
			lines.append({"po_line": key, "airtel_po": l.airtel_po, "po_number": po_no(l.airtel_po), "line_item": l.line_item,
			              "item_code": l.item_code, "description": l.description, "uom": l.uom, "qty": flt(l.qty),
			              "rate": flt(l.rate), "amount": flt(amount, 2), "billed": flt(billed.get(key), 2),
			              "done": key in done})
		return {"lines": lines, "job_id": doc.job_id, "site_label": doc.node_id}
	# Rate Difference
	old = frappe.db.sql(
		"""select i.po_line, i.item_code, i.line_item, i.qty, i.rate, v.bill_percent
		from `tabUG Invoice Item` i join `tabUG Invoice` v on v.name = i.parent
		where i.parenttype = 'UG Invoice' and v.docstatus = 1 and v.ug_site = %s and v.name != %s
		and ifnull(v.invoice_kind, 'Stage Bill') = 'Stage Bill'""", (site, invoice or ""), as_dict=True)
	current = [l for l in doc.get("po_lines") or [] if not cint(l.superseded)
	           and not is_mobilization_line(l, cint(doc.is_mobilization))]
	by_line = {}
	for r in old:
		b = by_line.setdefault(r.po_line, {"item_code": r.item_code, "line_item": r.line_item, "rate": flt(r.rate),
		                                   "qty_pct": 0, "qty": 0, "pct": 0})
		b["qty_pct"] += flt(r.qty) * flt(r.bill_percent) / 100
		b["qty"] = max(b["qty"], flt(r.qty))
		b["pct"] += flt(r.bill_percent)
	for old_key, b in by_line.items():
		same = [l for l in current if l.item_code and l.item_code == b["item_code"] and line_key(l.as_dict()) != old_key]
		new = next((l for l in same if l.line_item == b["line_item"]), same[0] if same else None)
		if not new or flt(new.rate) <= b["rate"]:
			continue
		key = line_key(new.as_dict())
		lines.append({"po_line": key, "airtel_po": new.airtel_po, "po_number": po_no(new.airtel_po), "line_item": new.line_item,
		              "item_code": new.item_code,
		              "description": _("Rate difference: {0} (rate {1} -> {2}, {3:g} x {4:g}% billed)").format(
		                  new.description or new.item_code, flt(b["rate"], 2), flt(new.rate, 2), b["qty"], b["pct"]),
		              "uom": new.uom, "qty": flt(b["qty_pct"], 3), "rate": flt(flt(new.rate) - b["rate"], 2),
		              "amount": flt(b["qty_pct"] * (flt(new.rate) - b["rate"]), 2), "billed": 0, "done": key in done})
	return {"lines": lines, "job_id": doc.job_id, "site_label": doc.node_id}


# 2026-11-28: send_for_approval / approve / return_for_correction removed - invoices have no approval step
# (client decision 2026-11-24); Submit issues the invoice.


@frappe.whitelist()
def compile_documents(name):
	"""One PDF for the portal: final invoice (signed e-invoice if attached, else the print), the ATC / ATOC
	certificate, the PO copy and the material reconciliation approval (and any other attached pack document)."""
	doc = frappe.get_doc("UG Invoice", name)
	doc.check_permission("write")
	if doc.docstatus != 1:
		frappe.throw(_("Approve the invoice first."))
	# 2026-11-23: documents that came in after approval (e.g. the reco approval mail) are picked up again
	doc.set_documents()
	for row in doc.documents:
		if not row.is_new() and row.attachment:
			frappe.db.set_value(row.doctype, row.name, "attachment", row.attachment, update_modified=False)
	doc.db_set("documents_complete", doc.documents_complete, update_modified=False)
	result = build_pack(doc)
	doc.db_set("document_pack", result["file_url"])
	return result


INVOICE_PRINT_FORMAT = "UG Invoice - Client"


def invoice_pdf(doc):
	"""2026-11-23: the client-format invoice as PDF. Frappe's PDF (wkhtmltopdf) first; when that fails (on this
	server wkhtmltopdf stops with a network error while fetching the page's own CSS / logo), WeasyPrint makes
	it from the same HTML, reading the assets and files straight from the disk."""
	return print_pdf(doc, INVOICE_PRINT_FORMAT)  # 2026-12-16: shared with the Vendor Work Order


def print_pdf(doc, print_format):
	"""2026-12-16: any record's print as PDF (was inside invoice_pdf): Frappe's PDF first, else WeasyPrint from disk."""
	try:
		return frappe.get_print(doc.doctype, doc.name, print_format=print_format, as_pdf=True, doc=doc)
	except Exception:
		pass
	from frappe.utils import get_url
	from weasyprint import HTML

	html = frappe.get_print(doc.doctype, doc.name, print_format=print_format, doc=doc, no_letterhead=1)
	html = re.sub(r"<script\b.*?</script>", "", html, flags=re.S | re.I)
	html = html.replace(get_url().rstrip("/") + "/", "/")
	sites = os.path.abspath(frappe.local.sites_path)
	site = os.path.abspath(frappe.get_site_path())
	for prefix, folder in (("/assets/", os.path.join(sites, "assets")), ("/private/files/", os.path.join(site, "private", "files")),
	                       ("/files/", os.path.join(site, "public", "files"))):
		html = re.sub(r'((?:src|href)=["\']|url\(["\']?)' + re.escape(prefix),
		              lambda m, folder=folder: m.group(1) + "file://" + folder.replace(os.sep, "/") + "/", html)
	return HTML(string=html, base_url=site).write_pdf()


def build_pack(doc):
	"""2026-11-21: the consolidated portal PDF of an invoice (used by the button and automatically)."""
	import io

	from frappe.utils.file_manager import save_file
	from pypdf import PdfReader, PdfWriter

	writer, used, missing = PdfWriter(), [], []

	def add_pdf(content, label):
		try:
			for page in PdfReader(io.BytesIO(content)).pages:
				writer.add_page(page)
			used.append(label)
		except Exception:
			missing.append(label)

	def add_file(url, label):
		if not url:
			return
		try:
			content = frappe.get_doc("File", {"file_url": url}).get_content()
		except Exception:
			missing.append(label)
			return
		ext = os.path.splitext(url.lower())[1]
		if ext == ".pdf":
			add_pdf(content, label)
		elif ext in (".jpg", ".jpeg", ".png"):
			from PIL import Image

			out = io.BytesIO()
			Image.open(io.BytesIO(content)).convert("RGB").save(out, "PDF", resolution=150)
			add_pdf(out.getvalue(), label)
		else:
			missing.append(f"{label} ({ext or 'file'} is not PDF / image)")

	safe = re.sub(r"[^A-Za-z0-9]+", "-", doc.invoice_no or doc.name).strip("-")
	if doc.signed_invoice:
		add_file(doc.signed_invoice, _("Final e-invoice"))
	else:
		try:
			# 2026-11-23: printed from the doc in hand (so a just-entered IRN / QR is on it), kept as the Final Invoice file
			content = invoice_pdf(doc)
			add_pdf(content, _("Invoice"))
			invoice_url = save_file(f"{safe}-invoice.pdf", content, "UG Invoice", doc.name, is_private=1).file_url
			for row in doc.documents:
				if row.document_type == "Final Invoice / E-Invoice":
					row.attachment = invoice_url
					if not row.is_new() and frappe.db.exists(row.doctype, row.name):
						frappe.db.set_value(row.doctype, row.name, "attachment", invoice_url, update_modified=False)
		except Exception:
			frappe.log_error(title=f"Invoice PDF not made for {doc.name}")
			missing.append(_("Invoice (the server could not print it: attach the signed e-invoice PDF and compile again)"))
	order = ["ATC Certificate", "PO Copy", "Material Reconciliation Approval"]
	rows = sorted([r for r in doc.documents if r.attachment and r.document_type != "Final Invoice / E-Invoice"],
	              key=lambda r: order.index(r.document_type) if r.document_type in order else 99)
	for row in rows:
		add_file(row.attachment, row.document_type)
	out = io.BytesIO()
	writer.write(out)
	file_doc = save_file(f"{safe}-portal-pack.pdf", out.getvalue(), "UG Invoice", doc.name, is_private=1)
	return {"file_url": file_doc.file_url, "included": used, "missing": missing}


def role_users(role):
	from underground.utils import get_role_users

	return get_role_users(role)


def notify(users, doc, subject, message):
	for user in set(filter(None, users)) - {frappe.session.user}:
		frappe.get_doc({"doctype": "Notification Log", "for_user": user, "type": "Alert", "document_type": doc.doctype,
		                "document_name": doc.name, "subject": subject[:140], "email_content": message}).insert(ignore_permissions=True)


@frappe.whitelist()
def download_excel(name):
	"""The invoice as an Excel file in the client's own bill format."""
	from underground.invoice_excel import make_invoice_xlsx

	doc = frappe.get_doc("UG Invoice", name)
	doc.check_permission("read")
	content = make_invoice_xlsx(doc)
	safe = re.sub(r"[^A-Za-z0-9]+", "-", doc.invoice_no or doc.name).strip("-")
	frappe.response.filename = f"Excel - {safe}.xlsx"
	frappe.response.filecontent = content
	frappe.response.type = "download"


# ------------------------------------------------------------ site rollup
def update_site_billing(site):
	"""Billing tab of the site from its approved invoices: invoice no / date / amount / status, retention,
	and the financial progress of the job (billed %, invoiced, received, deductions, outstanding)."""
	if not site or not frappe.db.exists("UG Site", site):
		return
	invoices = frappe.get_all("UG Invoice", filters={"ug_site": site, "docstatus": 1},
	                          fields=["invoice_no", "invoice_date", "grand_total", "basic_amount", "status", "bill_percent",
	                                  "retention_amount", "retention_due_date", "retention_balance", "received_total",
	                                  "tds_total", "penalty_deducted", "penalty_amount", "other_deduction_total",
	                                  "outstanding_amount", "reward_total", "invoice_kind"],
	                          order_by="invoice_date asc, creation asc")
	values = {"invoice_number": None, "invoice_date": None, "invoice_amount": 0, "billing_status": "Pending",
	          "billed_percent": 0, "invoiced_basic": 0, "payment_received": 0, "outstanding_receivable": 0,
	          "retention_outstanding": 0, "deductions_total": 0, "realization_percent": 0}
	if invoices:
		statuses = {i.status for i in invoices}
		values.update({
			"invoice_number": ", ".join(i.invoice_no for i in invoices if i.invoice_no)[:140],
			"invoice_date": invoices[-1].invoice_date,
			"invoice_amount": flt(sum(flt(i.grand_total) for i in invoices), 2),
			"billing_status": "Paid" if statuses == {"Paid"} else "Approved" if statuses & {"Accepted", "Partly Paid", "Paid"} else "Submitted",
			# 2026-11-28: billed % of the PO counts stage bills only (not Mobilization / Rate Difference bills)
			"billed_percent": flt(sum(flt(i.bill_percent) for i in invoices if (i.invoice_kind or "Stage Bill") == "Stage Bill"), 2),
			"invoiced_basic": flt(sum(flt(i.basic_amount) for i in invoices), 2),
			"payment_received": flt(sum(flt(i.received_total) for i in invoices), 2),
			"outstanding_receivable": flt(sum(flt(i.outstanding_amount) for i in invoices), 2),
			"retention_outstanding": flt(sum(flt(i.retention_balance) for i in invoices), 2),
			"deductions_total": flt(sum(flt(i.tds_total) + flt(i.penalty_deducted) + flt(i.penalty_amount)
			                            + flt(i.other_deduction_total) for i in invoices), 2),
			"retention_amount": flt(sum(flt(i.retention_amount) for i in invoices), 2),
		})
		total = sum(flt(i.grand_total) for i in invoices)
		values["realization_percent"] = flt(values["payment_received"] / total * 100, 1) if total else 0
		dues = [getdate(i.retention_due_date) for i in invoices if i.retention_due_date]
		values["retention_due_date"] = min(dues) if dues else None
		if values["retention_amount"] and not values["retention_outstanding"]:
			values["retention_recovery_status"] = "Recovered"
	frappe.db.set_value("UG Site", site, values, update_modified=False)


@frappe.whitelist()
def close_financially(site, reopen=0):
	"""Financial closure of a job: all billing stages billed, every invoice settled and retention released."""
	if not can("roles_invoice_approver"):
		frappe.throw(_("Only the Billing Approver closes a job financially."), frappe.PermissionError)
	if cint(reopen):
		frappe.db.set_value("UG Site", site, {"financial_status": "Open", "financial_closure_date": None})
		return "Open"
	problems = []
	billed = billed_stages(site)
	# 2026-12-12: a stage counts as billed when its "Same Stage As" was billed (ATOC - Execution / ATC - Execution);
	# of such a pair only one is needed
	stages = billing_stages()
	missing, seen = [], set()
	for s in stages:
		group = {s.milestone} | same_stages(s, stages)
		if group & seen:
			continue
		seen |= group
		if not group & set(billed):
			missing.append(" / ".join(sorted(group)))
	if missing:
		problems.append(_("Not billed: {0}").format(", ".join(missing)))
	open_inv = frappe.get_all("UG Invoice", filters={"ug_site": site, "docstatus": 0}, pluck="name")
	if open_inv:
		problems.append(_("Invoices still in draft / approval: {0}").format(", ".join(open_inv)))
	for inv in frappe.get_all("UG Invoice", filters={"ug_site": site, "docstatus": 1},
	                          fields=["invoice_no", "outstanding_amount", "retention_balance"]):
		if flt(inv.outstanding_amount) > 1:
			problems.append(_("{0}: {1} outstanding (retention {2})").format(
				inv.invoice_no, frappe.format_value(inv.outstanding_amount, "Currency"),
				frappe.format_value(inv.retention_balance, "Currency")))
	if problems:
		frappe.throw("<br>".join(problems), title=_("Cannot Close Financially"))
	frappe.db.set_value("UG Site", site, {"financial_status": "Financially Closed", "financial_closure_date": today()})
	return "Financially Closed"


@frappe.whitelist()
def job_finance(site):
	"""Physical progress and financial progress of one job, for the site's Billing tab."""
	frappe.has_permission("UG Site", "read", site, throw=True)
	s = frappe.get_doc("UG Site", site)
	# 2026-12-04: test run 3 - this showed 97.8% (PO 900 m) while the vendor slabs showed 100% (final 880 m).
	# Once the final lengths are entered they are the scope here too.
	scope_km = flt(s.final_civil_length) / 1000 or flt(s.td_scope_km)
	td = flt(s.td_cumulative_km) / scope_km * 100 if scope_km else 0
	optical_km = (flt(s.final_optical_length) or flt(s.po_optical_length)) / 1000
	blow = flt(s.cable_blowing_cumulative_km) / optical_km * 100 if optical_km else 0
	physical = [
		(_("Survey and SLD"), 100 if s.sld_prepared else 50 if s.site_feasibility == "Feasible" else 0),
		(_("ROW"), 100 if s.row_overall_status in ("All Received", "Not Required") else 50 if s.row_count else 0),
		(_("Trenching & Ducting"), min(td, 100)),
		(_("Cable Blowing"), min(blow, 100)),
		(_("FF1 / Punch Points"), 100 if s.ff1_submission_status not in (None, "", "Pending") and not cint(s.open_pp)
		 else 50 if s.ff1_submission_status not in (None, "", "Pending") else 0),
		(_("ATC"), 100 if s.atc_status == "Approved" else 50 if frappe.db.exists(
			"UG Billing Certificate", {"ug_site": site}) else 0),
	]
	overall = round(sum(v for _l, v in physical) / len(physical), 1)
	invoices = frappe.get_all("UG Invoice", filters={"ug_site": site, "docstatus": 1},
	                          fields=["certificate_type", "basic_amount", "grand_total", "received_total", "retention_balance",
	                                  "penalty_amount", "penalty_deducted", "tds_total", "other_deduction_total", "reward_total",
	                                  "outstanding_amount"])
	by_cert = lambda c: flt(sum(flt(i.basic_amount) for i in invoices if i.certificate_type == c), 2)
	total = sum(flt(i.grand_total) for i in invoices)
	received = sum(flt(i.received_total) for i in invoices)
	return {
		"physical": [{"label": l, "percent": round(v, 1)} for l, v in physical], "overall": overall,
		"po_value": flt(s.po_amount), "atc_billed": by_cert("ATC"),
		"invoiced_basic": flt(sum(flt(i.basic_amount) for i in invoices), 2), "invoiced_total": flt(total, 2),
		"received": flt(received, 2), "retention": flt(sum(flt(i.retention_balance) for i in invoices), 2),
		"deductions": flt(sum(flt(i.penalty_amount) + flt(i.penalty_deducted) + flt(i.tds_total) + flt(i.other_deduction_total)
		                      for i in invoices), 2),
		"rewards": flt(sum(flt(i.reward_total) for i in invoices), 2),
		"outstanding": flt(sum(flt(i.outstanding_amount) for i in invoices), 2),
		"realization": flt(received / total * 100, 1) if total else 0,
		"operational_status": s.operational_status, "financial_status": s.financial_status,
		"financial_closure_date": s.financial_closure_date,
	}



def einvoice_party(gstin, name, address, state_code):
	"""2026-11-28: e-invoice seller / buyer block from an ERPNext Address dict (underground.parties.address_dict)."""
	addr1 = ", ".join(p for p in [address.get("address_line1"), address.get("address_line2")] if p) or address.get("text") or ""
	return {"Gstin": gstin, "LglNm": (name or "")[:100], "Addr1": addr1[:100], "Loc": (address.get("city") or "")[:50],
	        "Pin": cint(re.sub(r"\D", "", address.get("pincode") or "") or 0), "Stcd": str(state_code or "")}


@frappe.whitelist()
def einvoice_json(name):
	"""2026-11-21: GST e-invoice JSON (INV-01, version 1.1) of an approved invoice, for Tally / the IRP portal,
	so the IRN is generated from the ERP's own figures."""
	import json

	from underground.parties import company_details, customer_details

	doc = frappe.get_doc("UG Invoice", name)
	doc.check_permission("read")
	if doc.docstatus != 1:
		frappe.throw(_("Approve the invoice first."))
	igst = doc.tax_type == "IGST"
	rate = flt(setting("gst_rate"))
	full = sum(flt(r.amount) for r in doc.items) or 1
	items = []
	for i, row in enumerate(doc.items, 1):
		share = flt(row.amount) / full
		assessable = flt(flt(doc.taxable_amount) * share, 2)
		items.append({
			"SlNo": str(i), "PrdDesc": (row.description or "")[:300], "IsServc": "Y", "HsnCd": str(row.hsn_sac or setting("default_sac")),
			"Qty": flt(row.qty, 3), "Unit": "MTR" if (row.uom or "").lower().startswith("m") else "OTH",
			# 2026-11-28: unit price of THIS bill (rate x bill %), so TotAmt = Qty x UnitPrice as the IRP checks
			"UnitPrice": flt(flt(row.amount) / flt(row.qty), 3) if flt(row.qty) else flt(row.rate, 2),
			"TotAmt": flt(row.amount, 2), "Discount": flt(flt(row.amount) - assessable, 2),
			"AssAmt": assessable, "GstRt": rate,
			"IgstAmt": flt(assessable * rate / 100, 2) if igst else 0,
			"CgstAmt": 0 if igst else flt(assessable * rate / 200, 2), "SgstAmt": 0 if igst else flt(assessable * rate / 200, 2),
			"TotItemVal": flt(assessable * (1 + rate / 100), 2),
		})
	data = {
		"Version": "1.1",
		"TranDtls": {"TaxSch": "GST", "SupTyp": "B2B", "RegRev": "N", "IgstOnIntra": "N"},
		"DocDtls": {"Typ": "INV", "No": doc.invoice_no, "Dt": getdate(doc.invoice_date).strftime("%d/%m/%Y")},
		# 2026-11-28: seller = ERPNext company + its address; buyer = the customer + its Ship To address
		# (underground.parties) - no fixed names / addresses in code
		"SellerDtls": einvoice_party(doc.supplier_gstin, company_details().name, company_details().address, doc.supplier_state_code),
		"BuyerDtls": {**einvoice_party(doc.billed_to_gstin, customer_details().name,
		                               customer_details().shipping or customer_details().billing, doc.billed_to_state_code),
		              "Pos": str(doc.billed_to_state_code)},
		"ItemList": items,
		"ValDtls": {"AssVal": flt(doc.taxable_amount, 2), "CgstVal": flt(doc.cgst_amount, 2), "SgstVal": flt(doc.sgst_amount, 2),
		            "IgstVal": flt(doc.igst_amount, 2), "RndOffAmt": flt(doc.rounding_adjustment, 2), "TotInvVal": flt(doc.grand_total, 2)},
		"RefDtls": {"PrecDocDtls": [], "DocPerdDtls": None, "InvRm": f"JOB ID - {doc.job_id or ''}"[:100],
		            "ContrDtls": [{"PORefr": (doc.po_number or "")[:16]}]},
	}
	data["RefDtls"].pop("DocPerdDtls")
	frappe.response.filename = f"einvoice-{re.sub(r'[^A-Za-z0-9]+', '-', doc.invoice_no or doc.name)}.json"
	frappe.response.filecontent = json.dumps([data], indent=2)
	frappe.response.type = "download"


# ------------------------------------------------------------ 2026-12-11: IRN entered by hand (no India Compliance)
def ic_einvoice_on():
	"""2026-12-11: India Compliance is installed and e-Invoice is switched on in its GST Settings."""
	if "india_compliance" not in frappe.get_installed_apps():
		return 0
	return cint(frappe.db.get_single_value("GST Settings", "enable_e_invoice"))


def qr_file(doc, signed_qr):
	"""2026-12-11: the e-invoice QR image from the signed QR text the IRP portal gives, attached to the invoice."""
	import io

	import pyqrcode

	buf = io.BytesIO()
	pyqrcode.create(signed_qr.strip(), error="M").png(buf, scale=4, quiet_zone=2)
	f = frappe.get_doc({"doctype": "File", "file_name": f"irn-qr-{doc.name}.png", "attached_to_doctype": doc.doctype,
	                    "attached_to_name": doc.name, "attached_to_field": "qr_code", "is_private": 1,
	                    "content": buf.getvalue()})
	f.flags.ignore_permissions = True
	f.insert()
	return f.file_url


@frappe.whitelist(methods=["POST"])
def record_irn(name, irn, ack_no=None, ack_date=None, signed_qr=None, qr_image=None, signed_invoice=None):
	"""2026-12-11: "Enter IRN" - the e-invoice made on the IRP portal (from the e-Invoice JSON download) is recorded
	here by hand: IRN, Ack No / Date, QR (made from the signed QR text, or an uploaded image) and the signed PDF.
	The status becomes E-Invoiced; the ERPNext Sales Invoice gets a comment with the IRN."""
	doc = frappe.get_doc("UG Invoice", name)
	doc.check_permission("submit")
	if doc.docstatus != 1:
		frappe.throw(_("Submit the invoice first."))
	if doc.irn:
		frappe.throw(_("This invoice already has an IRN."))
	doc.irn = (irn or "").strip()
	doc.ack_no = (ack_no or "").strip() or doc.ack_no
	doc.ack_date = ack_date or doc.ack_date
	if signed_qr and signed_qr.strip():
		doc.qr_code = qr_file(doc, signed_qr)
	elif qr_image:
		doc.qr_code = qr_image
	if signed_invoice:
		doc.signed_invoice = signed_invoice
	doc.save()  # check_irn: 64 characters, not on another invoice; logged; status E-Invoiced
	si = doc.get("erp_sales_invoice")
	if si and frappe.db.exists("Sales Invoice", si):
		# a comment only: India Compliance's own IRN field would make it try to cancel the IRN through its API
		frappe.get_doc("Sales Invoice", si).add_comment("Comment", _("e-Invoice made on the IRP portal. IRN: {0}{1}").format(
			doc.irn, _(", Ack No: {0}").format(doc.ack_no) if doc.ack_no else ""))
	return doc.irn
