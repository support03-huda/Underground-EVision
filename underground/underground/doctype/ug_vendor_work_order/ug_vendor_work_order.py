# Last edited: 2026-12-19  (decide: the sender / maker does not approve; independent of the UG Site: one vendor, several nodes in a Nodes table (max in UG Settings), Add Nodes list; PDF attached to the Work Order when sent for approval, replaced on approval; 2026-12-16: new: Vendor Work Order - one per site, made by the PM from the Execution tab, approved by the COO, then sent to the vendor's app)
# Copyright (c) 2026, huda and contributors
"""2026-12-16: user - "in the Execution tab, when a vendor is assigned, there should be a Create option for the PO
(Work Order) like the attached PDF; it goes to the vendor in the mobile app". One Work Order per site: the site's
vendor, the approved vendor rate (UG Vendor Commercial) x the length, GST from UG Settings, the terms copied from UG
Settings when it is made (so a later change of the settings does not change an issued order). Draft -> Send for
Approval (PM) -> the COO approves (it is submitted and its PDF made, the vendor is told) or rejects (PM corrects).
2026-12-17: user - "not in the UG Execution tab: a separate item; pick the nodes there (up to 6) and make the Work Order".
Now independent of the UG Site form: one vendor, its nodes in the Nodes table (each needs that vendor as execution vendor
and an approved vendor rate; a node is in one Work Order only); UG Settings -> Max Nodes per Work Order."""

import hashlib
import hmac
import time

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_days, cint, flt, getdate, money_in_words, now_datetime, today

from underground.utils import can, check_not_own_entry, get_setting, roles_for  # 2026-12-19: + approval safety

CREATE_KEY = "roles_vendor_wo_create"  # 2026-12-16: UG Settings -> Make Vendor Work Order
APPROVE_KEY = "roles_vendor_wo_approve"  # 2026-12-16: UG Settings -> Approve Vendor Work Order
EDITABLE = ("Draft", "Rejected")  # 2026-12-16: the PM may change it only in these
PRINT_FORMAT = "UG Vendor Work Order"  # 2026-12-16: the print laid out like the client's sample


class UGVendorWorkOrder(Document):
	def validate(self):
		self.lock()  # 2026-12-16: no change while with the COO / after approval
		self.fill_vendor()  # 2026-12-17: vendor details, dates, terms (was fill_from_site - one site)
		self.fill_lines()  # 2026-12-17: each node - site details, approved rate, length; one Work Order per node
		self.set_amounts()  # 2026-12-16: value, GST, total, words

	def lock(self):
		"""2026-12-16: only the approval steps change it once sent."""
		if self.is_new() or self.flags.ug_wo_step:
			return
		before = self.get_doc_before_save()
		if before and before.status not in EDITABLE:
			frappe.throw(_("Work Order {0} is {1} - it cannot be changed now.").format(self.name, _(before.status)))

	def fill_vendor(self):
		"""2026-12-17: the vendor's details and the order's dates / terms (from fill_from_site of 2026-12-16)."""
		v = frappe.db.get_value("UG Vendor", self.vendor, ["vendor_name", "user", "gstin", "supplier"], as_dict=True) or {}
		self.vendor_name, self.vendor_user = v.get("vendor_name") or self.vendor, v.get("user")  # 2026-12-16: vendor's login sees it
		self.vendor_gstin = self.vendor_gstin or v.get("gstin")  # 2026-12-16: from the vendor master
		if not self.vendor_address and v.get("supplier"):  # 2026-12-16: the supplier's address from ERPNext
			from underground.parties import address_dict, linked_address

			self.vendor_address = address_dict(linked_address("Supplier", v.get("supplier"))).get("text")
		if self.is_new() and not self.pm_user:  # 2026-12-17: the PM who makes it sees it (permission)
			self.pm_user = frappe.session.user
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

	def fill_lines(self):
		"""2026-12-17: each node (UG Site) - its vendor must be this vendor, its vendor rate approved; node / Job ID /
		location from the site, rate and length from the approved vendor rate (changeable while Draft); a node only once
		here and in no other open Work Order; at most UG Settings -> Max Nodes per Work Order (0 = no limit)."""
		if not self.lines:
			frappe.throw(_("Add at least one node."))
		most = cint(get_setting("wo_max_nodes"))  # 2026-12-17: user - up to 6 nodes
		if most and len(self.lines) > most:
			frappe.throw(_("A Work Order can have at most {0} nodes.").format(most))
		seen = set()
		for row in self.lines:
			if row.ug_site in seen:  # 2026-12-17: same node twice
				frappe.throw(_("Row {0}: node {1} is already in this Work Order.").format(row.idx, row.ug_site))
			seen.add(row.ug_site)
			s = frappe.db.get_value("UG Site", row.ug_site, ["execution_vendor", "node_id", "job_id", "district", "zone"],
			                        as_dict=True) or {}
			if s.get("execution_vendor") != self.vendor:  # 2026-12-17: only this vendor's nodes
				frappe.throw(_("Row {0}: the execution vendor of {1} is not {2}.").format(row.idx, row.ug_site, self.vendor))
			c = frappe.db.get_value("UG Vendor Commercial", {"site": row.ug_site, "vendor": self.vendor},
			                        ["name", "approval_status", "approved_rate", "vendor_rate", "total_length"], as_dict=True)
			if not c or c.approval_status != "Approved":  # 2026-12-16: the rate must be approved first
				frappe.throw(_("Row {0}: the vendor rate of {1} for {2} is not approved yet.").format(row.idx, self.vendor, row.ug_site))
			row.node_id, row.job_id, row.vendor_commercial = s.get("node_id"), s.get("job_id"), c.name  # 2026-12-17
			row.location = row.location or s.get("district") or s.get("zone")  # 2026-12-16: place shown on the order
			row.rate_per_m = flt(row.rate_per_m) or flt(c.approved_rate) or flt(c.vendor_rate)  # 2026-12-16: approved rate
			row.length_m = flt(row.length_m) or flt(c.total_length)  # 2026-12-16: the vendor rate's total length
			row.amount = flt(flt(row.length_m) * flt(row.rate_per_m), 2)  # 2026-12-17: length x rate
			other = in_other_order(row.ug_site, self.name)
			if other:  # 2026-12-16: cancel the old one to make another
				frappe.throw(_("Row {0}: node {1} is already in Work Order {2}.").format(row.idx, row.ug_site, other))

	def set_amounts(self):
		self.total_length = flt(sum(flt(r.length_m) for r in self.lines), 2)  # 2026-12-17: all nodes
		self.amount = flt(sum(flt(r.amount) for r in self.lines), 2)  # 2026-12-17: sum of the nodes (was length x rate)
		self.gst_amount = flt(self.amount * flt(self.gst_percent) / 100, 2)  # 2026-12-16: GST on the value
		self.total_amount = flt(self.amount + self.gst_amount, 2)
		self.amount_in_words = money_in_words(self.total_amount, "INR")  # 2026-12-16: printed under the total

	def before_submit(self):
		if not self.flags.ug_wo_step:  # 2026-12-16: submitted only by the COO's approval
			frappe.throw(_("A Work Order is submitted when the COO approves it."))


def in_other_order(site, name=None):
	"""2026-12-17: the open (draft / approved) Work Order that already has this node, other than `name`."""
	rows = frappe.get_all("UG Vendor Work Order Line", filters={"ug_site": site, "parenttype": "UG Vendor Work Order",
	                                                           "parent": ["!=", name or ""]}, pluck="parent")
	return next((p for p in rows if frappe.db.get_value("UG Vendor Work Order", p, "docstatus") < 2), None)


@frappe.whitelist()
def eligible_sites(vendor, name=None):
	"""2026-12-17: "Add Nodes" - the vendor's nodes (execution vendor) with an approved vendor rate, not in another
	open Work Order."""
	frappe.has_permission("UG Vendor Work Order", "create", throw=True)
	rates = {c.site: c for c in frappe.get_all("UG Vendor Commercial", filters={"vendor": vendor, "approval_status": "Approved"},
	                                          fields=["site", "approved_rate", "vendor_rate", "total_length"])}
	sites = frappe.get_list("UG Site", filters={"execution_vendor": vendor, "name": ["in", list(rates) or [""]]},
	                        fields=["name", "node_id", "job_id", "district"], order_by="modified desc", limit_page_length=0)
	out = []
	for s in sites:
		if in_other_order(s.name, name):
			continue
		c = rates[s.name]
		s.length_m, s.rate_per_m = flt(c.total_length), flt(c.approved_rate) or flt(c.vendor_rate)  # 2026-12-17: shown in the list
		out.append(s)
	return out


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
	attach_pdf(doc)  # 2026-12-17: user - "after making it, it should be saved in the attachments, I want to look at it"
	_notify(_users(APPROVE_KEY), _("Work Order {0} ({1}) to approve").format(doc.name, doc.vendor_name), doc)  # 2026-12-17: vendor, not one site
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
	if ok:
		check_not_own_entry([doc.owner, doc.sent_by], _("Work Order"))  # 2026-12-19: not approved by its maker / sender
	if not ok and not remarks:
		frappe.throw(_("Give the reason for rejecting it."))
	doc.flags.ug_wo_step = doc.flags.ignore_permissions = True  # 2026-12-16: the approval step itself
	doc.update({"status": "Approved" if ok else "Rejected", "coo_by": frappe.session.user, "coo_on": now_datetime(),
	            "coo_remarks": remarks or None})
	if ok:
		doc.submit()
		attach_pdf(doc)  # 2026-12-16: the PDF the vendor opens in the app
		_notify([doc.vendor_user], _("Work Order {0} ({1} nodes) is issued to you").format(doc.name, len(doc.lines)), doc)  # 2026-12-17
	else:
		doc.save()
	_notify([doc.sent_by, doc.pm_user], _("Work Order {0} {1}{2}").format(
		doc.name, _(doc.status), f": {remarks}" if remarks else "")[:140], doc)
	from underground.approvals import log_decision  # 2026-12-16: Approval Inbox history

	log_decision(doc.doctype, doc.name, "Approved" if ok else "Rejected", _("Vendor Work Order"), remarks)
	return doc.status


def attach_pdf(doc):
	"""2026-12-16: the order as a PDF, attached (private) in Work Order PDF and the Work Order's Attachments; made when the PM
	sends it for approval and made again on approval - the older copy is replaced. 2026-12-17: not on the UG Site (user)."""
	from underground.underground.doctype.ug_invoice.ug_invoice import print_pdf  # 2026-12-16: wkhtmltopdf, else WeasyPrint

	content, file_name = print_pdf(doc, PRINT_FORMAT), f"Work Order {doc.name}.pdf"  # 2026-12-17: one PDF, two places
	url = None
	for dt, dn, field in ((doc.doctype, doc.name, "wo_pdf"),):  # 2026-12-17: the Work Order only - kept independent of the site
		for old in frappe.get_all("File", filters={"attached_to_doctype": dt, "attached_to_name": dn, "file_name": file_name},
		                          pluck="name"):  # 2026-12-17: the earlier copy goes
			frappe.delete_doc("File", old, ignore_permissions=True, force=True)
		f = frappe.get_doc({"doctype": "File", "file_name": file_name, "is_private": 1, "attached_to_doctype": dt,
		                    "attached_to_name": dn, "attached_to_field": field, "content": content}).insert(ignore_permissions=True)
		url = url or f.file_url  # 2026-12-17: the Work Order's own copy
	doc.db_set("wo_pdf", url)
	return url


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
