# Last edited: 2026-12-19  (slabs in order - Mobilisation first, no jumping to a later slab; 2026-12-03)
# Copyright (c) 2026, huda and contributors
# 2026-11-25: Vendor Payment Request by the PM against a site slab. No approval: the system stops a request
# that is more than the slab allows today. Accounts then marks it Paid.

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, fmt_money, today

from underground.vendor_billing import check_request, refresh_commercial, slab_to_request_first  # 2026-12-19: + slab order


class UGVendorPayment(Document):
	def validate(self):
		c = frappe.db.get_value("UG Vendor Commercial", {"site": self.site},
		                        ["name", "vendor", "project_manager", "pm_user", "approval_status"], as_dict=True)
		if not c:
			frappe.throw(_("Make the Site Commercial (vendor rate) of {0} first.").format(self.site))
		# 2026-11-25: payments only on a rate Finance has approved
		if c.approval_status != "Approved":
			frappe.throw(_("The vendor rate of {0} is {1}: Finance must approve it first.").format(self.site, c.approval_status),
			             title=_("Request Blocked"))
		self.commercial, self.vendor, self.project_manager, self.pm_user = c.name, c.vendor, c.project_manager, c.pm_user
		# 2026-12-19: user - slab wise: an earlier slab without a request blocks this one (Mobilisation comes first)
		first = slab_to_request_first(self.commercial, self.slab, exclude=self.name if not self.is_new() else None)
		if first:
			frappe.throw(_("Request the {0} slab first. Slabs are paid in order - {1} cannot be requested before it.").format(
				first, self.slab), title=_("Request Blocked"))
		r = check_request(self.commercial, self.slab, payment=self.name if not self.is_new() else None)
		self.slab_amount, self.eligible = r.get("amount"), r.get("eligible")
		self.already_requested, self.can_request = r.get("requested"), r.get("can_request")
		self.condition = r.get("condition")
		if flt(self.amount) <= 0:
			frappe.throw(_("Amount must be more than zero."))
		# 2026-11-25: the flag - more than the slab allows today
		if flt(self.amount) > flt(self.can_request) + 0.5:
			frappe.throw(_("Not allowed: {0} can take only {1} today ({2}). Slab {3}, already requested {4}.").format(
				self.slab, fmt_money(self.can_request, currency="INR"), self.condition,
				fmt_money(self.slab_amount, currency="INR"), fmt_money(self.already_requested, currency="INR")),
				title=_("Request Blocked"))

	def on_submit(self):
		refresh_commercial(self.commercial)

	def on_cancel(self):
		# 2026-11-28: the ERPNext Payment Entry of a paid request is cancelled with it
		pe = self.get("payment_entry")
		if pe and frappe.db.get_value("Payment Entry", pe, "docstatus") == 1:
			doc = frappe.get_doc("Payment Entry", pe)
			doc.flags.ignore_permissions = True
			doc.cancel()
		refresh_commercial(self.commercial)


@frappe.whitelist()
def mark_paid(name, paid_on=None, payment_mode=None, payment_ref=None):
	"""2026-11-25: Accounts marks a submitted request Paid (date, mode, UTR).
	2026-11-28: with ERPNext posting on, this makes and submits an ERPNext Payment Entry (Pay) to the vendor's
	Supplier (TDS by its Tax Withholding Category); the mode is an ERPNext Mode of Payment."""
	from underground.utils import can

	if not can("roles_vendor_payment"):  # 2026-11-28: UG Settings -> Who Can Do What
		# 2026-12-03: message named the wrong role (the roles come from UG Settings -> Who Can Do What)
		frappe.throw(_("Only Accounts can mark a payment Paid (UG Settings -> Who Can Do What)."), frappe.PermissionError)
	doc = frappe.get_doc("UG Vendor Payment", name)
	if doc.docstatus != 1:
		frappe.throw(_("Submit the request first."))
	if doc.payment_status == "Paid":
		frappe.throw(_("Already paid."))
	paid_on = paid_on or today()
	values = {"payment_status": "Paid", "paid_on": paid_on, "payment_mode": payment_mode, "payment_ref": payment_ref,
	          "net_paid": flt(doc.amount), "tds_amount": 0}
	from underground.erp import erp_settings, vendor_payment_entry

	if erp_settings():
		pe, tds, net = vendor_payment_entry(doc, paid_on, payment_mode, payment_ref)
		values.update({"payment_entry": pe, "tds_amount": tds, "net_paid": net})
	doc.db_set(values)
	refresh_commercial(doc.commercial)
	return doc.payment_status
