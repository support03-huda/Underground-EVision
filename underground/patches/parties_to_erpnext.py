# Last edited: 2026-11-28
"""2026-11-28: company / customer details move from UG Settings into ERPNext (Company, Address, Customer).
Copies the old UG Settings values into ERPNext where ERPNext is still empty (never overwrites), makes the
customer's second (Bhiwandi) address that the invoice prints as "Billed To", and points UG Settings at the
ERPNext addresses the invoice uses. Safe to run again."""

import re

import frappe


def old(field):
	"""A value still stored for a UG Settings field that was removed from the doctype."""
	row = frappe.db.sql("select value from `tabSingles` where doctype='UG Settings' and field=%s", field)
	return (row[0][0] or "").strip() if row and row[0][0] else ""


def execute():
	if not frappe.db.exists("DocType", "Company") or not frappe.db.exists("DocType", "Customer"):
		return
	from underground.parties import address_dict, company_name, linked_address

	company = company_name()
	if company:
		try:
			fill_company(company)
		except Exception:
			frappe.log_error(title="UG: company details to ERPNext")
	customer = frappe.db.get_single_value("UG Settings", "erp_customer")
	if customer and frappe.db.exists("Customer", customer):
		try:
			fill_customer(customer, address_dict, linked_address)
		except Exception:
			frappe.log_error(title="UG: customer addresses to ERPNext")


def fill_company(company):
	meta = frappe.get_meta("Company")
	current = frappe.db.get_value("Company", company, ["phone_no", "company_logo", "registration_details"]
	                              + (["pan"] if meta.has_field("pan") else []), as_dict=True) or {}
	values = {}
	if not current.get("phone_no") and old("company_phone"):
		values["phone_no"] = old("company_phone")
	if not current.get("company_logo") and old("company_logo"):
		values["company_logo"] = old("company_logo")
	if not current.get("registration_details"):
		lines = []
		if old("company_former_name"):
			lines.append(f"(Formerly known as {old('company_former_name')})")
		if old("company_cin"):
			lines.append(f"CIN : {old('company_cin')}")
		if lines:
			values["registration_details"] = "\n".join(lines)
	if meta.has_field("pan") and not current.get("pan") and old("supplier_pan"):
		values["pan"] = old("supplier_pan")
	if values:
		frappe.db.set_value("Company", company, values, update_modified=False)


def split_address(text, state):
	"""'M2, Park,Taluka,Bhiwandi District Thane, Maharashtra 42110' -> line1, city, pincode (6 digits only)."""
	text = " ".join((text or "").split())
	pin = re.findall(r"\b(\d{6})\b", text)
	parts = [p.strip() for p in re.sub(r"\b\d{5,6}\b", "", text).split(",") if p.strip()]
	if state:
		parts = [p for p in parts if p.lower() != state.lower()]
	city = parts[-1] if len(parts) > 1 else (state or "")
	line1 = ", ".join(parts[:-1] if len(parts) > 1 else parts)
	return line1[:140], city[:140], pin[-1] if pin else None


def fill_customer(customer, address_dict, linked_address):
	billing = linked_address("Customer", customer, "Billing") or linked_address("Customer", customer)
	billed_to = frappe.db.get_single_value("UG Settings", "invoice_billed_to_address")
	ship_to = frappe.db.get_single_value("UG Settings", "invoice_ship_to_address")
	second = linked_address("Customer", customer, "Shipping")
	text, state = old("billed_to_address"), old("billed_to_state") or (address_dict(billing).get("state") if billing else "")
	if not second and text:
		line1, city, pin = split_address(text, state)
		doc = frappe.get_doc({
			"doctype": "Address", "address_title": customer, "address_type": "Shipping", "address_line1": line1,
			"city": city, "state": state, "pincode": pin, "country": "India", "is_shipping_address": 1,
			"links": [{"link_doctype": "Customer", "link_name": customer}],
		})
		gstin = address_dict(billing).get("gstin") if billing else None
		if gstin and doc.meta.has_field("gstin"):
			doc.gstin = gstin
			if doc.meta.has_field("gst_category"):
				doc.gst_category = "Registered Regular"
		doc.flags.ignore_mandatory = True
		try:
			doc.insert(ignore_permissions=True)
		except Exception:
			# India Compliance may reject the GSTIN / state pair: keep the address without it
			frappe.clear_last_message()
			doc.gstin = None
			doc.insert(ignore_permissions=True)
		second = doc.name
	# the invoice prints Billed To = the Bhiwandi address and Ship To = the Malad one (client's Excel format)
	if not billed_to and (second or billing):
		frappe.db.set_single_value("UG Settings", "invoice_billed_to_address", second or billing)
	if not ship_to and billing:
		frappe.db.set_single_value("UG Settings", "invoice_ship_to_address", billing)
