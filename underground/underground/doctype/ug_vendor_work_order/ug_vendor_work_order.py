# Last edited: 2026-12-16  (new: Vendor Work Order - one per site, made by the PM from the Execution tab, approved by the COO, then sent to the vendor's app)
# Copyright (c) 2026, huda and contributors
"""2026-12-16: user - "in the Execution tab, when a vendor is assigned, there should be a Create option for the PO
(Work Order) like the attached PDF; it goes to the vendor in the mobile app". One Work Order per site: the site's
vendor, the approved vendor rate (UG Vendor Commercial) x the length, GST from UG Settings, the terms copied from UG
Settings when it is made (so a later change of the settings does not change an issued order). Draft -> Send for
Approval (PM) -> the COO approves (it is submitted and its PDF made, the vendor is told) or rejects (PM corrects)."""

import hashlib
import hmac
import time

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_days, cint, flt, getdate, money_in_words, now_datetime, today

from underground.utils import can, get_setting, roles_for

CREATE_KEY = "roles_vendor_wo_create"  # 2026-12-16: UG Settings -> Make Vendor Work Order
APPROVE_KEY = "roles_vendor_wo_approve"  # 2026-12-16: UG Settings -> Approve Vendor Work Order
EDITABLE = ("Draft", "Rejected")  # 2026-12-16: the PM may change it only in these
PRINT_FORMAT = "UG Vendor Work Order"  # 2026-12-16: the print laid out like the client's sample


class UGVendorWorkOrder(Document):
	def validate(self):
		self.lock()  # 2026-12-16: no change while with the COO / after approval
		self.fill_from_site()  # 2026-12-16: site, vendor, rate, length, terms
		self.check_one_per_site()  # 2026-12-16: user - one Work Order per site
		self.set_amounts()  # 2026-12-16: value, GST, total, words

	def lock(self):
		"""2026-12-16: only the approval steps change it once sent."""
		if self.is_new() or self.flags.ug_wo_step:
			return
		before = self.get_doc_before_save()
		if before and before.status not in EDITABLE:
			frappe.throw(_("Work Order {0} is {1} - it cannot be changed now.").format(self.name, _(before.status)))

	def fill_from_site(self):
		s = frappe.get_doc("UG Site", self.ug_site)  # 2026-12-16: the site it is for
		self.vendor = self.vendor or s.execution_vendor  # 2026-12-16: the site's execution vendor
		if not self.vendor:
			frappe.throw(_("Assign the execution vendor on the site first."))
		self.job_id, self.node_id, self.node_name = s.get("job_id"), s.get("node_id"), s.get("node_name")  # 2026-12-16
		self.location = self.location or s.get("district") or s.get("zone")  # 2026-12-16: place shown on the order
		self.pm_user = s.get("pm_user")  # 2026-12-16: the PM sees it (permission)
		v = frappe.db.get_value("UG Vendor", self.vendor, ["vendor_name", "user", "gstin", "supplier"], as_dict=True) or {}
		self.vendor_name, self.vendor_user = v.get("vendor_name") or self.vendor, v.get("user")  # 2026-12-16: vendor's login sees it
		self.vendor_gstin = self.vendor_gstin or v.get("gstin")  # 2026-12-16: from the vendor master
		if not self.vendor_address and v.get("supplier"):  # 2026-12-16: the supplier's address from ERPNext
			from underground.parties import address_dict, linked_address

			self.vendor_address = address_dict(linked_address("Supplier", v.get("supplier"))).get("text")
		c = frappe.db.get_value("UG Vendor Commercial", {"site": self.ug_site, "vendor": self.vendor},
		                        ["name", "approval_status", "approved_rate", "vendor_rate", "total_length"], as_dict=True)
		if not c or c.approval_status != "Approved":  # 2026-12-16: the rate must be approved first
			frappe.throw(_("The vendor rate of {0} for this site is not approved yet.").format(self.vendor))
		self.vendor_commercial = c.name
		self.rate_per_m = flt(self.rate_per_m) or flt(c.approved_rate) or flt(c.vendor_rate)  # 2026-12-16: approved rate
		self.length_m = flt(self.length_m) or flt(c.total_length)  # 2026-12-16: the vendor rate's total length
		if self.is_new() and not flt(self.gst_percent):  # 2026-12-16: UG Settings default
			self.gst_percent = flt(get_setting("wo_gst_percent"))
		self.wo_date = self.wo_date or today()
		self.period_from = self.period_from or self.wo_date  # 2026-12-16: from the order date ...
		self.period_to = self.period_to or add_days(self.period_from, cint(get_setting("wo_period_days")))  # ... for N days
		if getdate(self.period_to) < getdate(self.period_from):
			frappe.throw(_("WO Period To is before WO Period From."))
		if not self.terms:  # 2026-12-16: copied once from UG Settings
			self.terms = frappe.db.get_single_value("UG Settings", "wo_terms")
		if not self.standard_terms:
			self.standard_terms = frappe.db.get_single_value("UG Settings", "wo_standard_terms")

	def check_one_per_site(self):
		other = frappe.db.get_value("UG Vendor Work Order", {"ug_site": self.ug_site, "docstatus": ["<", 2],
		                                                      "name": ["!=", self.name or ""]}, "name")
		if other:  # 2026-12-16: cancel the old one to make another
			frappe.throw(_("Site {0} already has Work Order {1}.").format(self.ug_site, other))

	def set_amounts(self):
		self.amount = flt(flt(self.length_m) * flt(self.rate_per_m), 2)  # 2026-12-16: length x rate
		self.gst_amount = flt(self.amount * flt(self.gst_percent) / 100, 2)  # 2026-12-16: GST on the value
		self.total_amount = flt(self.amount + self.gst_amount, 2)
		self.amount_in_words = money_in_words(self.total_amount, "INR")  # 2026-12-16: printed under the total

	def before_submit(self):
		if not self.flags.ug_wo_step:  # 2026-12-16: submitted only by the COO's approval
			frappe.throw(_("A Work Order is submitted when the COO approves it."))


def _users(key):
	"""2026-12-16: enabled users with a role of that UG Settings list."""
	roles = roles_for(key) - {"System Manager"}
	return frappe.get_all("Has Role", filters={"role": ["in", list(roles) or [""]], "parenttype": "User"},
	                      pluck="parent", distinct=True)


def _notify(users, subject, doc):
	from underground.vendor_billing import notify  # 2026-12-16: bell + app push

	notify(users, subject, doc)


@frappe.whitelist(methods=["POST"])
def send_for_approval(name):
	"""2026-12-16: the PM sends the Work Order to the COO."""
	if not can(CREATE_KEY):
		frappe.throw(_("You cannot send Work Orders."), frappe.PermissionError)
	doc = frappe.get_doc("UG Vendor Work Order", name)
	doc.check_permission("write")
	if doc.status not in EDITABLE:
		frappe.throw(_("Work Order {0} is {1}.").format(name, _(doc.status)))
	doc.update({"status": "Pending COO", "sent_by": frappe.session.user, "sent_on": now_datetime(),
	            "coo_by": None, "coo_on": None, "coo_remarks": None})
	doc.save()
	_notify(_users(APPROVE_KEY), _("Work Order {0} ({1}) to approve").format(doc.name, doc.ug_site), doc)
	return doc.status


@frappe.whitelist(methods=["POST"])
def decide(name, ok, remarks=None):
	"""2026-12-16: the COO approves (submitted, PDF made, the vendor told) or rejects (back to the PM) a Work Order."""
	if not can(APPROVE_KEY):
		frappe.throw(_("You cannot approve Work Orders."), frappe.PermissionError)
	doc = frappe.get_doc("UG Vendor Work Order", name)
	if doc.status != "Pending COO":
		frappe.throw(_("Work Order {0} is not waiting for approval.").format(name))
	ok, remarks = cint(ok), (remarks or "").strip()
	if not ok and not remarks:
		frappe.throw(_("Give the reason for rejecting it."))
	doc.flags.ug_wo_step = doc.flags.ignore_permissions = True  # 2026-12-16: the approval step itself
	doc.update({"status": "Approved" if ok else "Rejected", "coo_by": frappe.session.user, "coo_on": now_datetime(),
	            "coo_remarks": remarks or None})
	if ok:
		doc.submit()
		attach_pdf(doc)  # 2026-12-16: the PDF the vendor opens in the app
		_notify([doc.vendor_user], _("Work Order {0} for {1} is issued to you").format(doc.name, doc.job_id or doc.ug_site), doc)
	else:
		doc.save()
	_notify([doc.sent_by, doc.pm_user], _("Work Order {0} {1}{2}").format(
		doc.name, _(doc.status), f": {remarks}" if remarks else "")[:140], doc)
	from underground.approvals import log_decision  # 2026-12-16: Approval Inbox history

	log_decision(doc.doctype, doc.name, "Approved" if ok else "Rejected", _("Vendor Work Order"), remarks)
	return doc.status


def attach_pdf(doc):
	"""2026-12-16: the approved order as a PDF, attached (private) in Work Order PDF."""
	from underground.underground.doctype.ug_invoice.ug_invoice import print_pdf  # 2026-12-16: wkhtmltopdf, else WeasyPrint

	f = frappe.get_doc({"doctype": "File", "file_name": f"Work Order {doc.name}.pdf", "is_private": 1,
	                    "attached_to_doctype": doc.doctype, "attached_to_name": doc.name, "attached_to_field": "wo_pdf",
	                    "content": print_pdf(doc, PRINT_FORMAT)}).insert(ignore_permissions=True)
	doc.db_set("wo_pdf", f.file_url)
	return f.file_url


def _sign(name, exp):
	from frappe.utils.password import get_encryption_key

	return hmac.new(get_encryption_key().encode(), f"{name}|{exp}".encode(), hashlib.sha256).hexdigest()


@frappe.whitelist()
def pdf_link(name):
	"""2026-12-16: for the mobile app - a link to the approved Work Order's PDF that the phone's browser can open
	without the app's login, valid for UG Settings -> Work Order Link Minutes (signed with the site's key)."""
	doc = frappe.get_doc("UG Vendor Work Order", name)
	doc.check_permission("read")
	if doc.docstatus != 1:
		frappe.throw(_("The Work Order is not approved yet."))
	from urllib.parse import quote  # 2026-12-16: the name in the link

	exp = int(time.time()) + cint(get_setting("wo_link_minutes")) * 60  # 2026-12-16: link valid for N minutes
	return frappe.utils.get_url(f"/api/method/underground.underground.doctype.ug_vendor_work_order.ug_vendor_work_order.pdf"
	                            f"?name={quote(name)}&exp={exp}&sig={_sign(name, exp)}")


@frappe.whitelist(allow_guest=True)
def pdf(name, exp, sig):
	"""2026-12-16: the PDF behind pdf_link (checks the signature and the time)."""
	if int(exp or 0) < time.time() or not hmac.compare_digest(_sign(name, int(exp)), sig or ""):
		frappe.throw(_("This link has expired. Open the Work Order again in the app."), frappe.PermissionError)
	doc = frappe.get_doc("UG Vendor Work Order", name)
	url = doc.wo_pdf or attach_pdf(doc)  # 2026-12-16: made now if it was not
	content = frappe.get_doc("File", {"file_url": url, "attached_to_name": doc.name}).get_content()
	frappe.local.response.filename = f"Work Order {doc.name}.pdf"
	frappe.local.response.filecontent = content
	frappe.local.response.type = "pdf"  # 2026-12-16: shown in the browser
