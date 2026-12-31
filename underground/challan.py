# Last edited: 2026-12-31  (UG Settings: Reco Excel Template - Airtel's reco sheet the Excel is filled into; 2026-12-28: Inward: + Transportation Mode, TPT ID, Date of Supply, Consignee (Shipped To), Box Qty; challan photo / scanned PDF read with the offline OCR (challan_ocr); Inward: CWIP ID / PO typed from the paper challan finds the node's UG Site (Site by CWIP ID), node / PO / VLC filled; site_inwards - the site's Airtel inwards for its Material tab; Contractor Name / Number hidden - the PM receives the material; Material Approved By filled by the system - read-only; 2026-12-14: PM warehouse links to Employee; Stock Entry: item list above the challan fields; 2026-12-10: D.C. No renamed Delivery Challan No.; Stock Entry challan fields grouped: Challan, Airtel Reference, Transport, Contractor, Checked / Signed By)
# Copyright (c) 2026, huda and contributors
"""2026-11-24: material paperwork on ERPNext Stock Entries, as the client gets / gives it.

Inward  - Airtel's "Delivery Challan" (Invoice-cum-Challan): Airtel sends material in bulk to our store; the
          challan's PO / CWIP / Node in the consignee address is kept only as a reference (for Airtel's
          reconciliation), the stock goes to the store warehouse. Entered by hand, or read from the challan
          PDF (read_airtel_challan): challan no / date, vehicle, LR, transporter, PO, CWIP, node and the item
          lines (Airtel item code -> our item by its Material Code, KMS -> metres).
Outward - "Delivery Challan For Project Work": D.C. No (own series from UG Settings), work category,
          contractor, other material, cable ID with start / end reading, link details, approved / issued /
          received / authorised by. Print format "RKBG Delivery Challan" (2026-11-28: company name, address,
          GSTIN, CIN and logo from UG Settings -> Our Company, no longer Evisions).
Opening - import_opening: the stock lying today at each store (CSV / Excel: Warehouse, Item, Qty, Drum ID,
          VLC) as Material Receipts marked Opening.
Airtel  - import_airtel_dump: Airtel's Oracle material dump (Move Order Transfer / PO Receipt per locator)
          into UG Airtel Material Txn, matched against our Inward by locator in the report
          "Airtel Material Dump Reconciliation".
"""

import io
import re

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, nowdate

RECEIPT = "eval:doc.purpose=='Material Receipt' || doc.stock_entry_type=='Material Receipt'"
TRANSFER = "eval:doc.purpose=='Material Transfer' || doc.stock_entry_type=='Material Transfer'"
INWARD_STATUS = ["Received", "Return Inward", "Cancelled"]
WORK_CATEGORIES = ["UG", "FTTH", "FTTB", "LM", "O&M / Rework", "Extra Work", "Other"]
DC_START = 2400

CUSTOM_FIELDS = {
	"UG Settings": [
		{"fieldname": "ug_dc_start", "fieldtype": "Int", "label": "Outward DC No Starts At", "default": str(DC_START),
		 "insert_after": "erp_stock_enabled"},
		# 2026-11-28: Airtel's Oracle sub-inventory names (dump classification) and the reco / MRS sign-off lines
		{"fieldname": "sec_ug_airtel_material", "fieldtype": "Section Break", "label": "Airtel Material Dump and Reco",
		 "insert_after": "ug_dc_start", "collapsible": 1},
		{"fieldname": "ug_airtel_store_subinv", "fieldtype": "Small Text", "label": "Airtel Store Sub-Inventories",
		 "default": "STORES\nSTORE1", "insert_after": "sec_ug_airtel_material"},
		{"fieldname": "ug_airtel_cwip_subinv", "fieldtype": "Data", "label": "Airtel Consumption Sub-Inventory",
		 "default": "CWIP-CL", "insert_after": "ug_airtel_store_subinv"},
		{"fieldname": "ug_airtel_contractor_subinv", "fieldtype": "Data", "label": "Airtel Contractor Sub-Inventory",
		 "default": "CONTRACTOR", "insert_after": "ug_airtel_cwip_subinv"},
		{"fieldname": "cb_ug_airtel_material", "fieldtype": "Column Break", "insert_after": "ug_airtel_contractor_subinv"},
		{"fieldname": "ug_reco_contact_person", "fieldtype": "Data", "label": "Reco Contact Person",
		 "insert_after": "cb_ug_airtel_material"},
		{"fieldname": "ug_reco_contact_phone", "fieldtype": "Data", "label": "Reco Contact Phone", "insert_after": "ug_reco_contact_person"},
		{"fieldname": "ug_reco_signatory_1", "fieldtype": "Data", "label": "Reco Signatory 1", "insert_after": "ug_reco_contact_phone"},
		{"fieldname": "ug_reco_signatory_1_title", "fieldtype": "Data", "label": "Reco Signatory 1 Title",
		 "insert_after": "ug_reco_signatory_1"},
		{"fieldname": "ug_reco_signatory_2", "fieldtype": "Data", "label": "Reco Signatory 2", "insert_after": "ug_reco_signatory_1_title"},
		{"fieldname": "ug_reco_signatory_2_title", "fieldtype": "Data", "label": "Reco Signatory 2 Title",
		 "insert_after": "ug_reco_signatory_2"},
		{"fieldname": "ug_reco_excel_template", "fieldtype": "Attach", "label": "Reco Excel Template",  # 2026-12-31: blank = Airtel's sheet kept with the app
		 "insert_after": "ug_reco_signatory_2_title"},
	],
	# 2026-11-24: a Project Manager's own warehouse (left-over from his sites, underground.pm_stock)
	"Warehouse": [
		{"fieldname": "ug_project_manager", "fieldtype": "Link", "options": "Employee", "label": "Project Manager", "ignore_user_permissions": 1,  # 2026-12-14: Employee
		 "read_only": 1, "insert_after": "ug_site"},
	],
	"Stock Entry": [
		# Inward: the Airtel challan
		{"fieldname": "ug_challan_date", "fieldtype": "Date", "label": "Challan Date", "insert_after": "ug_challan_no",
		 "depends_on": RECEIPT},
		{"fieldname": "ug_inward_status", "fieldtype": "Select", "label": "Inward Status", "options": "\n".join(INWARD_STATUS),
		 "default": "Received", "insert_after": "ug_challan_date", "depends_on": RECEIPT},
		{"fieldname": "ug_locator", "fieldtype": "Data", "label": "Airtel Locator (VLC)", "insert_after": "ug_move_order_no",
		 "depends_on": RECEIPT},
		{"fieldname": "ug_airtel_po", "fieldtype": "Data", "label": "Airtel PO (on challan)", "insert_after": "ug_locator",
		 "depends_on": RECEIPT},
		{"fieldname": "ug_cwip_id", "fieldtype": "Data", "label": "CWIP ID (on challan)", "insert_after": "ug_airtel_po",
		 "depends_on": RECEIPT},
		{"fieldname": "ug_airtel_node", "fieldtype": "Data", "label": "Node ID (on challan)", "insert_after": "ug_cwip_id",
		 "depends_on": RECEIPT},
		{"fieldname": "ug_airtel_site", "fieldtype": "Link", "options": "UG Site", "label": "Node's Site (by CWIP ID)",  # 2026-12-28: user - material mapped to the node
		 "insert_after": "ug_airtel_node", "depends_on": RECEIPT},
		{"fieldname": "ug_lr_no", "fieldtype": "Data", "label": "LR No", "insert_after": "ug_vehicle_no", "depends_on": RECEIPT},
		{"fieldname": "ug_transporter", "fieldtype": "Data", "label": "Transporter (TPT Name)", "insert_after": "ug_lr_no",
		 "depends_on": RECEIPT},
		{"fieldname": "ug_challan_value", "fieldtype": "Currency", "label": "Challan Value", "insert_after": "ug_transporter",
		 "depends_on": RECEIPT},
		# 2026-11-28: more from the Airtel challan and the gate stamp; GRN check (M6)
		{"fieldname": "ug_eway_bill_no", "fieldtype": "Data", "label": "E-way Bill No", "insert_after": "ug_challan_value",
		 "depends_on": RECEIPT},
		{"fieldname": "ug_irn", "fieldtype": "Data", "label": "IRN (on challan)", "insert_after": "ug_eway_bill_no",
		 "depends_on": RECEIPT},
		{"fieldname": "ug_gate_entry_no", "fieldtype": "Data", "label": "Gate Entry (G.E.N.) No", "insert_after": "ug_irn",
		 "depends_on": RECEIPT},
		{"fieldname": "ug_sr_no", "fieldtype": "Data", "label": "SR No", "insert_after": "ug_gate_entry_no", "depends_on": RECEIPT},
		{"fieldname": "ug_shipped_from", "fieldtype": "Data", "label": "Shipped From (Airtel Warehouse)", "insert_after": "ug_sr_no",
		 "depends_on": RECEIPT},
		# 2026-12-28: user - everything on the challan captured: these were not on the Inward yet
		{"fieldname": "ug_ship_to", "fieldtype": "Small Text", "label": "Consignee (Shipped To)", "insert_after": "ug_shipped_from",
		 "depends_on": RECEIPT},
		{"fieldname": "ug_transport_mode", "fieldtype": "Data", "label": "Transportation Mode", "insert_after": "ug_transporter",
		 "depends_on": RECEIPT},
		{"fieldname": "ug_tpt_id", "fieldtype": "Data", "label": "TPT ID", "insert_after": "ug_transport_mode", "depends_on": RECEIPT},
		{"fieldname": "ug_supply_date", "fieldtype": "Date", "label": "Date of Supply", "insert_after": "ug_tpt_id",
		 "depends_on": RECEIPT},
		{"fieldname": "ug_box_qty", "fieldtype": "Int", "label": "Box Qty", "insert_after": "ug_sr_no", "depends_on": RECEIPT},
		{"fieldname": "ug_verified_by", "fieldtype": "Data", "label": "Verified By", "insert_after": "ug_shipped_from",
		 "depends_on": RECEIPT},
		# Outward: our Delivery Challan For Project Work
		# 2026-12-10: "D.C. No" -> "Delivery Challan No." (our outward challan number, given on save; prints on the DC)
		{"fieldname": "ug_dc_no", "fieldtype": "Data", "label": "Delivery Challan No.", "read_only": 1, "no_copy": 1, "in_standard_filter": 1,
		 "insert_after": "ug_challan_value", "depends_on": TRANSFER},
		{"fieldname": "ug_work_category", "fieldtype": "Select", "label": "Work Category", "options": "\n" + "\n".join(WORK_CATEGORIES),
		 "insert_after": "ug_dc_no", "depends_on": TRANSFER},
		# 2026-12-28: user - "hide contractor fields": the PM receives the material (Received By) - kept, hidden
		{"fieldname": "ug_contractor_name", "fieldtype": "Data", "label": "Contractor Name", "insert_after": "ug_work_category",
		 "depends_on": TRANSFER, "hidden": 1},
		{"fieldname": "ug_contractor_phone", "fieldtype": "Data", "label": "Contractor Number", "options": "Phone",
		 "insert_after": "ug_contractor_name", "depends_on": TRANSFER, "hidden": 1},
		{"fieldname": "ug_approved_by", "fieldtype": "Data", "label": "Material Approved By", "insert_after": "ug_received_by",
		 "depends_on": TRANSFER, "read_only": 1},  # 2026-12-28: filled by the system (erp_stock.material_approver)
		{"fieldname": "ug_issued_by", "fieldtype": "Data", "label": "Material Issued By", "insert_after": "ug_approved_by",
		 "depends_on": TRANSFER},
		{"fieldname": "ug_authorised_by", "fieldtype": "Data", "label": "Material Authorised By", "insert_after": "ug_issued_by",
		 "depends_on": TRANSFER},
		{"fieldname": "sec_ug_links", "fieldtype": "Section Break", "label": "Link Details", "insert_after": "ug_legacy",
		 "depends_on": TRANSFER, "collapsible": 1},
		{"fieldname": "ug_links", "fieldtype": "Table", "options": "UG DC Link", "label": "Link Details",
		 "insert_after": "sec_ug_links"},
	],
	"Stock Entry Detail": [
		{"fieldname": "ug_airtel_item_code", "fieldtype": "Data", "label": "Airtel Item Code", "insert_after": "ug_end_reading"},
		{"fieldname": "ug_hsn_code", "fieldtype": "Data", "label": "HSN (on challan)", "insert_after": "ug_airtel_item_code"},
		{"fieldname": "ug_lot_no", "fieldtype": "Data", "label": "Lot No", "insert_after": "ug_hsn_code"},
		{"fieldname": "ug_airtel_qty", "fieldtype": "Float", "label": "Qty on Challan", "insert_after": "ug_lot_no"},
		{"fieldname": "ug_airtel_uom", "fieldtype": "Data", "label": "UOM on Challan", "insert_after": "ug_airtel_qty"},
		{"fieldname": "ug_challan_rate", "fieldtype": "Currency", "label": "Rate on Challan", "insert_after": "ug_airtel_uom"},
		# 2026-11-28: GRN - what was accepted / rejected out of the challan qty (M6)
		{"fieldname": "ug_accepted_qty", "fieldtype": "Float", "label": "Accepted Qty", "insert_after": "ug_challan_rate"},
		{"fieldname": "ug_rejected_qty", "fieldtype": "Float", "label": "Rejected Qty", "insert_after": "ug_accepted_qty"},
	],
}


# 2026-12-10: client's ask - the Challan fields regrouped (order below, top to bottom; 2026-12-11: after the items). Fields of
# the other movement stay hidden by their own depends_on; a group with nothing to show is hidden by itself.
CHALLAN_BREAKS = [
	{"fieldname": "cb_ug_challan_2", "fieldtype": "Column Break"},
	{"fieldname": "sec_ug_airtel_ref", "fieldtype": "Section Break", "label": "Airtel Reference (on challan)",
	 "depends_on": RECEIPT, "collapsible": 1},
	{"fieldname": "cb_ug_airtel_ref_1", "fieldtype": "Column Break"},
	{"fieldname": "cb_ug_airtel_ref_2", "fieldtype": "Column Break"},
	{"fieldname": "sec_ug_transport", "fieldtype": "Section Break", "label": "Transport"},
	{"fieldname": "cb_ug_transport", "fieldtype": "Column Break"},
	{"fieldname": "sec_ug_contractor", "fieldtype": "Section Break", "label": "Work"},  # 2026-12-28: contractor fields hidden - Work Category left
	{"fieldname": "cb_ug_contractor", "fieldtype": "Column Break"},
	{"fieldname": "sec_ug_signoff", "fieldtype": "Section Break", "label": "Checked / Signed By"},
	{"fieldname": "cb_ug_signoff", "fieldtype": "Column Break"},
]
CHALLAN_LAYOUT = [
	"sec_ug_challan", "ug_source_party", "ug_challan_no", "ug_challan_date", "ug_challan_copy",
	"cb_ug_challan", "ug_dc_no", "ug_inward_status", "ug_challan_value",
	"cb_ug_challan_2", "ug_po_challan_verified", "ug_quantity_checked",
	"sec_ug_airtel_ref", "ug_move_order_no", "ug_locator", "ug_airtel_po",
	"cb_ug_airtel_ref_1", "ug_cwip_id", "ug_airtel_node", "ug_airtel_site",
	"cb_ug_airtel_ref_2", "ug_eway_bill_no", "ug_irn", "ug_shipped_from", "ug_ship_to",  # 2026-12-28: + consignee
	"sec_ug_transport", "ug_vehicle_no", "ug_lr_no", "ug_transporter", "ug_tpt_id",  # 2026-12-28: + TPT ID
	"cb_ug_transport", "ug_transport_mode", "ug_supply_date", "ug_gate_entry_no", "ug_sr_no", "ug_box_qty",  # 2026-12-28: + mode, supply date, box qty
	"sec_ug_contractor", "ug_team", "ug_work_category",
	"cb_ug_contractor", "ug_contractor_name", "ug_contractor_phone",
	"sec_ug_signoff", "ug_verified_by", "ug_received_by",
	"cb_ug_signoff", "ug_approved_by", "ug_issued_by", "ug_authorised_by", "ug_site_cable", "ug_legacy",
]


def arrange_challan_fields(stock_fields):
	"""2026-12-10: Stock Entry challan fields in CHALLAN_LAYOUT order (insert_after chain), with its group breaks."""
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	by_name = {f["fieldname"]: dict(f) for f in stock_fields["Stock Entry"] + CUSTOM_FIELDS["Stock Entry"] + CHALLAN_BREAKS}
	rows = []
	for i, name in enumerate(CHALLAN_LAYOUT):
		row = by_name[name]
		# 2026-12-11: user's ask - the item list first: the challan groups now come right after the items table (after the
		# totals Frappe would place a new section past the Additional Costs tab break)
		row["insert_after"] = "get_stock_and_rate" if not i else CHALLAN_LAYOUT[i - 1]
		rows.append(row)
	create_custom_fields({"Stock Entry": rows}, update=True)


def setup_challan():
	"""bench --site ug.local execute underground.challan.setup_challan (also run after every migrate)."""
	if "erpnext" not in frappe.get_installed_apps():
		return
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	from underground.erp_stock import CUSTOM_FIELDS as STOCK_FIELDS

	create_custom_fields(STOCK_FIELDS, update=True)
	create_custom_fields(CUSTOM_FIELDS, update=True)
	arrange_challan_fields(STOCK_FIELDS)  # 2026-12-10
	for dt in set(STOCK_FIELDS) | set(CUSTOM_FIELDS):
		frappe.clear_cache(doctype=dt)
	# 2026-11-24: ERPNext's Stock Balance is a "prepared report" (built by a background job, blank without a
	# worker); our stock is small, so it runs straight away
	if frappe.db.exists("Report", "Stock Balance"):
		frappe.db.set_value("Report", "Stock Balance", "prepared_report", 0, update_modified=False)
	frappe.db.commit()


def after_migrate():
	try:
		setup_challan()
		store_company_defaults()
	except Exception:
		frappe.log_error(title="UG: challan custom fields")


# 2026-11-28: company / customer details now come from ERPNext (underground.parties); only settings ERPNext has
# no field for are given their defaults here
COMPANY_FIELDS = ("airtel_vendor_name", "reco_customer_division", "approval_due_days", "row_default_sla_days",
                  "billing_40_after_days")


def store_company_defaults():
	"""2026-11-28: these UG Settings show their defaults (from the field defaults) until someone edits them."""
	meta = frappe.get_meta("UG Settings")
	for field in COMPANY_FIELDS:
		df = meta.get_field(field)
		stored = frappe.db.sql("select 1 from `tabSingles` where doctype='UG Settings' and field=%s", field)
		if df and df.default and not stored:
			frappe.db.set_single_value("UG Settings", field, df.default)


# ------------------------------------------------------------ helpers
def locator_key(text):
	"""Airtel locator in any spelling ("61027.TNGC.2756758.CONT1252", "61027 TNGC 2756758", "6107 TNGQ3004977")
	-> "TNGC.2756758"."""
	m = re.search(r"TNG\s*([A-Z])\W*(\d{5,9})", (text or "").upper())
	return f"TNG{m.group(1)}.{m.group(2)}" if m else None


def site_by_locator():
	return {k: s for s, v in frappe.get_all("UG Site", filters={"vlc_code": ["is", "set"]}, fields=["name", "vlc_code"],
	                                         as_list=True) if (k := locator_key(v))}


def items_by_code():
	"""Airtel item code -> UG Material Item (with its unit and group)."""
	return {r.material_code.strip().upper(): r for r in frappe.get_all(
		"UG Material Item", filters={"material_code": ["is", "set"]}, fields=["name", "material_code", "uom", "item_group"])}


def item_by_description(desc):
	"""Fallback when the Airtel code is not on any material: by words in the description."""
	d = (desc or "").upper()
	fibre = "96" if re.search(r"\b96\s*F", d) else "24" if re.search(r"\b24\s*F", d) else None
	rules = [
		("FMS" in d and fibre, f"{fibre}F FMS"),
		(("JOINT" in d or "CLOSURE" in d or "CLOUSER" in d) and fibre, f"{fibre}F Joint Closure"),
		(("OFC" in d or "FIBRE" in d or "FIBER" in d) and fibre, f"{fibre}F"),
		("COUPLER" in d, "Coupler"),
		("END PLUG" in d or "END CAP" in d, "End Plug"),
		("SIMPLEX" in d, "Simplex"),
		("DWC" in d, "DWC"),
		("DUCT" in d, "Duct Orange"),
	]
	for ok, name in rules:
		if ok and frappe.db.exists("UG Material Item", name):
			return name
	return None


def to_item_qty(qty, airtel_uom, item_uom, item_group=None):
	"""Airtel gives cable / duct in KMS; our cable / duct is in metres."""
	u = (airtel_uom or "").strip().upper()
	metres = (item_uom or "").strip().lower() in ("mtr", "mtrs", "m", "meter", "metre", "meters", "metres")
	if metres and (u in ("KM", "KMS", "KMTR") or (not u and item_group in ("Cable", "Duct"))):
		return flt(qty) * 1000
	return flt(qty)


def file_content(file_url):
	f = frappe.get_doc("File", {"file_url": file_url})
	return f.get_content(), f.file_name or file_url


# ------------------------------------------------------------ Airtel challan PDF
DATE_RE = r"(\d{1,2}[-/][A-Za-z]{3}[-/]\d{2,4}|\d{1,2}[-/]\d{1,2}[-/]\d{2,4})"
CODE_RE = re.compile(r"^[A-Z]{3}\d{6}$")


def label_value(text, *labels, pattern=r"(\S+)", end=r"(?![\w.])"):
	for label in labels:
		m = re.search(label + r"\s*[:\-]?\s*" + pattern + end, text, re.I)
		if m and m.group(1).strip():
			return m.group(1).strip()
	return None


def read_header(text):
	out = {
		"challan_no": label_value(text, r"Invoice-cum[- ]Challan Number", r"Challan Number", r"Challan No", pattern=r"(\d{5,12})"),
		"challan_date": label_value(text, r"Invoice-cum[- ]Challan Date", r"Challan Date", pattern=DATE_RE),
		"vehicle_no": label_value(text, r"Vehicle No", pattern=r"([A-Z0-9][A-Z0-9\-]{4,24})"),
		"lr_no": label_value(text, r"LR No", pattern=r"([A-Z0-9][A-Z0-9\-/]{2,30})"),
		"transporter": label_value(text, r"TPT Name", pattern=r"([A-Za-z][A-Za-z.&]*(?: [A-Za-z.&]+)*?)",
		                           end=r"(?=\s{2,}|\n|\s+Date|\s*$)"),
	}
	joined = re.sub(r"\s+", " ", text)
	m = re.search(r"PO\s*#\s*(\d{6,12})", joined)
	out["po_no"] = m.group(1) if m else None
	m = re.search(r"CWIP\s*ID\s*:?\s*(CWIP\s*-\s*\d+)", joined, re.I)
	out["cwip_id"] = re.sub(r"\s+", "", m.group(1)).upper() if m else None
	m = re.search(r"Node\s*ID\s*:?\s*(.+?)\s*/?\s*CWIP", joined, re.I)
	out["node_id"] = m.group(1).strip(" /") if m else None
	# 2026-11-28: e-way bill, IRN and the Airtel warehouse it was shipped from, when the PDF has them (M6)
	m = re.search(r"E-?\s*way\s*Bill\s*(?:No\.?|Number)?\s*:?\s*(\d{10,14})", joined, re.I)
	out["eway_bill_no"] = m.group(1) if m else None
	m = re.search(r"\bIRN\s*(?:No\.?)?\s*:?\s*([0-9a-f]{64})", joined, re.I)
	out["irn"] = m.group(1) if m else None
	m = re.search(r"(?:Shipped|Dispatch(?:ed)?)\s*From\s*:?\s*(.{3,80}?)(?:\s{2,}|\s+(?:GSTIN|State|Ship|Bill)\b)", joined, re.I)
	out["shipped_from"] = m.group(1).strip(" :,") if m else None
	out["transport_mode"] = label_value(text, r"Transportation Mode", pattern=r"(Road|Rail|Air|Sea|Ship)")  # 2026-12-28
	out["supply_date"] = label_value(text, r"Date\s*&?\s*Time of Supply", pattern=DATE)  # 2026-12-28
	m = re.search(r"Invoice Total\s*([\d,]+(?:\.\d+)?)", joined, re.I) or re.search(r"Total Taxable Value\s*([\d,]+(?:\.\d+)?)", joined, re.I)
	out["value"] = flt(m.group(1).replace(",", "")) if m else 0
	for key in ("challan_date", "supply_date"):  # 2026-12-28: + supply date
		if out.get(key):
			try:
				out[key] = str(getdate(out[key]))
			except Exception:
				out[key] = None
	return out


def pdf_fragments(content):
	"""Text pieces of the PDF with their page position (x, y), for reading the item table by its columns
	(Airtel's table wraps the item code, HSN, lot and totals over two lines)."""
	from pypdf import PdfReader

	reader = PdfReader(io.BytesIO(content))
	pages = []
	for page in reader.pages:
		parts = []

		def visit(text, cm, tm, _font, _size, parts=parts):
			if text and text.strip():
				x = tm[4] * cm[0] + tm[5] * cm[2] + cm[4]
				y = tm[4] * cm[1] + tm[5] * cm[3] + cm[5]
				parts.append((round(x, 1), round(y, 1), text.strip()))

		plain = page.extract_text(visitor_text=visit) or ""
		pages.append((plain, parts))
	return pages


COLUMNS = [  # header word on the challan -> our key
	("S.N", "sn"), ("Item", "code"), ("Descriptio", "description"), ("HS", "hsn"), ("Lot", "lot"), ("Serial", "serial"),
	("Qty", "qty"), ("UOM", "uom"), ("Rate", "rate"), ("Total", "total"),
]


def table_rows(parts):
	"""Item rows from positioned text: header x positions give the columns, the S.No / code column gives the rows."""
	head = {}
	for x, y, t in parts:
		for word, key in COLUMNS:
			# the leftmost match: "Rate" / "Total" also stand under CGST / SGST and in the totals box further right
			if t.upper().startswith(word.upper()) and len(t) <= len(word) + 6 and (key not in head or x < head[key][0]):
				head[key] = (x, y)
	if not {"code", "qty", "uom"} <= set(head):
		return []
	top = min(y for _x, y in head.values())
	cols = sorted((x, k) for k, (x, _y) in head.items())
	body = [(x, y, t) for x, y, t in parts if y < top - 2]
	# rows start where an item code (or its first half, e.g. "FDM000") sits in the code column
	code_x = head["code"][0]
	next_x = min((x for x, k in cols if x > code_x + 5), default=code_x + 60)
	starts = sorted({y for x, y, t in body if code_x - 8 <= x < next_x - 2 and re.match(r"^[A-Z]{3}\d{2,6}", t)}, reverse=True)
	if not starts:
		return []
	end = None
	for x, y, t in body:
		if re.search(r"Invoice Value|Total Taxable", t, re.I) and (end is None or y > end):
			end = y
	rows = []
	for i, y0 in enumerate(starts):
		y1 = starts[i + 1] if i + 1 < len(starts) else (end if end is not None else y0 - 80)
		cells = {}
		for x, y, t in body:
			if not (y1 < y <= y0 + 2):
				continue
			key = None
			for cx, k in cols:
				if x >= cx - 8:
					key = k
			if key:
				cells.setdefault(key, []).append((-y, x, t))
		row = {}
		for k, bits in cells.items():
			bits.sort()
			sep = " " if k == "description" else ""
			row[k] = sep.join(t for _y, _x, t in bits).strip()
		rows.append(row)
	return rows


def text_rows(text):
	"""Fallback without positions: one line per item (code ... HSN lot No qty UOM rate total)."""
	rows = []
	flat = re.sub(r"[ \t]+", " ", text)
	for m in re.finditer(r"([A-Z]{3}\d{6})\s+(.+?)\s+(\d{8})\s+(\d+)\s+(?:No|Yes)\s+(\d*\.?\d+)\s+(NOS|KMS|KM|MTRS?|EA|NO)\s+"
	                     r"(\d+(?:\.\d+)?)\s+(\d+(?:\.\d+)?)", flat, re.I):
		rows.append({"code": m.group(1), "description": m.group(2), "hsn": m.group(3), "lot": m.group(4), "qty": m.group(5),
		             "uom": m.group(6), "rate": m.group(7), "total": m.group(8)})
	return rows


def number(text):
	m = re.search(r"\d*\.?\d+", (text or "").replace(",", ""))
	return flt(m.group(0)) if m else 0


@frappe.whitelist()
def read_airtel_challan(file_url):
	"""Read an Airtel Delivery Challan PDF -> header fields and item rows for an Inward (Material Receipt)."""
	frappe.has_permission("Stock Entry", "create", throw=True)
	content, name = file_content(file_url)
	low = (name or "").lower()
	if low.endswith(PHOTO_TYPES):  # 2026-12-28: user - a photo of the paper challan is read with OCR
		header, raw = ocr_challan(content)
	elif not low.endswith(".pdf"):
		frappe.throw(_("Attach the challan as a PDF or a photo ({0}).").format(", ".join(PHOTO_TYPES)))
	else:
		try:
			pages = pdf_fragments(content)
		except Exception:
			frappe.throw(_("Could not read this PDF."))
		text = "\n".join(p for p, _parts in pages)
		if len(text.strip()) < 40:
			header, raw = ocr_challan(content, pdf=True)  # 2026-12-28: a scanned PDF - OCR too
		else:
			header = read_header(text)
			raw = []
			for _plain, parts in pages:
				raw += table_rows(parts)
			if not raw:
				raw = text_rows(text)
	codes = items_by_code()
	items, unknown = [], []
	for r in raw:
		code = re.sub(r"\s+", "", r.get("code") or "").upper()
		code = code[:9] if CODE_RE.match(code[:9]) else code
		qty, uom = number(r.get("qty")), re.sub(r"[^A-Za-z]", "", r.get("uom") or "").upper()
		if not code or not qty:
			continue
		m = codes.get(code)
		item = m.name if m else item_by_description(r.get("description"))
		meta = m or (frappe.db.get_value("UG Material Item", item, ["name", "uom", "item_group"], as_dict=True) if item else None)
		row = {"airtel_code": code, "description": (r.get("description") or "").strip(), "hsn": re.sub(r"\D", "", r.get("hsn") or ""),
		       "lot": re.sub(r"\s+", "", r.get("lot") or ""), "airtel_qty": qty, "airtel_uom": uom, "rate": number(r.get("rate")),
		       "value": number(r.get("total")), "item_code": item,
		       "qty": flt(to_item_qty(qty, uom, meta.uom if meta else None, meta.item_group if meta else None), 3),
		       "uom": meta.uom if meta else None}
		items.append(row)
		if not item:
			unknown.append(code)
	found = find_inward_site(header.get("cwip_id"), header.get("po_no"))  # 2026-12-28: same lookup as typing the CWIP ID
	return dict(header, items=items, unknown=unknown, site=found.get("site"), locator=found.get("vlc_code"))


PHOTO_TYPES = (".jpg", ".jpeg", ".png", ".webp")  # 2026-12-28: photo files the challan reader takes


def ocr_challan(content, pdf=False):
	"""2026-12-28: (header, item rows) of a challan photo / scanned PDF, read with the app's offline OCR."""
	from PIL import Image

	from underground.challan_ocr import OCR_WIDTH, read
	from underground.photo_reader import ocr_boxes

	if pdf:
		import pypdfium2

		pages = [p.render(scale=2.5).to_pil() for p in pypdfium2.PdfDocument(content)][:1]  # 2026-12-28: the challan page
	else:
		pages = [Image.open(io.BytesIO(content))]
	boxes = ocr_boxes(pages[0], OCR_WIDTH) if pages else []
	if not boxes:
		frappe.throw(_("No text could be read from this challan. Fill the fields by hand."))
	return read(boxes)


def find_inward_site(cwip_id=None, po_no=None):
	"""2026-12-28: user - Airtel's challan names the CWIP ID of the node the material is for ("CWIP ID:CWIP-94680"):
	the UG Site with that CWIP ID (typed as "CWIP-94680" or "94680"), else the site of the PO on the challan."""
	site = None
	num = re.sub(r"\D", "", cwip_id or "")  # 2026-12-28: only the digits - "CWIP ID:CWIP- 94680" -> 94680
	if num:
		site = (frappe.db.get_value("UG Site", {"cwip_id": ["in", [f"CWIP-{num}", num]]}, "name")  # 2026-12-28: exact
		        or frappe.db.get_value("UG Site", {"cwip_id": ["like", f"%-{num}"]}, "name"))  # 2026-12-28: "CWIP - 94680" etc.
	po = re.sub(r"\D", "", po_no or "")  # 2026-12-28: "PO#10009214" -> 10009214
	if not site and po:
		site = frappe.db.get_value("UG Site", {"po_number": po}, "name")  # 2026-12-28: no CWIP match - the PO's site
	if not site:
		return {}
	d = frappe.db.get_value("UG Site", site, ["name", "node_id", "cwip_id", "po_number", "vlc_code"], as_dict=True)
	return {"site": d.name, "node_id": d.node_id, "cwip_id": d.cwip_id, "po_no": d.po_number, "vlc_code": d.vlc_code}


@frappe.whitelist()
def inward_site(cwip_id=None, po_no=None):
	"""2026-12-28: Inward form - the node's site for the CWIP ID / PO typed from a paper challan."""
	frappe.has_permission("Stock Entry", "create", throw=True)
	return find_inward_site(cwip_id, po_no)


@frappe.whitelist()
def site_inwards(site):
	"""2026-12-28: the Airtel inwards (submitted Material Receipts) mapped to this site by CWIP ID, with their items."""
	frappe.has_permission("UG Site", "read", doc=site, throw=True)
	if not frappe.has_permission("Stock Entry", "read"):
		return []  # 2026-12-28: no stock access - nothing shown
	rows = frappe.get_all("Stock Entry", filters={"ug_airtel_site": site, "docstatus": 1, "purpose": "Material Receipt"},
	                      fields=["name", "posting_date", "ug_challan_no", "ug_challan_date", "ug_cwip_id"],
	                      order_by="posting_date desc")
	for r in rows:  # 2026-12-28: each inward's items
		r["items"] = frappe.get_all("Stock Entry Detail", filters={"parent": r.name},
		                            fields=["item_code", "item_name", "qty", "uom"], order_by="idx")
	return rows


# ------------------------------------------------------------ Stock Entry hooks
def stock_entry_before_validate(doc, method=None):
	if doc.purpose == "Material Receipt":
		# 2026-12-28: user - the material is mapped to the node whose CWIP ID is on the challan
		if not doc.get("ug_airtel_site") and (doc.get("ug_cwip_id") or doc.get("ug_airtel_po")):
			found = find_inward_site(doc.get("ug_cwip_id"), doc.get("ug_airtel_po"))
			doc.ug_airtel_site = found.get("site")  # 2026-12-28: none found - the challan fields are still kept
			if found and not doc.get("ug_airtel_node"):
				doc.ug_airtel_node = found.get("node_id")  # 2026-12-28: the site's node
			if not found and doc.get("ug_cwip_id"):
				frappe.msgprint(_("No UG Site has CWIP ID {0}: the inward is saved without a node. Enter the CWIP ID on the site, "
				                  "or pick the site in Node's Site.").format(frappe.bold(doc.ug_cwip_id)), indicator="orange", alert=True)
		if not doc.get("ug_locator"):
			wh = doc.to_warehouse or next((r.t_warehouse for r in doc.items if r.t_warehouse), None)
			site_vlc = frappe.db.get_value("UG Site", doc.ug_airtel_site, "vlc_code") if doc.get("ug_airtel_site") else None
			doc.ug_locator = site_vlc or (frappe.db.get_value("Warehouse", wh, "ug_vlc") if wh else None)


def stock_entry_before_submit(doc, method=None):
	"""Outward to a site gets the next D.C. No."""
	if doc.purpose != "Material Transfer" or doc.get("ug_dc_no") or doc.get("ug_site_cable") or doc.flags.ug_migration:
		return
	from underground.erp_stock import site_of_warehouse

	sites = site_of_warehouse()
	if any(sites.get(r.t_warehouse) and not sites.get(r.s_warehouse) for r in doc.items):
		doc.ug_dc_no = str(next_dc_no())


def next_dc_no():
	last = frappe.db.sql("""select max(cast(ug_dc_no as unsigned)) from `tabStock Entry`
		where ifnull(ug_dc_no, '') != '' and ug_dc_no regexp '^[0-9]+$'""")[0][0]
	start = cint(frappe.db.get_single_value("UG Settings", "ug_dc_start")) or DC_START
	return max(cint(last) + 1, start)


def dc_rows(doc):
	"""For the print: cable rows (drum / readings) and other material rows."""
	groups = dict(frappe.get_all("UG Material Item", fields=["name", "item_group"], as_list=True))
	cable, other = [], []
	for r in doc.items:
		if groups.get(r.item_code) == "Cable" or r.get("ug_cable_id") or r.get("ug_end_reading"):
			cable.append(r)
		else:
			other.append(r)
	return {"cable": cable, "other": other}


# ------------------------------------------------------------ opening stock
# 2026-11-28: + "Item Code" / "Material Code" (Airtel code, matched on UG Material Item.material_code)
OPENING_HEADERS = {"warehouse": ("warehouse", "location", "store"), "item": ("item", "material", "item description", "description"),
                   "code": ("item code", "material code", "airtel item code", "airtel code"),
                   "qty": ("qty", "quantity", "balance", "stock"), "cable_id": ("drum", "drum id", "cable id", "drum / cable id", "fiber id"),
                   "vlc": ("vlc", "locator", "airtel locator")}


def read_table(file_url):
	"""Rows of the first sheet of a CSV / Excel file as lists."""
	content, name = file_content(file_url)
	name = (name or "").lower()
	if name.endswith(".csv"):
		from frappe.utils.csvutils import read_csv_content

		return read_csv_content(content)
	if name.endswith((".xlsx", ".xlsm")):
		return sheets(content)[0][1]
	frappe.throw(_("Upload a CSV or Excel (.xlsx) file."))


def sheets(content):
	from openpyxl import load_workbook

	wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
	return [(ws.title, [list(r) for r in ws.iter_rows(values_only=True)]) for ws in wb.worksheets]


def header_map(row, wanted):
	cells = [str(c or "").strip().lower() for c in row]
	out = {}
	for key, names in wanted.items():
		for i, c in enumerate(cells):
			if c in names:
				out[key] = i
				break
	return out


@frappe.whitelist()
def import_opening(file_url, posting_date=None, submit=1):
	"""Opening stock from a CSV / Excel (Warehouse, Item, Qty, Drum / Cable ID, VLC): one Material Receipt
	marked Opening per warehouse (store warehouses made when missing, under "UG Stores")."""
	frappe.has_permission("Stock Entry", "create", throw=True)
	from underground.erp_stock import company, stock_enabled

	if not stock_enabled():
		frappe.throw(_("Switch on UG Settings → Use ERPNext Stock first."))
	rows = read_table(file_url)
	# 2026-11-28: the item may come as an Airtel item code column instead of a name
	at = next((i for i, r in enumerate(rows[:15]) if {"warehouse", "qty"} <= set(header_map(r, OPENING_HEADERS))
	           and {"item", "code"} & set(header_map(r, OPENING_HEADERS))), None)
	if at is None:
		frappe.throw(_("The file needs the columns Warehouse, Item and Qty (Drum / Cable ID and VLC are optional)."))
	cols = header_map(rows[at], OPENING_HEADERS)
	get = lambda r, k: r[cols[k]] if k in cols and cols[k] < len(r) else None  # noqa: E731
	codes = items_by_code()
	by_wh, problems = {}, []
	for n, r in enumerate(rows[at + 1:], at + 2):
		wh, item, qty = str(get(r, "warehouse") or "").strip(), str(get(r, "item") or "").strip(), flt(get(r, "qty"))
		code = str(get(r, "code") or "").strip().upper()  # 2026-11-28
		item = item or code
		if not wh and not item:
			continue
		name = (codes.get(code) or {}).get("name") if code else None
		name = name or (item if frappe.db.exists("UG Material Item", item) else (codes.get(item.upper()) or {}).get("name")
		                or item_by_description(item))
		if not wh or not name or qty <= 0:
			problems.append(_("Row {0}: {1}").format(n, _("item {0} not found").format(item) if not name else _("warehouse / qty missing")))
			continue
		by_wh.setdefault((wh, str(get(r, "vlc") or "").strip() or None), []).append((name, qty, str(get(r, "cable_id") or "").strip()))
	made = []
	# 2026-11-28: opening goes only into the client's own stores (Pune Warje, Raigad); no new warehouse is made
	from underground.erp_stock import known_store, store_list

	allowed = ", ".join(w.warehouse_name or w.name for w in store_list())
	for (wh, vlc), lines in by_wh.items():
		target = known_store(wh)
		if not target:
			problems.append(_("{0}: not one of our stores ({1}) - {2} row(s) skipped").format(wh, allowed, len(lines)))
			continue
		if vlc and not frappe.db.get_value("Warehouse", target, "ug_vlc"):
			frappe.db.set_value("Warehouse", target, "ug_vlc", vlc)
		se = frappe.get_doc({
			"doctype": "Stock Entry", "stock_entry_type": "Material Receipt", "purpose": "Material Receipt", "company": company(),
			"ug_purpose": "Opening", "ug_source_party": "Opening Stock", "ug_po_challan_verified": 1, "ug_quantity_checked": 1,
			"ug_inward_status": "Received", "posting_date": posting_date or nowdate(), "set_posting_time": 1,
			"to_warehouse": target, "remarks": _("Opening stock imported from {0}").format(file_url),
			"items": [{"item_code": i, "qty": q, "t_warehouse": target, "ug_cable_id": c or None, "allow_zero_valuation_rate": 1}
			          for i, q, c in lines],
		})
		se.insert()
		if cint(submit):
			se.submit()
		made.append({"name": se.name, "warehouse": target, "rows": len(lines)})
	return {"made": made, "problems": problems}


# ------------------------------------------------------------ Airtel material dump
DUMP_HEADERS = {"item_code": ("item code",), "description": ("description",), "transaction_type": ("transaction type",),
                "date": ("date",), "sub_inventory": ("sub-inventory",), "locator": ("stock locator",),
                "to_sub_inventory": ("to sub-inventory",), "to_locator": ("to locator",), "issue": ("issue",),
                "receipt": ("receipt",), "po_number": ("po number",), "receipt_number": ("receipt number",),
                "invoice_number": ("invoice number",), "dc_number": ("dc number",), "mrr_number": ("mrr number",),
                "lorry_number": ("lorry number",)}


# 2026-11-28: what each dump row is, from Airtel's sub-inventories (names in UG Settings): into our contractor
# locator from Airtel stores = receipt, from another contractor locator = transfer in; out to CWIP-CL = consumption
# (capitalised on the job), to stores = return to Airtel, to another contractor locator = transfer out.
MOVEMENTS = ("Receipt from Airtel", "Transfer In (other locator)", "Consumption (CWIP-CL)", "Transfer Out (other locator)",
             "Return to Airtel Store", "Other")


def dump_settings():
	get = lambda f: frappe.db.get_single_value("UG Settings", f) if frappe.get_meta("UG Settings").has_field(f) else None  # noqa: E731
	stores = {x.strip().upper() for x in re.split(r"[\n,]+", get("ug_airtel_store_subinv") or "STORES\nSTORE1") if x.strip()}
	return frappe._dict(stores=stores, cwip=(get("ug_airtel_cwip_subinv") or "CWIP-CL").strip().upper(),
	                    contractor=(get("ug_airtel_contractor_subinv") or "CONTRACTOR").strip().upper())


def classify_movement(receipt, issue, to_sub_inventory, cfg=None):
	cfg = cfg or dump_settings()
	to = (to_sub_inventory or "").strip().upper()
	if flt(receipt) and not flt(issue):
		if to == cfg.cwip:
			return "Consumption (CWIP-CL)"  # a consumption taken back (shows as a negative consumption)
		return "Transfer In (other locator)" if to == cfg.contractor else "Receipt from Airtel"
	if flt(issue):
		if to == cfg.cwip:
			return "Consumption (CWIP-CL)"
		if to in cfg.stores:
			return "Return to Airtel Store"
		if to == cfg.contractor:
			return "Transfer Out (other locator)"
	return "Other"


def find_dump(content):
	for title, rows in sheets(content):
		for i, r in enumerate(rows[:10]):
			cols = header_map(r, DUMP_HEADERS)
			if {"item_code", "transaction_type", "locator", "receipt"} <= set(cols):
				return title, rows[i + 1:], cols
	frappe.throw(_("No sheet with the Airtel dump columns (Item Code, Transaction Type, Stock Locator, Receipt, Issue)."))


@frappe.whitelist()
def import_airtel_dump(file_url):
	"""Airtel's material dump (Excel) into UG Airtel Material Txn; rows already imported are skipped."""
	frappe.has_permission("UG Airtel Material Txn", "create", throw=True)
	import hashlib

	content, name = file_content(file_url)
	title, rows, cols = find_dump(content)
	get = lambda r, k: r[cols[k]] if k in cols and cols[k] < len(r) else None  # noqa: E731
	codes = items_by_code()
	sites = site_by_locator()
	cfg = dump_settings()  # 2026-11-28
	added = skipped = unknown = 0
	seen = {}  # 2026-11-28: identical rows in one file are separate transactions (n-th copy gets its own key)
	for r in rows:
		code = str(get(r, "item_code") or "").strip().upper()
		date = get(r, "date")
		if not code or not date:
			continue
		try:
			date = getdate(date)
		except Exception:
			continue
		values = [str(get(r, k) or "").strip() for k in DUMP_HEADERS]
		base = "|".join(values)
		seen[base] = seen.get(base, 0) + 1
		key = hashlib.sha1((base + (f"#{seen[base]}" if seen[base] > 1 else "")).encode()).hexdigest()
		if frappe.db.exists("UG Airtel Material Txn", {"row_key": key}):
			skipped += 1
			continue
		m = codes.get(code)
		unknown += 0 if m else 1
		# 2026-11-28: Airtel writes issues as negative numbers (-12): use the size, so issues are taken off receipts
		receipt, issue = abs(flt(get(r, "receipt"))), abs(flt(get(r, "issue")))
		net = to_item_qty(receipt - issue, None, m.uom if m else None, m.item_group if m else None)
		# 2026-11-28: receipt / issue in our unit too (km -> m), and what kind of movement the row is (M2)
		conv = lambda q: flt(to_item_qty(q, None, m.uom if m else None, m.item_group if m else None), 3)  # noqa: E731
		movement = classify_movement(receipt, issue, get(r, "to_sub_inventory"), cfg)
		loc = str(get(r, "locator") or "").strip()
		frappe.get_doc({
			"doctype": "UG Airtel Material Txn", "txn_date": date, "airtel_item_code": code,
			"description": str(get(r, "description") or "").strip(), "item": m.name if m else None,
			"transaction_type": str(get(r, "transaction_type") or "").strip(), "sub_inventory": get(r, "sub_inventory"),
			"locator": loc, "locator_key": locator_key(loc), "to_sub_inventory": get(r, "to_sub_inventory"),
			"to_locator": get(r, "to_locator"), "ug_site": sites.get(locator_key(loc)), "receipt_qty": receipt,
			"issue_qty": issue, "qty": flt(net, 3), "uom": m.uom if m else None,
			"movement": movement, "receipt_converted": conv(receipt), "issue_converted": conv(issue),
			**{k: str(get(r, k) or "").strip() or None for k in ("po_number", "receipt_number", "invoice_number", "dc_number",
			                                                     "mrr_number", "lorry_number")},
			"row_key": key, "import_file": name,
		}).insert(ignore_permissions=True)
		added += 1
	return {"sheet": title, "added": added, "skipped": skipped, "unknown_items": unknown}
