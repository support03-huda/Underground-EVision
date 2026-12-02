# Last edited: 2026-12-02
# Copyright (c) 2026, huda and contributors
"""2026-11-23: ERPNext books for the UG billing (phase 1: billing + accounts).

The Airtel side stays in this app (certificates, billing stages, PO lines, material reco, portal pack).
ERPNext keeps the books:
- every UG Site gets an ERPNext Project (project-wise income / receivables);
- an approved UG Invoice makes a submitted Sales Invoice with the same number (BAL/UG/2627/1), the same
  lines, penalty (as a discount on the net total) and GST, so GST reports, ledgers and ageing come from ERPNext;
- a submitted UG Payment Receipt makes a Payment Entry against those Sales Invoices, with TDS, penalty,
  other deductions and reward as deductions;
- cancelling the UG document cancels its ERPNext document.

All of it runs only when ERPNext is installed and "Post to ERPNext" is ticked in UG Settings, so the app
works the same without ERPNext. One-time setup after installing ERPNext and finishing its setup wizard:

	bench --site ug.local execute underground.erp.setup_erpnext
"""

import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, getdate

SERVICE_ITEM = "UG-OFC-SERVICE"
METRE_UOMS = {"meter", "metre", "mtr", "mtrs", "m", "meters", "metres"}

# custom fields made by setup_erpnext (Link fields to ERPNext doctypes cannot live in this app's JSON,
# which must load without ERPNext)
CUSTOM_FIELDS = {
	"UG Settings": [
		{"fieldname": "sec_erpnext", "fieldtype": "Section Break", "label": "ERPNext", "insert_after": "authorized_signature",
		 "collapsible": 1},
		{"fieldname": "erp_enabled", "fieldtype": "Check", "label": "Post to ERPNext", "insert_after": "sec_erpnext"},
		{"fieldname": "erp_company", "fieldtype": "Link", "options": "Company", "label": "Company", "insert_after": "erp_enabled"},
		{"fieldname": "erp_customer", "fieldtype": "Link", "options": "Customer", "label": "Airtel Customer", "insert_after": "erp_company"},
		{"fieldname": "erp_service_item", "fieldtype": "Link", "options": "Item", "label": "Service Item", "insert_after": "erp_customer"},
		{"fieldname": "erp_cost_center", "fieldtype": "Link", "options": "Cost Center", "label": "Cost Center", "insert_after": "erp_service_item"},
		{"fieldname": "erp_tax_in_state", "fieldtype": "Link", "options": "Sales Taxes and Charges Template",
		 "label": "GST Template (CGST + SGST)", "insert_after": "erp_cost_center"},
		{"fieldname": "erp_tax_out_state", "fieldtype": "Link", "options": "Sales Taxes and Charges Template",
		 "label": "GST Template (IGST)", "insert_after": "erp_tax_in_state"},
		{"fieldname": "cb_erpnext", "fieldtype": "Column Break", "insert_after": "erp_tax_out_state"},
		{"fieldname": "erp_bank_account", "fieldtype": "Link", "options": "Account", "label": "Bank Account (receipts)", "insert_after": "cb_erpnext"},
		{"fieldname": "erp_tds_account", "fieldtype": "Link", "options": "Account", "label": "TDS Receivable Account", "insert_after": "erp_bank_account"},
		{"fieldname": "erp_penalty_account", "fieldtype": "Link", "options": "Account", "label": "Airtel Penalty Account", "insert_after": "erp_tds_account"},
		{"fieldname": "erp_other_deduction_account", "fieldtype": "Link", "options": "Account", "label": "Other Deduction Account",
		 "insert_after": "erp_penalty_account"},
		{"fieldname": "erp_reward_account", "fieldtype": "Link", "options": "Account", "label": "Reward Income Account", "insert_after": "erp_other_deduction_account"},
	],
	"UG Site": [
		{"fieldname": "erp_project", "fieldtype": "Link", "options": "Project", "label": "ERPNext Project", "read_only": 1,
		 "no_copy": 1, "insert_after": "financial_status"},
	],
	"UG Invoice": [
		{"fieldname": "erp_sales_invoice", "fieldtype": "Link", "options": "Sales Invoice", "label": "ERPNext Sales Invoice",
		 "read_only": 1, "no_copy": 1, "allow_on_submit": 1, "insert_after": "approved_on"},
	],
	"UG Payment Receipt": [
		{"fieldname": "erp_payment_entry", "fieldtype": "Link", "options": "Payment Entry", "label": "ERPNext Payment Entry",
		 "read_only": 1, "no_copy": 1, "allow_on_submit": 1, "insert_after": "payer"},
	],
}


# ------------------------------------------------------------ settings
def erp_settings():
	"""The ERPNext settings when posting is on, else None."""
	if "erpnext" not in frappe.get_installed_apps():
		return None
	meta = frappe.get_meta("UG Settings")
	if not meta.has_field("erp_enabled"):
		return None
	s = frappe.get_cached_doc("UG Settings")
	if not cint(s.get("erp_enabled")):
		return None
	missing = [label for field, label in (("erp_company", "Company"), ("erp_customer", "Airtel Customer"),
	                                      ("erp_service_item", "Service Item")) if not s.get(field)]
	if missing:
		frappe.throw(_("UG Settings → ERPNext: set {0} (or run underground.erp.setup_erpnext).").format(", ".join(missing)))
	return frappe._dict({k: s.get(k) for k in [f["fieldname"] for f in CUSTOM_FIELDS["UG Settings"]]})


# ------------------------------------------------------------ one-time setup
@frappe.whitelist()
def setup_erpnext(company=None):
	"""Custom fields, Airtel customer and address, service item, GST templates, deduction accounts,
	UG Settings filled and posting switched on, projects for the existing sites. Safe to run again."""
	frappe.only_for(("System Manager", "UG Admin"))
	if "erpnext" not in frappe.get_installed_apps():
		frappe.throw(_("Install ERPNext on this site first: bench --site {0} install-app erpnext").format(frappe.local.site))
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	create_custom_fields(CUSTOM_FIELDS, update=True)
	frappe.clear_cache(doctype="UG Settings")

	company = company or frappe.defaults.get_global_default("company") or frappe.db.get_value("Company", {}, "name")
	if not company:
		frappe.throw(_("No Company yet: finish the ERPNext setup wizard first."))
	abbr = frappe.db.get_value("Company", company, "abbr")
	ug = frappe.get_single("UG Settings")

	customer = make_customer(company, ug)
	make_company_address(company, ug)
	item = make_service_item(ug)
	cost_center = frappe.db.get_value("Company", company, "cost_center") or frappe.db.get_value(
		"Cost Center", {"company": company, "is_group": 0}, "name")
	in_state, out_state = make_tax_templates(company, abbr, flt(ug.gst_rate) or 18)
	tds = make_account(company, abbr, "TDS Receivable", ["Tax Assets", "Current Assets"], "Asset")
	penalty = make_account(company, abbr, "Airtel Penalty", ["Indirect Expenses"], "Expense")
	other = make_account(company, abbr, "Customer Deductions", ["Indirect Expenses"], "Expense")
	reward = make_account(company, abbr, "Performance Reward", ["Indirect Income"], "Income")
	bank = frappe.db.get_value("Company", company, "default_bank_account") or frappe.db.get_value(
		"Account", {"company": company, "account_type": "Bank", "is_group": 0}, "name") or frappe.db.get_value(
		"Company", company, "default_cash_account")

	values = {"erp_enabled": 1, "erp_company": company, "erp_customer": customer, "erp_service_item": item,
	          "erp_cost_center": cost_center, "erp_tax_in_state": in_state, "erp_tax_out_state": out_state,
	          "erp_bank_account": bank, "erp_tds_account": tds, "erp_penalty_account": penalty,
	          "erp_other_deduction_account": other, "erp_reward_account": reward}
	for field, value in values.items():
		# 2026-11-23: a reverse-charge template picked by the first run is replaced
		wrong_tax = field.startswith("erp_tax") and "rcm" in (ug.get(field) or "").lower()
		if not ug.get(field) or field == "erp_enabled" or wrong_tax:
			frappe.db.set_single_value("UG Settings", field, value)
	frappe.clear_document_cache("UG Settings", "UG Settings")

	made = 0
	for site in frappe.get_all("UG Site", filters={"erp_project": ["is", "not set"]}, pluck="name"):
		if ensure_project(frappe.get_doc("UG Site", site)):
			made += 1
	frappe.db.commit()
	print(f"ERPNext ready for {company}: customer {customer}, item {item}, GST {in_state} / {out_state}, "
	      f"bank {bank}, TDS {tds}, penalty {penalty}; projects made: {made}")
	return values


def make_customer(company, ug):
	"""2026-11-28: the Airtel customer and its addresses are kept in ERPNext (Customer + Address with GSTIN),
	not made from fixed values here: use the one picked in UG Settings → Airtel Customer, else the only
	customer there is."""
	name = ug.get("erp_customer")
	if not name and frappe.db.count("Customer") == 1:
		name = frappe.db.get_value("Customer", {}, "name")
	if not name:
		print("No Airtel customer: create it in ERPNext (with its Billing address and GSTIN), then pick it in "
		      "UG Settings → Airtel Customer and run setup again")
		return None
	from underground.parties import linked_address

	if not linked_address("Customer", name):
		print(f"Customer {name} has no address: add its Billing address with GSTIN in ERPNext (needed for GST invoices)")
	return name


def make_company_address(company, ug):
	"""2026-11-28: the company's own address (with GSTIN) is kept in ERPNext; this only reports when it is missing
	and copies the address GSTIN onto the Company when the Company has none."""
	from underground.parties import address_dict, linked_address

	name = linked_address("Company", company, own=True) or linked_address("Company", company)
	if not name:
		print(f"Company {company} has no address: add it in ERPNext with 'Your Company Address' ticked and the GSTIN")
		return
	gstin = address_dict(name).get("gstin")
	if gstin and frappe.get_meta("Company").has_field("gstin") and not frappe.db.get_value("Company", company, "gstin"):
		frappe.db.set_value("Company", company, "gstin", gstin)


def make_service_item(ug):
	# 2026-11-28: the item picked in UG Settings → Service Item; the code default only names a first one
	code = ug.get("erp_service_item") or SERVICE_ITEM
	if not frappe.db.exists("Item", code):
		group = frappe.db.get_value("Item Group", "Services", "name") or frappe.db.get_value("Item Group", {"is_group": 0}, "name")
		uom = "Meter" if frappe.db.exists("UOM", "Meter") else "Nos"
		doc = frappe.get_doc({"doctype": "Item", "item_code": code, "item_name": "OFC Laying, Trenching & Digging Work",
		                      "item_group": group, "stock_uom": uom, "is_stock_item": 0, "include_item_in_manufacturing": 0,
		                      "description": "OFC Laying, Trenching & Digging Work (Airtel UG)"})
		if doc.meta.has_field("gst_hsn_code"):
			sac = ug.default_sac  # 2026-11-28: UG Settings → Default HSN / SAC only
			if not sac:
				print("UG Settings → Default HSN / SAC is blank: service item made without an HSN")
			if sac and frappe.db.exists("DocType", "GST HSN Code") and not frappe.db.exists("GST HSN Code", sac):
				frappe.get_doc({"doctype": "GST HSN Code", "hsn_code": sac, "description": "Telecom construction services"}).insert(
					ignore_permissions=True)
			doc.gst_hsn_code = sac or None
		doc.insert(ignore_permissions=True)
	return code


def find_group(company, names, root_type):
	for account_name in names:
		found = frappe.db.get_value("Account", {"company": company, "account_name": account_name, "is_group": 1}, "name")
		if found:
			return found
	return frappe.db.get_value("Account", {"company": company, "root_type": root_type, "is_group": 1}, "name", order_by="lft asc")


def make_account(company, abbr, account_name, parents, root_type, account_type=None, rate=None):
	name = frappe.db.get_value("Account", {"company": company, "account_name": account_name, "is_group": 0}, "name")
	if name:
		return name
	doc = frappe.get_doc({"doctype": "Account", "account_name": account_name, "company": company, "is_group": 0,
	                      "parent_account": find_group(company, parents, root_type), "account_type": account_type,
	                      "tax_rate": rate})
	doc.insert(ignore_permissions=True)
	return doc.name


def make_tax_templates(company, abbr, gst_rate):
	"""The company's GST sales templates (India Compliance makes them; else they are made here)."""
	def find(word):
		# 2026-11-23: not the reverse-charge (RCM) templates India Compliance also makes
		names = frappe.get_all("Sales Taxes and Charges Template",
		                       {"company": company, "disabled": 0, "title": ["like", f"%{word}%"]}, pluck="name")
		return next((n for n in names if "rcm" not in n.lower() and "reverse" not in n.lower()), None)

	in_state, out_state = find("In-state") or find("In state"), find("Out-state") or find("Out state")
	half = gst_rate / 2
	if not in_state:
		cgst = make_account(company, abbr, "Output Tax CGST", ["Duties and Taxes"], "Liability", "Tax", half)
		sgst = make_account(company, abbr, "Output Tax SGST", ["Duties and Taxes"], "Liability", "Tax", half)
		in_state = frappe.get_doc({"doctype": "Sales Taxes and Charges Template", "title": "Output GST In-state",
		                           "company": company, "is_default": 1, "taxes": [
			{"charge_type": "On Net Total", "account_head": cgst, "rate": half, "description": f"Output CGST {half:g}%"},
			{"charge_type": "On Net Total", "account_head": sgst, "rate": half, "description": f"Output SGST {half:g}%"},
		]}).insert(ignore_permissions=True).name
	if not out_state:
		igst = make_account(company, abbr, "Output Tax IGST", ["Duties and Taxes"], "Liability", "Tax", gst_rate)
		out_state = frappe.get_doc({"doctype": "Sales Taxes and Charges Template", "title": "Output GST Out-state",
		                            "company": company, "taxes": [
			{"charge_type": "On Net Total", "account_head": igst, "rate": gst_rate, "description": f"Output IGST {gst_rate:g}%"},
		]}).insert(ignore_permissions=True).name
	return in_state, out_state


# ------------------------------------------------------------ project per site
def ensure_project(site, s=None):
	"""The site's ERPNext Project (made once); returns its name."""
	s = s or erp_settings()
	if not s or site.get("erp_project"):
		return site.get("erp_project")
	title = " - ".join(filter(None, [site.name, site.node_id, site.get("job_id") and f"Job {site.job_id}"]))[:140]
	project = frappe.db.get_value("Project", {"project_name": title}, "name")
	if not project:
		doc = frappe.get_doc({"doctype": "Project", "project_name": title, "company": s.erp_company, "customer": s.erp_customer,
		                      "status": "Open", "expected_start_date": site.get("po_start_date"),
		                      "estimated_costing": flt(site.get("po_amount")), "cost_center": s.erp_cost_center})
		doc.flags.ignore_permissions = True
		doc.insert()
		project = doc.name
	frappe.db.set_value("UG Site", site.name, "erp_project", project, update_modified=False)
	site.erp_project = project
	return project


def site_on_update(doc, method=None):
	"""doc_events: UG Site on_update."""
	if "erpnext" not in frappe.get_installed_apps() or doc.get("erp_project") or not doc.meta.has_field("erp_project"):
		return
	s = erp_settings()
	if s:
		ensure_project(doc, s)


# ------------------------------------------------------------ sales invoice
def invoice_on_submit(doc, method=None):
	"""doc_events: UG Invoice on_submit - the approved bill goes to the books."""
	s = erp_settings()
	if not s or doc.get("erp_sales_invoice"):
		return
	si = make_sales_invoice(doc, s)
	doc.db_set("erp_sales_invoice", si, update_modified=False)


def make_sales_invoice(doc, s):
	site = frappe.get_doc("UG Site", doc.ug_site)
	project = ensure_project(site, s)
	si = frappe.new_doc("Sales Invoice")
	# 2026-12-02: India Compliance - the GST addresses are set, so it fills company / customer GSTIN, place of supply and
	# GST category from them and makes the e-invoice (IRN) on submit when e-invoicing is on in GST Settings
	si.update(gst_addresses(s))
	si.update({
		"company": s.erp_company, "customer": s.erp_customer, "posting_date": doc.invoice_date, "set_posting_time": 1,
		"due_date": add_days(getdate(doc.invoice_date), 30), "po_no": doc.po_number, "po_date": doc.po_date,
		"project": project, "cost_center": s.erp_cost_center,
		"remarks": f"{doc.bill_type or ''} - Job {doc.job_id or '-'} - {doc.site_label or doc.ug_site} ({doc.name})",
	})
	uom_metre = frappe.db.get_value("Item", s.erp_service_item, "stock_uom")
	for row in doc.items:
		amount, qty = flt(row.amount, 2), flt(row.qty)
		text = "\n".join(filter(None, [row.description, f"SITE ID - {doc.site_label or doc.ug_site}", f"JOB ID - {doc.job_id}"
		                                if doc.job_id else None]))
		metres = (row.uom or "").strip().lower() in METRE_UOMS and (uom_metre or "").lower() in METRE_UOMS
		line = {"item_code": s.erp_service_item, "description": text, "cost_center": s.erp_cost_center, "project": project}
		if qty and metres and abs(flt(flt(amount / qty, 2) * qty, 2) - amount) < 0.005:
			line.update({"qty": qty, "rate": flt(amount / qty, 2)})
		else:
			# the bill % does not divide into a 2-decimal rate (or another unit): one lump line, qty in the text
			line.update({"qty": 1, "rate": amount, "description": f"{text}\n{flt(qty):g} {row.uom or ''} x {flt(row.rate):g}"})
		if row.hsn_sac and si.meta.get_field("items") and frappe.get_meta("Sales Invoice Item").has_field("gst_hsn_code"):
			line["gst_hsn_code"] = row.hsn_sac
		si.append("items", line)
	if flt(doc.penalty_amount):
		si.apply_discount_on = "Net Total"
		si.discount_amount = flt(doc.penalty_amount)
	si.taxes_and_charges = s.erp_tax_out_state if doc.tax_type == "IGST" else s.erp_tax_in_state
	si.set("taxes", [])
	if si.taxes_and_charges:
		si.append_taxes_from_master()
	si.flags.ignore_permissions = True
	si.set_missing_values()
	si.calculate_taxes_and_totals()
	if abs(flt(si.net_total) - flt(doc.taxable_amount)) > 0.5 or abs(flt(si.rounded_total or si.grand_total) - flt(doc.grand_total)) > 1:
		frappe.throw(_("ERPNext Sales Invoice would be {0} (taxable {1}) but the bill is {2} (taxable {3}): check the GST template "
		               "in UG Settings → ERPNext.").format(si.rounded_total or si.grand_total, si.net_total, doc.grand_total,
		                                                   doc.taxable_amount))
	si.insert(set_name=doc.invoice_no)
	si.submit()
	return si.name


def gst_addresses(s):
	"""2026-12-02: the company's own address and the customer's billing / shipping addresses (ERPNext Address)."""
	def party_address(link_doctype, link_name, **filters):
		names = frappe.get_all("Dynamic Link", filters={"link_doctype": link_doctype, "link_name": link_name,
		                                                "parenttype": "Address"}, pluck="parent")
		if not names:
			return None
		rows = frappe.get_all("Address", filters={"name": ["in", names], "disabled": 0, **filters},
		                      fields=["name", "address_type", "is_primary_address", "is_shipping_address"],
		                      order_by="is_primary_address desc, creation asc")
		return rows
	out = {}
	company_rows = party_address("Company", s.erp_company, is_your_company_address=1) or []
	if company_rows:
		out["company_address"] = company_rows[0].name
	rows = party_address("Customer", s.erp_customer) or []
	billing = next((r.name for r in rows if r.address_type == "Billing"), rows[0].name if rows else None)
	shipping = next((r.name for r in rows if r.is_shipping_address or r.address_type == "Shipping"), billing)
	if billing:
		out["customer_address"] = billing
	if shipping:
		out["shipping_address_name"] = shipping
	return out


def e_invoice_log_on_update(log, method=None):
	"""2026-12-02: doc_events "e-Invoice Log" (India Compliance) - the IRN, Ack No / Date and QR of a Sales Invoice made
	from a UG Invoice are copied onto the UG Invoice, so its print and the portal pack carry them."""
	if log.reference_doctype != "Sales Invoice" or not log.reference_name or log.get("is_cancelled"):
		return
	if log.get("is_generated_in_sandbox_mode"):
		return
	name = frappe.db.get_value("UG Invoice", {"erp_sales_invoice": log.reference_name, "docstatus": 1}, "name")
	if name:
		copy_irn(name, log)


def copy_irn(invoice, log):
	doc = frappe.get_doc("UG Invoice", invoice)
	if doc.irn == log.irn and doc.qr_code:
		return
	doc.irn, doc.ack_no, doc.ack_date = log.irn, log.acknowledgement_number, log.acknowledged_on
	if log.signed_qr_code:
		import base64

		from india_compliance.gst_india.utils.jinja import get_qr_code

		f = frappe.get_doc({"doctype": "File", "file_name": f"irn-qr-{doc.name}.png", "attached_to_doctype": doc.doctype,
		                    "attached_to_name": doc.name, "attached_to_field": "qr_code", "is_private": 1,
		                    "content": base64.b64decode(get_qr_code(log.signed_qr_code))})
		f.flags.ignore_permissions = True
		f.insert()
		doc.qr_code = f.file_url
	doc.flags.ignore_permissions = True
	doc.save()


@frappe.whitelist(methods=["POST"])
def e_invoice(invoice):
	"""2026-12-02: "Generate e-Invoice" on an approved UG Invoice - India Compliance makes the IRN for its Sales Invoice
	(or the IRN it already made is fetched), then IRN / Ack / QR are copied here."""
	doc = frappe.get_doc("UG Invoice", invoice)
	doc.check_permission("submit")
	if doc.docstatus != 1:
		frappe.throw(_("Approve the invoice first."))
	if not doc.get("erp_sales_invoice"):
		frappe.throw(_("This invoice has no ERPNext Sales Invoice yet (UG Settings -> Post to ERPNext)."))
	if "india_compliance" not in frappe.get_installed_apps():
		frappe.throw(_("India Compliance is not installed on this site."))
	si = doc.erp_sales_invoice
	if not frappe.db.get_value("Sales Invoice", si, "irn"):
		if not frappe.db.get_single_value("GST Settings", "enable_e_invoice"):
			frappe.throw(_("Turn on e-Invoice in GST Settings (India Compliance) first."))
		from india_compliance.gst_india.utils.e_invoice import generate_e_invoice

		generate_e_invoice(si)
	irn = frappe.db.get_value("Sales Invoice", si, "irn")
	if not irn:
		frappe.throw(_("The e-invoice was not made: see the Sales Invoice {0}.").format(si))
	copy_irn(doc.name, frappe.get_doc("e-Invoice Log", irn))
	return irn


def invoice_on_cancel(doc, method=None):
	"""doc_events: UG Invoice on_cancel - its Sales Invoice is cancelled too."""
	name = doc.get("erp_sales_invoice")
	if name and frappe.db.get_value("Sales Invoice", name, "docstatus") == 1:
		si = frappe.get_doc("Sales Invoice", name)
		si.flags.ignore_permissions = True
		si.cancel()


# ------------------------------------------------------------ payment entry
def receipt_on_submit(doc, method=None):
	"""doc_events: UG Payment Receipt on_submit - the money in, with Airtel's deductions."""
	s = erp_settings()
	if not s or doc.get("erp_payment_entry"):
		return
	doc.db_set("erp_payment_entry", make_payment_entry(doc, s), update_modified=False)


def make_payment_entry(doc, s):
	from erpnext.accounts.party import get_party_account

	if not s.erp_bank_account:
		frappe.throw(_("UG Settings → ERPNext: set the Bank Account for receipts."))
	pe = frappe.new_doc("Payment Entry")
	receivable = get_party_account("Customer", s.erp_customer, s.erp_company)
	pe.update({
		"payment_type": "Receive", "company": s.erp_company, "posting_date": doc.receipt_date,
		"party_type": "Customer", "party": s.erp_customer, "paid_from": receivable, "paid_to": s.erp_bank_account,
		"paid_amount": flt(doc.amount_received), "received_amount": flt(doc.amount_received),
		"source_exchange_rate": 1, "target_exchange_rate": 1,
		"reference_no": doc.bank_reference, "reference_date": doc.receipt_date,
		"remarks": f"{doc.name}: {doc.bank_reference or ''} {doc.remarks or ''}".strip(),
	})
	totals = {"tds": 0.0, "penalty": 0.0, "other_deduction": 0.0, "reward": 0.0}
	for row in doc.allocations:
		si = frappe.db.get_value("UG Invoice", row.invoice, "erp_sales_invoice")
		if not si:
			frappe.throw(_("Row {0}: invoice {1} has no ERPNext Sales Invoice (it was approved before ERPNext posting was "
			               "switched on). Post it first: underground.erp.post_invoice").format(row.idx, row.invoice))
		allocated = flt(row.amount) + flt(row.tds) + flt(row.penalty) + flt(row.other_deduction) - flt(row.reward)
		pe.append("references", {"reference_doctype": "Sales Invoice", "reference_name": si, "allocated_amount": flt(allocated, 2)})
		for key in totals:
			totals[key] += flt(row.get(key))
	accounts = {"tds": s.erp_tds_account, "penalty": s.erp_penalty_account, "other_deduction": s.erp_other_deduction_account,
	            "reward": s.erp_reward_account}
	labels = {"tds": "TDS deducted by Airtel", "penalty": "Penalty deducted by Airtel", "other_deduction": "Other deduction by Airtel",
	          "reward": "Performance reward from Airtel"}
	for key, amount in totals.items():
		if not flt(amount, 2):
			continue
		if not accounts[key]:
			frappe.throw(_("UG Settings → ERPNext: set the account for {0}.").format(labels[key]))
		# a reward is paid on top, so it is a negative deduction
		pe.append("deductions", {"account": accounts[key], "cost_center": s.erp_cost_center, "description": labels[key],
		                         "amount": flt(-amount if key == "reward" else amount, 2)})
	pe.flags.ignore_permissions = True
	pe.setup_party_account_field()
	pe.set_missing_values()
	pe.set_missing_ref_details()
	pe.set_amounts()
	pe.insert()
	pe.submit()
	return pe.name


def receipt_on_cancel(doc, method=None):
	name = doc.get("erp_payment_entry")
	if name and frappe.db.get_value("Payment Entry", name, "docstatus") == 1:
		pe = frappe.get_doc("Payment Entry", name)
		pe.flags.ignore_permissions = True
		pe.cancel()


# ------------------------------------------------------------ catch-up
@frappe.whitelist()
def post_invoice(name):
	"""Post an approved UG Invoice that has no Sales Invoice yet (approved before posting was on)."""
	frappe.only_for(("System Manager", "UG Admin", "UG CFO"))
	doc = frappe.get_doc("UG Invoice", name)
	if doc.docstatus != 1:
		frappe.throw(_("Only an approved invoice is posted."))
	invoice_on_submit(doc)
	frappe.db.commit()
	return doc.get("erp_sales_invoice")


@frappe.whitelist()
def post_receipt(name):
	"""Post a submitted UG Payment Receipt that has no Payment Entry yet."""
	frappe.only_for(("System Manager", "UG Admin", "UG CFO"))
	doc = frappe.get_doc("UG Payment Receipt", name)
	if doc.docstatus != 1:
		frappe.throw(_("Only a submitted receipt is posted."))
	receipt_on_submit(doc)
	frappe.db.commit()
	return doc.get("erp_payment_entry")


def post_all():
	"""bench execute underground.erp.post_all - every approved invoice and submitted receipt not posted yet."""
	for name in frappe.get_all("UG Invoice", {"docstatus": 1, "erp_sales_invoice": ["is", "not set"]}, pluck="name",
	                           order_by="invoice_date asc"):
		print(name, "->", post_invoice(name))
	for name in frappe.get_all("UG Payment Receipt", {"docstatus": 1, "erp_payment_entry": ["is", "not set"]}, pluck="name",
	                           order_by="receipt_date asc"):
		print(name, "->", post_receipt(name))


# ------------------------------------------------------------ vendors (2026-11-28)
# 2026-11-28: a UG Vendor is an ERPNext Supplier; a paid UG Vendor Payment is an ERPNext Payment Entry (Pay),
# with TDS by ERPNext's Tax Withholding when the supplier has a TDS category. Accounts, payable and cost
# centre come from the ERPNext Company defaults; the bank / cash account from the Mode of Payment.
def vendor_company():
	"""The ERPNext company for vendors: the one in UG Settings, else the default company."""
	s = erp_settings()
	return (s and s.erp_company) or frappe.defaults.get_user_default("Company") or frappe.db.get_single_value(
		"Global Defaults", "default_company")


def supplier_group_for(vendor):
	"""The vendor's own group, else Buying Settings' default, else a 'UG Vendors' group (made once)."""
	if vendor.get("supplier_group"):
		return vendor.supplier_group
	group = frappe.db.get_single_value("Buying Settings", "supplier_group")
	if group:
		return group
	if not frappe.db.exists("Supplier Group", "UG Vendors"):
		root = frappe.db.get_value("Supplier Group", {"is_group": 1, "parent_supplier_group": ["in", ["", None]]}, "name")
		frappe.get_doc({"doctype": "Supplier Group", "supplier_group_name": "UG Vendors", "parent_supplier_group": root}).insert(
			ignore_permissions=True)
	return "UG Vendors"


def sync_supplier(vendor):
	"""2026-11-28 (UG Vendor on_update): create / update its ERPNext Supplier; returns the Supplier name."""
	if "erpnext" not in frappe.get_installed_apps() or not frappe.db.exists("DocType", "Supplier"):
		return None
	name = vendor.get("supplier") if vendor.get("supplier") and frappe.db.exists("Supplier", vendor.supplier) else None
	sup = frappe.get_doc("Supplier", name) if name else frappe.new_doc("Supplier")
	meta = sup.meta
	values = {"supplier_name": vendor.vendor_name, "supplier_group": supplier_group_for(vendor),
	          "disabled": 0 if cint(vendor.get("is_active", 1)) else 1}
	if vendor.get("tax_withholding_category"):
		values["tax_withholding_category"] = vendor.tax_withholding_category
	# India Compliance fields, when installed
	if meta.has_field("pan") and vendor.get("pan"):
		values["pan"] = vendor.pan
	if meta.has_field("gstin"):
		values["gstin"] = vendor.get("gstin") or None
		if meta.has_field("gst_category"):
			values["gst_category"] = "Registered Regular" if vendor.get("gstin") else "Unregistered"
	if not name:
		values.update({"supplier_type": "Company"} if meta.has_field("supplier_type") else {})
		for field, value in (("mobile_no", vendor.get("contact_no")), ("email_id", vendor.get("email"))):
			if meta.has_field(field) and value:
				values[field] = value
	sup.update(values)
	sup.flags.ignore_permissions = True
	sup.flags.ignore_mandatory = True
	sup.save()
	if vendor.get("supplier") != sup.name:
		frappe.db.set_value("UG Vendor", vendor.name, "supplier", sup.name, update_modified=False)
		vendor.supplier = sup.name
	return sup.name


def mode_account(mode_of_payment, company):
	"""The company's account of a Mode of Payment, else the company's default bank / cash account."""
	acc = frappe.db.get_value("Mode of Payment Account", {"parent": mode_of_payment, "company": company}, "default_account") \
		if mode_of_payment else None
	if acc:
		return acc
	kind = frappe.db.get_value("Mode of Payment", mode_of_payment, "type") if mode_of_payment else None
	field = "default_cash_account" if kind == "Cash" else "default_bank_account"
	return frappe.get_cached_value("Company", company, field) or frappe.get_cached_value(
		"Company", company, "default_cash_account")


def vendor_payment_entry(pay, paid_on, mode_of_payment=None, reference_no=None):
	"""2026-11-28: the ERPNext Payment Entry (Pay) of a UG Vendor Payment; returns (name, tds, net)."""
	from erpnext.accounts.party import get_party_account

	company = vendor_company()
	vendor = frappe.get_doc("UG Vendor", pay.vendor)
	supplier = sync_supplier(vendor)
	if not supplier:
		frappe.throw(_("Vendor {0} has no ERPNext Supplier.").format(pay.vendor))
	paid_from = mode_account(mode_of_payment, company)
	if not paid_from:
		frappe.throw(_("Set the account of Mode of Payment {0} for {1} (or the company's default bank / cash account).").format(
			mode_of_payment or "-", company))
	project = frappe.db.get_value("UG Site", pay.site, "erp_project") if pay.site else None
	cost_center = frappe.get_cached_value("Company", company, "cost_center")
	pe = frappe.new_doc("Payment Entry")
	pe.update({
		"payment_type": "Pay", "company": company, "posting_date": paid_on, "mode_of_payment": mode_of_payment,
		"party_type": "Supplier", "party": supplier, "paid_from": paid_from,
		"paid_to": get_party_account("Supplier", supplier, company),
		"paid_amount": flt(pay.amount), "received_amount": flt(pay.amount), "source_exchange_rate": 1, "target_exchange_rate": 1,
		"reference_no": reference_no or pay.name, "reference_date": paid_on, "project": project, "cost_center": cost_center,
		"remarks": f"{pay.name}: {pay.slab} - {pay.site} {pay.job_id or ''}".strip(),
	})
	category = frappe.db.get_value("Supplier", supplier, "tax_withholding_category")
	if category and pe.meta.has_field("apply_tds"):
		pe.apply_tds = 1
		pe.tax_withholding_category = category
	pe.flags.ignore_permissions = True
	pe.setup_party_account_field()
	pe.set_missing_values()
	pe.insert()
	pe.submit()
	tds = abs(flt(pe.get("total_taxes_and_charges")))
	return pe.name, tds, flt(pe.paid_amount) - tds


def payment_entry_on_cancel(doc, method=None):
	"""2026-11-28 (Payment Entry on_cancel): the UG Vendor Payment it paid goes back to Unpaid."""
	if doc.party_type != "Supplier":
		return
	for name in frappe.get_all("UG Vendor Payment", filters={"payment_entry": doc.name}, pluck="name"):
		frappe.db.set_value("UG Vendor Payment", name, {"payment_status": "Unpaid", "paid_on": None, "payment_entry": None,
		                                                "tds_amount": 0, "net_paid": 0}, update_modified=False)
		from underground.vendor_billing import refresh_commercial

		refresh_commercial(frappe.db.get_value("UG Vendor Payment", name, "commercial"))
