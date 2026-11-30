# Last edited: 2026-11-28
# Copyright (c) 2026, huda and contributors
"""2026-11-28: our company and the customer (Airtel) as ERPNext keeps them - one place for every print,
the invoice Excel, the e-invoice JSON and the material reco, instead of copies in UG Settings or code.

- Company: UG Settings → Company (erp_company), else the default company. Name, logo, phone, email,
  website, PAN / GSTIN (India Compliance fields), registration lines (Company → Registration Details,
  one line each, e.g. "(Formerly known as ...)" and "CIN : ...").
- Company address: UG Settings → Invoice Company Address, else the company's own address (Address with
  "Your Company Address" ticked and linked to the company).
- Customer: UG Settings → Airtel Customer (erp_customer). Billed To / Ship To addresses: UG Settings →
  Invoice Billed To / Ship To Address, else the customer's Billing / Shipping address.
- UG Settings keeps only what ERPNext has no field for: the legal-name override (blank = ERPNext company
  name) and the short name for the "For ..." line.

Works without ERPNext too (returns empty values)."""

import frappe

ADDRESS_FIELDS = ["name", "address_title", "address_type", "address_line1", "address_line2", "city", "county", "state",
                  "pincode", "country", "phone", "email_id"]


def _ug(field):
	meta = frappe.get_meta("UG Settings")
	return frappe.db.get_single_value("UG Settings", field) if meta.has_field(field) else None


def _has(doctype):
	return bool(frappe.db.exists("DocType", doctype))


def address_dict(name):
	"""An Address as a dict with `text` (one line, like a letter head) and India Compliance GST fields."""
	if not name or not _has("Address") or not frappe.db.exists("Address", name):
		return frappe._dict()
	meta = frappe.get_meta("Address")
	fields = ADDRESS_FIELDS + [f for f in ("gstin", "gst_state", "gst_state_number") if meta.has_field(f)]
	a = frappe._dict(frappe.db.get_value("Address", name, fields, as_dict=True) or {})
	place = " ".join(filter(None, [a.state, a.pincode]))
	a.text = ", ".join(p.strip() for p in [a.address_line1, a.address_line2, a.city, place] if p and p.strip())
	a.state_code = a.get("gst_state_number") or ((a.get("gstin") or "")[:2] if a.get("gstin") else "")
	return a


def linked_address(doctype, name, address_type=None, own=False):
	"""The Address linked to doctype/name (Dynamic Link): of address_type if given, primary first."""
	if not name or not _has("Address"):
		return None
	q = """select a.name from `tabAddress` a join `tabDynamic Link` l on l.parent = a.name and l.parenttype = 'Address'
		where l.link_doctype = %(dt)s and l.link_name = %(name)s and ifnull(a.disabled, 0) = 0"""
	if address_type:
		q += " and a.address_type = %(type)s"
	if own and frappe.get_meta("Address").has_field("is_your_company_address"):
		q += " and a.is_your_company_address = 1"
	q += " order by a.is_primary_address desc, a.is_shipping_address desc, a.creation asc limit 1"
	row = frappe.db.sql(q, {"dt": doctype, "name": name, "type": address_type})
	return row[0][0] if row else None


def inline_image(url):
	"""2026-11-28: an image URL (/assets/..., /files/..., /private/files/...) as a data: URI, so the PDF does not
	have to download it (the server cannot reach its own site name, e.g. ug.local, and the PDF failed)."""
	import base64
	import mimetypes
	import os

	if not url or url.startswith(("data:", "http://", "https://")):
		return url
	path = url.split("?")[0]
	if path.startswith("/assets/"):
		full = os.path.join(frappe.local.sites_path, path.lstrip("/"))
	elif path.startswith("/private/files/"):
		full = frappe.get_site_path(path.lstrip("/"))
	elif path.startswith("/files/"):
		full = frappe.get_site_path("public", path.lstrip("/"))
	else:
		return url
	if not os.path.isfile(full):
		return url
	mime = mimetypes.guess_type(full)[0] or "image/png"
	with open(full, "rb") as f:
		return f"data:{mime};base64," + base64.b64encode(f.read()).decode()


def company_name():
	if not _has("Company"):
		return None
	return _ug("erp_company") or frappe.defaults.get_global_default("company") or frappe.db.get_value("Company", {}, "name")


def company_details():
	"""2026-11-28: our company from ERPNext (cached for the request)."""
	if frappe.local.flags.ug_parties is None:
		frappe.local.flags.ug_parties = {}
	cache = frappe.local.flags.ug_parties
	if "company" in cache:
		return cache["company"]
	name = company_name()
	c = frappe._dict()
	if name:
		meta = frappe.get_meta("Company")
		fields = ["company_name", "company_logo", "phone_no", "email", "website", "registration_details"]
		fields += [f for f in ("pan", "gstin") if meta.has_field(f)]
		c = frappe._dict(frappe.db.get_value("Company", name, fields, as_dict=True) or {})
	addr = address_dict(_ug("invoice_company_address") or linked_address("Company", name, own=True)
	                    or linked_address("Company", name))
	legal = (_ug("company_legal_name") or "").strip() or c.get("company_name") or name or ""
	out = frappe._dict(
		company=name, name=legal, print_name=(_ug("company_print_name") or "").strip() or legal,
		registration_lines=[l.strip() for l in (c.get("registration_details") or "").splitlines() if l.strip()],
		# 2026-11-28: logo embedded (data URI) so wkhtmltopdf does not fetch it over the network
		logo=inline_image(c.get("company_logo") or frappe.db.get_single_value("Website Settings", "app_logo")),
		# 2026-11-28: UG Settings -> Authorised Signature, embedded the same way (prints show it when "Signature" is ticked)
		signature=inline_image(_ug("authorized_signature")),
		phone=c.get("phone_no") or addr.get("phone"), email=c.get("email") or addr.get("email_id"), website=c.get("website"),
		gstin=addr.get("gstin") or c.get("gstin"), pan=c.get("pan") or ((addr.get("gstin") or c.get("gstin") or "")[2:12] or None),
		address=addr, address_text=addr.get("text") or "", city=addr.get("city"), state=addr.get("state"),
		pincode=addr.get("pincode"), state_code=addr.get("state_code"),
	)
	cache["company"] = out
	return out


def customer_details():
	"""2026-11-28: the customer (Airtel) and its Billed To / Ship To addresses from ERPNext (cached for the request)."""
	if frappe.local.flags.ug_parties is None:
		frappe.local.flags.ug_parties = {}
	cache = frappe.local.flags.ug_parties
	if "customer" in cache:
		return cache["customer"]
	name = _ug("erp_customer") if _has("Customer") else None
	cust = frappe._dict(frappe.db.get_value("Customer", name, ["customer_name"] + (
		["gstin"] if frappe.get_meta("Customer").has_field("gstin") else []), as_dict=True) or {}) if name else frappe._dict()
	billing_name = _ug("invoice_billed_to_address") or linked_address("Customer", name, "Billing") or linked_address("Customer", name)
	shipping_name = _ug("invoice_ship_to_address") or linked_address("Customer", name, "Shipping") or billing_name
	billing, shipping = address_dict(billing_name), address_dict(shipping_name)
	out = frappe._dict(
		customer=name, name=cust.get("customer_name") or name or "",
		gstin=billing.get("gstin") or cust.get("gstin"), state_code=billing.get("state_code"),
		billing=billing, shipping=shipping,
	)
	cache["customer"] = out
	return out
