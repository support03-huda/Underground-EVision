# Last edited: 2026-12-30  (Survey Team makes Material Requests (PM checks them first); auto Material Request from the VLC Warehouse Location; 2026-12-29: auto Material Request from the site's Route Spec - duct x ducts, the spec's cable, chambers; 2026-12-28: Contractor / Team hidden; Outward Received By = the site's Project Manager, filled by the system; Outward Material Approved By always by the system: the linked request's approver, else the site's latest approved request, else the material person making it; Stock Entry Used For hidden on Inward / Outward - shown on an Issue and on a Return to Store; 2026-12-26: boot: slab colours; highlight colour, the Execution slabs; LA Final Amount colour; 2026-12-24: Cable Laid table removed from the site - no cable issues posted from it; 2026-12-21: no system draft Material Request once the PM has made one by hand; Material Approved By on a transfer filled from the approver of its Material Request; boot: E-Invoice Document Type for the invoice form; 2026-12-19: one open Material Request per site - the system's draft is replaced by a hand-made one, dropped when no longer needed, the site's button opens the open draft; ug_site_material_from - forms with the Go to Site Material Tab button (UG Settings); Party Type lookup for the Accounts Receivable filters; default_store: Stock Settings or Company default warehouse (ERPNext 16.63); 2026-12-15: Stock Settings readable by the material roles - Outward permission fix; 2026-12-11: boot: Dashboard look / site form switch; print-after list sent to the forms; every Warehouse dropdown lists only the stores; extra warehouses removed; 2026-12-10: warehouse lists show only the stores; site warehouse set by the system; Return to Store; store stock for Material Request rows)
# Copyright (c) 2026, huda and contributors
"""2026-11-23: ERPNext Stock for the UG material (phase 2).

ERPNext's own stock documents replace the app's GRN / Outward / Stock Entry / Material Request:

	Inward (from Airtel / another link)   Stock Entry - Material Receipt  (into a store warehouse)
	Outward (challan to a site)           Stock Entry - Material Transfer (store -> the site's warehouse)
	Return from a site                    Stock Entry - Material Transfer (site -> store)
	Consumption / damage at a site        Stock Entry - Material Issue    (from the site's warehouse)
	Cable laid (UG Site, meter readings)  Stock Entry - Material Issue, made by itself from each row
	Material Request                      ERPNext Material Request (Material Transfer to the site's warehouse)

Every UG Site gets its own warehouse under "UG Sites" (material lying with the team at that site). Store
warehouses (Airtel locators / godowns) sit under "UG Stores" and carry their VLC. UG Material Item stays the
material master (reco column, wastage norm, minimum stock) and keeps an ERPNext Item of the same code.

underground.inventory.movements() reads ERPNext's Stock Ledger once this is on, so the Inventory page, the
Airtel Material Reco, the material reports and alerts work from ERPNext's stock.

One-time switch-over (after underground.erp.setup_erpnext):

	bench --site ug.local execute underground.erp_stock.setup_stock
"""

import re

import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, getdate, nowdate

STORE_GROUP = "UG Stores"
SITE_GROUP = "UG Sites"
ITEM_GROUP = "UG Material"
LEGACY_DOCTYPES = ("UG GRN", "UG Material Dispatch", "UG Stock Entry", "UG Material Order", "UG Material Request")

# 2026-11-23: Inward / Outward fields show as soon as the Stock Entry Type is picked (purpose is fetched later)
CUSTOM_FIELDS = {
	"UG Settings": [
		{"fieldname": "erp_stock_enabled", "fieldtype": "Check", "label": "Use ERPNext Stock", "insert_after": "erp_enabled"},
	],
	"UG Site": [
		{"fieldname": "erp_warehouse", "fieldtype": "Link", "options": "Warehouse", "label": "Site Warehouse (ERPNext)",
		 "read_only": 1, "no_copy": 1, "insert_after": "erp_project"},
	],
	"UG Site Cable": [
		{"fieldname": "erp_stock_entry", "fieldtype": "Link", "options": "Stock Entry", "label": "Stock Entry",
		 "read_only": 1, "no_copy": 1, "insert_after": "remarks"},
	],
	"Warehouse": [
		{"fieldname": "ug_vlc", "fieldtype": "Data", "label": "Linked VLC (Airtel Locator)", "insert_after": "warehouse_name"},
		{"fieldname": "ug_zone", "fieldtype": "Link", "options": "UG Zone", "label": "Zone / Area", "insert_after": "ug_vlc"},
		{"fieldname": "ug_site", "fieldtype": "Link", "options": "UG Site", "label": "UG Site", "read_only": 1,
		 "insert_after": "ug_zone"},
	],
	"Stock Entry": [
		{"fieldname": "ug_site", "fieldtype": "Link", "options": "UG Site", "label": "Site ID", "insert_after": "stock_entry_type",
		 "in_standard_filter": 1},
		{"fieldname": "ug_purpose", "fieldtype": "Select", "label": "Used For",
		 "options": "\nConsumption\nDamage / Scrap\nOpening\nReturn to Store", "insert_after": "ug_site",
		 # 2026-12-28: user - "remove Used For in Material Outward and Inward": shown on a Material Issue, and on a transfer only
		 # when it is a Return to Store (set by the site's button); the value set by the code stays on hidden forms
		 "depends_on": "eval:(doc.purpose || doc.stock_entry_type) == 'Material Issue' || doc.ug_purpose == 'Return to Store'"},
		{"fieldname": "sec_ug_challan", "fieldtype": "Section Break", "label": "Challan", "insert_after": "posting_time",
		 "collapsible": 0},
		{"fieldname": "ug_source_party", "fieldtype": "Data", "label": "Supplier / Source Party", "insert_after": "sec_ug_challan",
		 "depends_on": "eval:doc.purpose=='Material Receipt' || doc.stock_entry_type=='Material Receipt'"},
		{"fieldname": "ug_challan_no", "fieldtype": "Data", "label": "Invoice / Challan No", "insert_after": "ug_source_party"},
		{"fieldname": "ug_move_order_no", "fieldtype": "Data", "label": "Airtel Move Order No", "insert_after": "ug_challan_no",
		 "depends_on": "eval:doc.purpose=='Material Receipt' || doc.stock_entry_type=='Material Receipt'"},
		{"fieldname": "ug_challan_copy", "fieldtype": "Attach", "label": "Invoice / Challan Copy", "insert_after": "ug_move_order_no"},
		{"fieldname": "cb_ug_challan", "fieldtype": "Column Break", "insert_after": "ug_challan_copy"},
		{"fieldname": "ug_po_challan_verified", "fieldtype": "Check", "label": "PO / Challan Verified", "insert_after": "cb_ug_challan",
		 "depends_on": "eval:doc.purpose=='Material Receipt' || doc.stock_entry_type=='Material Receipt'"},
		{"fieldname": "ug_quantity_checked", "fieldtype": "Check", "label": "Physical Quantity Checked",
		 "insert_after": "ug_po_challan_verified", "depends_on": "eval:doc.purpose=='Material Receipt' || doc.stock_entry_type=='Material Receipt'"},
		{"fieldname": "ug_team", "fieldtype": "Link", "options": "UG Vendor", "label": "Contractor / Team", "insert_after": "ug_quantity_checked",
		 "hidden": 1},  # 2026-12-28: user - "hide contractor fields" (the PM receives the material) - kept, hidden
		# 2026-11-24: vehicle no on the Inward too (Airtel's challan has it)
		{"fieldname": "ug_vehicle_no", "fieldtype": "Data", "label": "Vehicle No", "insert_after": "ug_team", "depends_on": ""},
		{"fieldname": "ug_received_by", "fieldtype": "Data", "label": "Received By", "insert_after": "ug_vehicle_no",
		 # 2026-12-28: user - "the PM requests the material and only he receives it": on an Outward to a site filled by the
		 # system (material_receiver) and read-only; typed on an Inward and on a Return to Store
		 "read_only_depends_on": "eval:doc.purpose=='Material Transfer' && doc.ug_purpose!='Return to Store'"},
		{"fieldname": "ug_site_cable", "fieldtype": "Data", "label": "Cable Laid Row", "read_only": 1, "hidden": 1, "no_copy": 1,
		 "insert_after": "ug_received_by"},
		{"fieldname": "ug_legacy", "fieldtype": "Data", "label": "Moved From", "read_only": 1, "hidden": 1, "no_copy": 1,
		 "insert_after": "ug_site_cable"},
	],
	"Stock Entry Detail": [
		{"fieldname": "ug_cable_id", "fieldtype": "Small Text", "label": "Drum / Fiber IDs", "insert_after": "item_code"},
		{"fieldname": "ug_start_reading", "fieldtype": "Float", "label": "Fiber Start Reading (m)", "insert_after": "ug_cable_id"},
		{"fieldname": "ug_end_reading", "fieldtype": "Float", "label": "Fiber End Reading (m)", "insert_after": "ug_start_reading"},
	],
	"Material Request": [
		{"fieldname": "ug_site", "fieldtype": "Link", "options": "UG Site", "label": "Site ID", "insert_after": "material_request_type",
		 "in_standard_filter": 1},
		{"fieldname": "ug_auto_created", "fieldtype": "Check", "label": "Made by the System", "read_only": 1, "insert_after": "ug_site"},
	],
}


# ------------------------------------------------------------ switches
def stock_enabled():
	"""ERPNext Stock is the material ledger (UG Settings → Use ERPNext Stock)."""
	if frappe.local.flags.get("ug_erp_stock") is None:
		on = False
		if "erpnext" in frappe.get_installed_apps() and frappe.get_meta("UG Settings").has_field("erp_stock_enabled"):
			on = bool(cint(frappe.db.get_single_value("UG Settings", "erp_stock_enabled")))
		frappe.local.flags.ug_erp_stock = on
	return frappe.local.flags.ug_erp_stock


def company():
	return frappe.db.get_single_value("UG Settings", "erp_company") or frappe.defaults.get_global_default("company")


def boot_session(bootinfo):
	"""hooks boot_session: the forms know whether material runs on ERPNext Stock."""
	bootinfo.ug_erp_stock = 1 if stock_enabled() else 0
	# 2026-12-10: the stores (Pune Warje, Raigad) - the only warehouses the stock forms offer
	bootinfo.ug_stores = [w.name for w in store_list()] if stock_enabled() else []
	# 2026-11-28: the "Who Can Do What" role lists, so the forms show only the buttons the user may use
	from underground.utils import role_settings

	bootinfo.ug_roles = role_settings()
	# 2026-12-21: UG Settings -> E-Invoice Document Type - attaching this Documents row saves the invoice to read the IRN
	from underground.utils import get_setting

	bootinfo.ug_einvoice_document_type = get_setting("einvoice_document_type")
	bootinfo.ug_final_amount_colour = get_setting("final_amount_colour")  # 2026-12-26: highlight (LA Final Amount, Execution slabs)
	from underground.vendor_billing import EXECUTION

	bootinfo.ug_execution_slabs = [name for name, field, default in EXECUTION]  # 2026-12-26: the parts of the Execution slab
	from underground.vendor_billing import slab_colours

	bootinfo.ug_slab_colours = slab_colours()  # 2026-12-26: {slab: colour} - each payment part its own colour
	# 2026-12-21: UG Settings -> PO File Types - the PO upload window offers only these (underground.js ug_po_upload)
	from underground.utils import file_types

	bootinfo.ug_po_file_types = file_types("po_file_types")
	# 2026-12-11: UG Settings -> Open Print View After Save / Submit (underground.js)
	bootinfo.ug_print_after = frappe.get_all("UG DocType Item", filters={"parent": "UG Settings", "parenttype": "UG Settings",
	                                                                  "parentfield": "print_after_doctypes"}, pluck="doc_type")
	# 2026-12-19: UG Settings -> Go to Site Material Tab Button On (underground.js)
	bootinfo.ug_site_material_from = frappe.get_all("UG DocType Item", filters={"parent": "UG Settings", "parenttype": "UG Settings",
	                                                                          "parentfield": "site_material_doctypes"}, pluck="doc_type")
	# 2026-12-11: UG Settings -> Dashboard Look and the site form switch (underground.js / ug_site.js); nothing in code
	from underground.look import ui_settings

	bootinfo.ug_ui = ui_settings()


def block_legacy(doc, method=None):
	"""doc_events before_insert of the app's own material documents once ERPNext Stock is on."""
	if stock_enabled() and not frappe.flags.in_migrate and not frappe.flags.in_reset:
		frappe.throw(_("Material now runs on ERPNext Stock: use Stock Entry (Inward / Outward / Consumption) and "
		               "Material Request instead of {0}.").format(_(doc.doctype)), title=_("Use ERPNext Stock"))


# ------------------------------------------------------------ masters
def ensure_uom(uom):
	uom = (uom or "Nos").strip()
	if not frappe.db.exists("UOM", uom):
		frappe.get_doc({"doctype": "UOM", "uom_name": uom, "must_be_whole_number": 0}).insert(ignore_permissions=True)
	return uom


def ensure_item_group(name, parent=None):
	if not frappe.db.exists("Item Group", name):
		root = "All Item Groups" if frappe.db.exists("Item Group", "All Item Groups") else frappe.db.get_value(
			"Item Group", {"is_group": 1, "parent_item_group": ["is", "not set"]}, "name")
		frappe.get_doc({"doctype": "Item Group", "item_group_name": name, "is_group": 1 if not parent else 0,
		                "parent_item_group": parent or root}).insert(ignore_permissions=True)
	return name


def sync_item(doc, method=None):
	"""doc_events UG Material Item on_update: the ERPNext Item of the same code."""
	if "erpnext" not in frappe.get_installed_apps() or not frappe.db.exists("DocType", "Item"):
		return
	ensure_item_group(ITEM_GROUP)
	group = ensure_item_group(doc.item_group, ITEM_GROUP) if doc.get("item_group") else ITEM_GROUP
	values = {"item_name": (doc.get("item_name") or doc.name)[:140], "item_group": group,
	          "description": doc.get("description") or doc.get("item_name") or doc.name,
	          "valuation_rate": flt(doc.get("rate")), "disabled": cint(doc.get("disabled"))}
	if frappe.db.exists("Item", doc.name):
		item = frappe.get_doc("Item", doc.name)
		item.update(values)
		if not frappe.db.exists("Stock Ledger Entry", {"item_code": doc.name}):
			item.stock_uom = ensure_uom(doc.get("uom"))
	else:
		item = frappe.get_doc({"doctype": "Item", "item_code": doc.name, "stock_uom": ensure_uom(doc.get("uom")),
		                       "is_stock_item": 1, "include_item_in_manufacturing": 0, **values})
	# 2026-11-23: India Compliance needs an HSN code on every item: by the material's group
	if item.meta.has_field("gst_hsn_code") and not item.get("gst_hsn_code"):
		item.gst_hsn_code = ensure_hsn(HSN_BY_GROUP.get(doc.get("item_group"), DEFAULT_HSN))
	item.flags.ignore_permissions = True
	item.save()


# 2026-11-23: HSN codes of the UG materials (8 digits, valid for any "minimum HSN digits" setting)
HSN_BY_GROUP = {
	"Cable": ("85447010", "Optical fibre cables"),
	"Duct": ("39172190", "HDPE ducts / tubes of polymers of ethylene"),
	"FDMS": ("85369090", "Fibre distribution / management boxes"),
	"Closure": ("85369090", "Fibre joint closures"),
}
DEFAULT_HSN = ("39269099", "Other articles of plastics (end plugs, simplex, couplers)")


def ensure_hsn(code_description):
	code, description = code_description
	if frappe.db.exists("DocType", "GST HSN Code") and not frappe.db.exists("GST HSN Code", code):
		frappe.get_doc({"doctype": "GST HSN Code", "hsn_code": code, "description": description}).insert(ignore_permissions=True)
	return code


def ensure_group_warehouse(name):
	comp = company()
	abbr = frappe.db.get_value("Company", comp, "abbr")
	full = f"{name} - {abbr}"
	if not frappe.db.exists("Warehouse", full):
		root = frappe.db.get_value("Warehouse", f"All Warehouses - {abbr}", "name") or frappe.db.get_value(
			"Warehouse", {"company": comp, "is_group": 1, "parent_warehouse": ["is", "not set"]}, "name")
		frappe.get_doc({"doctype": "Warehouse", "warehouse_name": name, "company": comp, "is_group": 1,
		                "parent_warehouse": root}).insert(ignore_permissions=True)
	return full


def store_warehouse(name, vlc=None, zone=None):
	"""The ERPNext store warehouse for an old UG Warehouse name (made when missing)."""
	comp = company()
	abbr = frappe.db.get_value("Company", comp, "abbr")
	if frappe.db.exists("Warehouse", name):
		return name
	full = f"{name} - {abbr}"
	if not frappe.db.exists("Warehouse", full):
		frappe.get_doc({"doctype": "Warehouse", "warehouse_name": name, "company": comp, "is_group": 0,
		                "parent_warehouse": ensure_group_warehouse(STORE_GROUP), "ug_vlc": vlc, "ug_zone": zone}).insert(
			ignore_permissions=True)
	return full


def store_list():
	"""2026-11-28: the stores the client really has = enabled warehouses under the UG Stores group (today Pune Warje
	and Raigad). New stores are added in ERPNext (Warehouse), never made by an import."""
	comp = company()
	abbr = frappe.db.get_value("Company", comp, "abbr")
	return frappe.get_all("Warehouse", filters={"parent_warehouse": f"{STORE_GROUP} - {abbr}", "is_group": 0, "disabled": 0,
	                                            "company": comp}, fields=["name", "warehouse_name"], order_by="name")


@frappe.whitelist()
def warehouse_query(doctype, txt, searchfield, start, page_len, filters=None):
	"""2026-12-11: user's ask - only the stores (Pune Warje, Raigad: enabled warehouses under the UG Stores group) in any
	Warehouse dropdown (hooks standard_queries). A site's own place stays internal: set by the system from the Site ID,
	never picked by hand."""
	comp = company()
	abbr = frappe.db.get_value("Company", comp, "abbr")
	return frappe.db.sql("""select name, warehouse_name from `tabWarehouse`
		where parent_warehouse = %(group)s and is_group = 0 and disabled = 0
		and (name like %(txt)s or warehouse_name like %(txt)s)
		order by name limit %(start)s, %(page_len)s""",
		{"group": f"{STORE_GROUP} - {abbr}", "txt": f"%{txt or ''}%", "start": int(start or 0), "page_len": int(page_len or 20)})


def remove_extra_warehouses():
	"""2026-12-11: user's ask - no warehouse but the two stores. ERPNext's default warehouses (Stores, Finished Goods,
	Goods In Transit, Work In Progress) and the places of deleted test sites go: links to them are cleared, their
	cancelled ledger rows and empty bins removed. One still holding live stock is only disabled. The stores, the
	group headers, the places of existing sites and Project Managers' places stay (internal, never in a dropdown)."""
	keep = {w.name for w in store_list()}
	sites = set(frappe.get_all("UG Site", pluck="name"))
	links = frappe.db.sql("""select parent, fieldname from `tabDocField` where fieldtype = 'Link' and options = 'Warehouse'
		union select dt, fieldname from `tabCustom Field` where fieldtype = 'Link' and options = 'Warehouse'""")
	skip = {"Stock Ledger Entry", "Bin", "GL Entry", "Warehouse"}
	out = {"deleted": [], "disabled": []}
	for w in frappe.get_all("Warehouse", filters={"is_group": 0}, fields=["name", "ug_site", "ug_project_manager", "disabled"]):
		if w.name in keep or (w.ug_site and w.ug_site in sites) or w.ug_project_manager:
			continue
		if frappe.db.exists("Stock Ledger Entry", {"warehouse": w.name, "is_cancelled": 0}):
			if not w.disabled:
				frappe.db.set_value("Warehouse", w.name, "disabled", 1)
				out["disabled"].append(w.name)
			continue
		try:
			frappe.db.savepoint("ug_wh")
			frappe.db.delete("Stock Ledger Entry", {"warehouse": w.name, "is_cancelled": 1})
			frappe.db.delete("Bin", {"warehouse": w.name})
			for doctype, field in links:
				if doctype in skip or not frappe.db.exists("DocType", doctype):
					continue
				if frappe.get_meta(doctype).issingle:
					frappe.db.sql("update `tabSingles` set value = null where doctype = %s and field = %s and value = %s",
					              (doctype, field, w.name))
				elif frappe.db.has_column(doctype, field):
					frappe.db.sql(f"update `tab{doctype}` set `{field}` = null where `{field}` = %s", w.name)
			frappe.delete_doc("Warehouse", w.name, force=True, ignore_permissions=True)
			out["deleted"].append(w.name)
		except Exception:
			frappe.db.rollback(save_point="ug_wh")
			frappe.db.set_value("Warehouse", w.name, "disabled", 1)
			out["disabled"].append(w.name)
			frappe.log_error(title=f"UG: could not delete warehouse {w.name}")
	frappe.clear_cache()
	return out


def known_store(text):
	"""2026-11-28: the store for a name written in a file ("Pune Warje", "Raigad", "Raigad Store - R"), or None."""
	key = re.sub(r"[^a-z0-9]", "", (text or "").lower())
	if not key:
		return None
	stores = store_list()
	for w in stores:
		if key in (re.sub(r"[^a-z0-9]", "", w.name.lower()), re.sub(r"[^a-z0-9]", "", (w.warehouse_name or "").lower())):
			return w.name
	hits = [w.name for w in stores if key in re.sub(r"[^a-z0-9]", "", w.name.lower())
	        or re.sub(r"[^a-z0-9]", "", (w.warehouse_name or "").lower()) in key]
	return hits[0] if len(hits) == 1 else None


def site_warehouse(site):
	"""The site's own warehouse (material with the team at that site), made once."""
	if isinstance(site, str):
		site = frappe.get_doc("UG Site", site)
	if site.get("erp_warehouse") and frappe.db.exists("Warehouse", site.erp_warehouse):
		return site.erp_warehouse
	found = frappe.db.get_value("Warehouse", {"ug_site": site.name, "company": company()}, "name")
	if not found:
		wh = frappe.get_doc({"doctype": "Warehouse", "warehouse_name": site.name, "company": company(), "is_group": 0,
		                     "parent_warehouse": ensure_group_warehouse(SITE_GROUP), "ug_site": site.name,
		                     "ug_zone": site.get("zone")})
		wh.insert(ignore_permissions=True)
		found = wh.name
	frappe.db.set_value("UG Site", site.name, "erp_warehouse", found, update_modified=False)
	site.erp_warehouse = found
	return found


def site_of_warehouse():
	"""{warehouse: UG Site} for the site warehouses."""
	if frappe.local.flags.get("ug_site_wh") is None:
		frappe.local.flags.ug_site_wh = dict(frappe.get_all("Warehouse", filters={"ug_site": ["is", "set"]},
		                                                    fields=["name", "ug_site"], as_list=True))
	return frappe.local.flags.ug_site_wh


def warehouse_info(name):
	"""(vlc, zone) of a store warehouse: ERPNext Warehouse, else an old UG Warehouse."""
	if not name:
		return None, None
	if frappe.db.exists("DocType", "Warehouse") and frappe.get_meta("Warehouse").has_field("ug_vlc") \
			and frappe.db.exists("Warehouse", name):
		return frappe.db.get_value("Warehouse", name, ["ug_vlc", "ug_zone"])
	if frappe.db.exists("UG Warehouse", name):
		return frappe.db.get_value("UG Warehouse", name, ["vlc", "zone"])
	return None, None


# ------------------------------------------------------------ ledger -> movements
def erp_movements(to_date=None, exclude=None):
	"""Stock Ledger Entries of the UG materials as underground.inventory movements: a site warehouse is the
	site (ug_site set, warehouse None), a store warehouse is a warehouse."""
	items = frappe.get_all("UG Material Item", pluck="name")
	if not items:
		return []
	ex_type, ex_name = exclude or (None, None)
	sites = site_of_warehouse()
	conditions = "sle.is_cancelled = 0 and sle.company = %(company)s and sle.item_code in %(items)s"
	if to_date:
		conditions += " and sle.posting_date <= %(to_date)s"
	rows = []
	for r in frappe.db.sql(
		f"""select sle.posting_date, sle.voucher_type, sle.voucher_no, sle.item_code, sle.warehouse, sle.actual_qty,
			se.purpose, se.ug_purpose, se.ug_site_cable, sed.s_warehouse, sed.t_warehouse, sed.ug_cable_id,
			sr.purpose as reco_purpose
		from `tabStock Ledger Entry` sle
		left join `tabStock Entry` se on sle.voucher_type = 'Stock Entry' and se.name = sle.voucher_no
		left join `tabStock Entry Detail` sed on sle.voucher_type = 'Stock Entry' and sed.name = sle.voucher_detail_no
		left join `tabStock Reconciliation` sr on sle.voucher_type = 'Stock Reconciliation' and sr.name = sle.voucher_no
		where {conditions}
		order by sle.posting_date, sle.posting_time, sle.creation""",
		{"company": company(), "items": items, "to_date": getdate(to_date) if to_date else None},
		as_dict=True,
	):
		if r.voucher_type == ex_type and r.voucher_no == ex_name:
			continue
		qty = flt(r.actual_qty)
		if not qty:
			continue
		site = sites.get(r.warehouse)
		other = None
		if r.voucher_type == "Stock Entry":
			if r.purpose == "Material Receipt":
				kind = "Opening" if r.ug_purpose == "Opening" else "Received"
			elif r.purpose == "Material Transfer":
				from_site, to_site = sites.get(r.s_warehouse), sites.get(r.t_warehouse)
				kind = "Dispatched" if to_site and not from_site else "Returned" if from_site and not to_site else "Transfer"
				other = r.t_warehouse if qty < 0 else r.s_warehouse
			elif r.purpose == "Material Issue":
				kind = "Damaged" if r.ug_purpose == "Damage / Scrap" or not site else "Consumed"
			else:
				kind = r.purpose
		elif r.voucher_type == "Stock Reconciliation":
			kind = "Opening" if r.reco_purpose == "Opening Stock" else "Adjustment"
		elif r.voucher_type == "Purchase Receipt":
			kind = "Received"
		else:
			kind = r.voucher_type
		rows.append(frappe._dict(
			date=getdate(r.posting_date), voucher_type=r.voucher_type, voucher_no=r.voucher_no, kind=kind, item=r.item_code,
			warehouse=None if site else r.warehouse, ug_site=site, cable_id=r.ug_cable_id, other_warehouse=other,
			from_cable=bool(r.ug_site_cable), qty_in=qty if qty > 0 else 0, qty_out=-qty if qty < 0 else 0,
		))
	return rows


# ------------------------------------------------------------ Stock Entry hooks
def stocked_item(group):
	"""2026-12-04: the UG Material Item of this group with the most stock in the stores (None if none in stock)."""
	items = frappe.get_all("UG Material Item", filters={"item_group": group}, pluck="name")
	stores = [w.name for w in store_list()]
	if not items or not stores:
		return None
	row = frappe.db.sql(
		"""select item_code, sum(actual_qty) qty from `tabBin` where item_code in %s and warehouse in %s
		group by item_code having qty > 0 order by qty desc limit 1""", (items, stores))
	return row[0][0] if row else None


def item_groups():
	return dict(frappe.get_all("UG Material Item", fields=["name", "item_group"], as_list=True))


def stock_entry_before_validate(doc, method=None):
	"""Site, project and zero valuation filled before ERPNext checks the entry."""
	if not stock_enabled():
		return
	sites = site_of_warehouse()
	if doc.get("ug_site") and doc.purpose in ("Material Transfer", "Material Issue"):
		wh = site_warehouse(doc.ug_site)
		for row in doc.items:
			# 2026-12-10: Return to Store - from the site's warehouse
			if doc.purpose == "Material Transfer" and doc.get("ug_purpose") == "Return to Store":
				row.s_warehouse = row.s_warehouse or wh
				continue
			if doc.purpose == "Material Transfer" and not row.t_warehouse and not sites.get(row.s_warehouse):
				row.t_warehouse = wh
			if doc.purpose == "Material Issue" and not row.s_warehouse:
				row.s_warehouse = wh
	found = {sites.get(w) for row in doc.items for w in (row.s_warehouse, row.t_warehouse) if sites.get(w)}
	if not doc.get("ug_site") and len(found) == 1:
		doc.ug_site = next(iter(found))
	project = frappe.db.get_value("UG Site", doc.ug_site, "erp_project") if doc.get("ug_site") else None
	if project and not doc.project:
		doc.project = project
	rates = dict(frappe.get_all("UG Material Item", fields=["name", "rate"], as_list=True))
	for row in doc.items:
		if project and not row.project:
			row.project = project
		if doc.purpose == "Material Receipt" and not flt(row.basic_rate):
			if flt(rates.get(row.item_code)):
				row.basic_rate = flt(rates.get(row.item_code))
			else:
				row.allow_zero_valuation_rate = 1
		# Airtel's material has no cost to us unless a rate is set on the material
		if doc.purpose != "Material Receipt" and not flt(rates.get(row.item_code)):
			row.allow_zero_valuation_rate = 1


def set_material_approver(doc):
	"""2026-12-21: user - "the name of who approved the material should come automatically in the material transfer".
	Material Approved By (empty) gets the full name of who approved its Material Request (material_approval)."""
	if doc.get("ug_approved_by") or doc.purpose != "Material Transfer":  # 2026-12-28: Outward only, kept once filled
		return
	requests = [r.material_request for r in doc.items if r.get("material_request")]
	doc.ug_approved_by = material_approver(doc.get("ug_site"), requests) or None  # 2026-12-28: one rule, form and save


@frappe.whitelist()
def material_approver(ug_site=None, requests=None):
	"""2026-12-28: user - "material approved by should be auto filled from the system: a requested material goes to the
	material person, so his details fill automatically". Full name(s) of who approved the Outward's material: the approver of
	its linked approved Material Request(s); else of the site's latest approved request; else the material person making it
	(a user of UG Settings -> Approve Material Request)."""
	if not frappe.get_meta("Material Request").has_field("ug_approved_by"):
		return None
	from underground.material_approval import APPROVED, APPROVE_KEY
	from underground.utils import roles_for

	requests = list(dict.fromkeys(frappe.parse_json(requests) or [] if isinstance(requests, str) else requests or []))
	approvers = [frappe.db.get_value("Material Request", {"name": mr, "ug_approval_status": APPROVED}, "ug_approved_by")
	             for mr in requests]  # 2026-12-21: only an approved request (the field also holds who rejected)
	if not any(approvers) and ug_site:  # 2026-12-28: no request linked on the rows - the site's latest approved one
		approvers = [frappe.db.get_value("Material Request", {"ug_site": ug_site, "ug_approval_status": APPROVED, "docstatus": 1},
		                                 "ug_approved_by", order_by="ug_approved_on desc")]
	if not any(approvers) and set(roles_for(APPROVE_KEY)) & set(frappe.get_roles()):
		approvers = [frappe.session.user]  # 2026-12-28: no approved request - the material person making the Outward
	names = list(dict.fromkeys(frappe.utils.get_fullname(u) for u in approvers if u))  # 2026-12-21: one name each
	return ", ".join(names) or None


def set_material_receiver(doc):
	"""2026-12-28: an Outward to a site: Received By (empty) = the site's Project Manager (material_receiver)."""
	if doc.get("ug_received_by") or doc.purpose != "Material Transfer" or doc.get("ug_purpose") == "Return to Store":
		return  # 2026-12-28: a Return to Store is received by the store - typed
	requests = [r.material_request for r in doc.items if r.get("material_request")]
	doc.ug_received_by = material_receiver(doc.get("ug_site"), requests) or None  # 2026-12-28: one rule, form and save


@frappe.whitelist()
def material_receiver(ug_site=None, requests=None):
	"""2026-12-28: user - "who requested the material is the PM; the material is received by the PM only, so his name should
	fill automatically". Name of the site's Project Manager (Employee); a site with no PM yet - who made its Material
	Request(s)."""
	requests = list(dict.fromkeys(frappe.parse_json(requests) or [] if isinstance(requests, str) else requests or []))
	pm = frappe.db.get_value("UG Site", ug_site, "project_manager") if ug_site else None  # 2026-12-28: Employee ID
	if pm:
		return frappe.db.get_value("Employee", pm, "employee_name") or pm  # 2026-12-28: his name, not the ID
	owners = [frappe.db.get_value("Material Request", mr, "owner") for mr in requests]  # 2026-12-28: who requested it
	names = list(dict.fromkeys(frappe.utils.get_fullname(u) for u in owners if u))  # 2026-12-28: one name each
	return ", ".join(names) or None


def stock_entry_validate(doc, method=None):
	if not stock_enabled() or doc.flags.ug_migration:
		return
	set_material_approver(doc)  # 2026-12-21
	set_material_receiver(doc)  # 2026-12-28: Received By = the site's PM
	sites = site_of_warehouse()
	groups = item_groups()
	# fibre cable used at a site is entered as meter readings on the site (Cable Laid), not here
	# 2026-11-24: wastage / damage of cable (e.g. booked at site close) may still be issued here
	if doc.purpose == "Material Issue" and not doc.get("ug_site_cable") and doc.get("ug_purpose") != "Damage / Scrap":
		for row in doc.items:
			if sites.get(row.s_warehouse) and groups.get(row.item_code) == "Cable":
				frappe.throw(_("Row {0}: fibre cable used at a site is entered on the site's Material tab → Cable Laid (drum and "
				               "meter readings); it is taken out of stock from there.").format(row.idx))
	# 2026-11-28: a transfer must move the material somewhere (Pune -> Pune moved nothing and the site never got it)
	if doc.purpose == "Material Transfer":
		for row in doc.items:
			if row.s_warehouse and row.s_warehouse == row.t_warehouse:
				frappe.throw(_("Row {0}: Source and Target Warehouse are both {1}. For an Outward to a site, pick the Site ID "
				               "(its warehouse becomes the target).").format(row.idx, row.s_warehouse))
	# material goes to a site only when the site may get material, and the site has its VLC
	if doc.purpose == "Material Transfer":
		from underground.underground.doctype.ug_material_request.ug_material_request import check_stage

		for site in {sites.get(row.t_warehouse) for row in doc.items if sites.get(row.t_warehouse)}:
			check_stage(site)
			if not frappe.db.get_value("UG Site", site, "vlc_code"):
				frappe.throw(_("Site {0} has no VLC Code yet: enter it on the site's VLC tab first.").format(site))


def stock_entry_before_submit(doc, method=None):
	if not stock_enabled() or doc.flags.ug_migration or doc.get("ug_site_cable"):
		return
	if doc.purpose == "Material Receipt":
		missing = [label for field, label in (("ug_po_challan_verified", _("PO / Challan Verified")),
		                                      ("ug_quantity_checked", _("Physical Quantity Checked"))) if not doc.get(field)]
		if missing:
			frappe.throw(_("Tick first: {0}.").format(", ".join(missing)))


def stock_entry_on_change(doc, method=None):
	"""on_submit / on_cancel: the sites' material totals follow."""
	if not stock_enabled():
		return
	sites = site_of_warehouse()
	# 2026-11-23: cable laid entered before its drum reached the site is posted as soon as an Outward brings it
	if method == "on_submit" and doc.purpose == "Material Transfer" and not doc.get("ug_site_cable"):
		for site in {sites.get(row.t_warehouse) for row in doc.items if sites.get(row.t_warehouse)}:
			site_doc = frappe.get_doc("UG Site", site)
			if site_doc.get("cable_logs"):  # 2026-12-24: Cable Laid removed - always empty now
				sync_cable_issues(site_doc)
	for site in {sites.get(w) for row in doc.items for w in (row.s_warehouse, row.t_warehouse) if sites.get(w)}:
		refresh_site(site)


def refresh_site(site):
	"""The site's material rollup (Material tab) written straight to the database."""
	if frappe.flags.ug_deleting_site == site or not frappe.db.exists("UG Site", site):  # 2026-11-27: site being deleted
		return
	doc = frappe.get_doc("UG Site", site)
	doc.set_material_rollup()
	table = doc.meta.get_field("site_materials").options
	frappe.db.delete(table, {"parent": site, "parenttype": "UG Site", "parentfield": "site_materials"})
	for i, row in enumerate(doc.site_materials, 1):
		row.idx, row.parent, row.parenttype, row.parentfield = i, site, "UG Site", "site_materials"
		row.name = None
		row.db_insert()
	frappe.db.set_value("UG Site", site, {f: doc.get(f) for f in ("material_dispatched", "material_received_qty",
	                                                               "material_consumed_qty", "material_balance_qty")},
	                    update_modified=False)


# ------------------------------------------------------------ cable laid -> Material Issue
def site_on_update(doc, method=None):
	"""doc_events UG Site on_update: the site's warehouse, and each Cable Laid row as a Material Issue."""
	if not stock_enabled() or doc.flags.ug_cable_sync:
		return
	if doc.get("vlc_code") or doc.get("cable_logs"):  # 2026-12-24: Cable Laid removed
		site_warehouse(doc)
	sync_cable_issues(doc)


def sync_cable_issues(site):
	from underground.inventory import KM_UOMS

	uoms = dict(frappe.get_all("UG Material Item", fields=["name", "uom"], as_list=True))
	posted = {r.ug_site_cable: r for r in frappe.get_all(
		"Stock Entry", filters={"ug_site": site.name, "ug_site_cable": ["is", "set"], "docstatus": 1},
		fields=["name", "ug_site_cable", "posting_date"])}
	problems = []
	for row in site.get("cable_logs") or []:  # 2026-12-24: Cable Laid removed - nothing to post
		length = abs(flt(row.end_reading) - flt(row.start_reading)) if flt(row.end_reading) else 0
		if not row.item or not length:
			continue
		qty = flt(length / 1000 if (uoms.get(row.item) or "").strip().lower() in KM_UOMS else length, 3)
		entry = posted.pop(row.name, None)
		if entry:
			same = frappe.db.get_value("Stock Entry Detail", {"parent": entry.name}, ["item_code", "qty", "ug_cable_id"], as_dict=True)
			if same and same.item_code == row.item and flt(same.qty, 3) == qty and (same.ug_cable_id or "") == (row.cable_id or ""):
				if row.get("erp_stock_entry") != entry.name:
					frappe.db.set_value("UG Site Cable", row.name, "erp_stock_entry", entry.name, update_modified=False)
				continue
			cancel_entry(entry.name)
		name = post_cable_row(site, row, qty, problems)
		frappe.db.set_value("UG Site Cable", row.name, "erp_stock_entry", name, update_modified=False)
	for entry in posted.values():
		cancel_entry(entry.name)
	if problems:
		frappe.msgprint("<br>".join(problems), title=_("Cable laid not taken out of stock yet"), indicator="orange")


def post_cable_row(site, row, qty, problems):
	frappe.db.savepoint("ug_cable_issue")
	try:
		se = frappe.get_doc({
			"doctype": "Stock Entry", "stock_entry_type": "Material Issue", "purpose": "Material Issue", "company": company(),
			"posting_date": row.get("laid_date") or nowdate(), "set_posting_time": 1, "ug_site": site.name,
			"ug_purpose": "Consumption", "ug_site_cable": row.name, "project": site.get("erp_project"),
			"remarks": _("Cable laid on {0}: drum {1}, {2} to {3} m").format(site.name, row.cable_id or "-", flt(row.start_reading),
			                                                                 flt(row.end_reading)),
			"items": [{"item_code": row.item, "qty": qty, "s_warehouse": site_warehouse(site), "ug_cable_id": row.cable_id,
			           "ug_start_reading": row.start_reading, "ug_end_reading": row.end_reading, "project": site.get("erp_project")}],
		})
		se.flags.ignore_permissions = True
		se.insert()
		se.submit()
		return se.name
	except Exception as e:
		frappe.db.rollback(save_point="ug_cable_issue")
		frappe.clear_messages()
		problems.append(_("Row {0} ({1} {2} m): {3}").format(row.idx, row.item, qty, frappe.utils.strip_html(str(e))[:200]))
		return None


def cancel_entry(name):
	se = frappe.get_doc("Stock Entry", name)
	if se.docstatus == 1:
		se.flags.ignore_permissions = True
		se.cancel()


# ------------------------------------------------------------ Outward helper
@frappe.whitelist()
def items_for_site(site, from_warehouse=None):
	"""Rows for an Outward (Material Transfer) to one site: only what is still to send on the site's submitted
	Material Requests (never more than the stock in the store); short items are reported.
	2026-11-24: the rest of the store's stock is no longer added (the stores now hold all the stock)."""
	frappe.has_permission("UG Site", "read", site, throw=True)
	target = site_warehouse(site)
	stock = {}
	if from_warehouse:
		stock = {r.item_code: flt(r.actual_qty) for r in frappe.get_all(
			"Bin", filters={"warehouse": from_warehouse, "actual_qty": [">", 0]}, fields=["item_code", "actual_qty"])}
	rows = []
	for r in frappe.db.sql(
		"""select mr.name as material_request, i.name as material_request_item, i.item_code, i.qty - ifnull(i.ordered_qty, 0) as left_qty,
			i.uom
		from `tabMaterial Request Item` i join `tabMaterial Request` mr on mr.name = i.parent
		where mr.ug_site = %s and mr.docstatus = 1 and mr.material_request_type = 'Material Transfer'
			and mr.status not in ('Stopped', 'Cancelled') and i.qty > ifnull(i.ordered_qty, 0)
		order by mr.creation, i.idx""",
		site, as_dict=True,
	):
		rows.append({"item_code": r.item_code, "qty": flt(r.left_qty), "uom": r.uom, "material_request": r.material_request,
		             "material_request_item": r.material_request_item})
	short = []
	if from_warehouse:
		left = dict(stock)
		for row in rows:
			want = row["qty"]
			row["qty"] = min(want, max(left.get(row["item_code"], 0), 0))
			left[row["item_code"]] = left.get(row["item_code"], 0) - row["qty"]
			if want - row["qty"] > 0.001:
				short.append({"item": row["item_code"], "short": flt(want - row["qty"], 3)})
	uoms = dict(frappe.get_all("Item", filters={"name": ["in", [r["item_code"] for r in rows] or [""]]},
	                           fields=["name", "stock_uom"], as_list=True))
	return {"target": target, "short": short, "has_request": bool(rows),
	        "rows": [dict(r, qty=flt(r["qty"], 3), uom=r.get("uom") or uoms.get(r["item_code"]),
	                      s_warehouse=from_warehouse, t_warehouse=target)
	                 for r in rows if flt(r["qty"], 3) > 0]}


@frappe.whitelist()
def store_qty(items, warehouse):
	"""2026-12-10: {item: qty in stock} in a store - the Material Request rows show the store's stock (the site's own
	warehouse is empty until material is sent, which showed the rows as short)."""
	items = frappe.parse_json(items) if isinstance(items, str) else items
	if not items or not warehouse:
		return {}
	frappe.has_permission("Warehouse", "read", warehouse, throw=True)
	return dict(frappe.get_all("Bin", filters={"warehouse": warehouse, "item_code": ["in", list(items)]},
	                           fields=["item_code", "actual_qty"], as_list=True))


@frappe.whitelist()
def default_store():
	"""2026-12-16: the default store for a new Material Request / Outward. ERPNext 16.63 (live) moved Default Warehouse
	from Stock Settings to the Company; the forms read Stock Settings and got "Field default_warehouse does not exist"."""
	if frappe.get_meta("Stock Settings").has_field("default_warehouse"):  # 2026-12-16: older ERPNext (dev)
		wh = frappe.db.get_single_value("Stock Settings", "default_warehouse")
		if wh:
			return wh
	c = company()
	return frappe.db.get_value("Company", c, "default_warehouse") if c else None  # 2026-12-16: newer ERPNext (Company)


@frappe.whitelist()
def get_site_warehouse(site):
	frappe.has_permission("UG Site", "read", site, throw=True)
	return site_warehouse(site)


# ------------------------------------------------------------ Material Request
def material_request_before_validate(doc, method=None):
	if not stock_enabled() or not doc.get("ug_site"):
		return
	if doc.material_request_type == "Material Transfer":
		wh = site_warehouse(doc.ug_site)
		doc.set_warehouse = doc.set_warehouse or wh
		for row in doc.items:
			row.warehouse = row.warehouse or wh
			if not row.get("project"):
				row.project = frappe.db.get_value("UG Site", doc.ug_site, "erp_project")


# 2026-12-19: user - "it is made by itself and then we create one from the UG side - it should be overridden, not a new
# one": a site keeps one open (unsubmitted) Material Request. The system's draft (ug_auto_created) gives way to one made by
# hand, and is dropped when the site's other requests already cover what it asked; one sent for approval is never touched.
AUTO_DROPPABLE = (None, "", "Draft")  # 2026-12-19: approval states in which the system's draft may still be removed


def drop_auto_draft(site, keep=None):
	"""2026-12-19: deletes the site's system-made draft request(s) not yet sent for approval; returns their names."""
	gone = []
	for name in frappe.get_all("Material Request", filters={"ug_site": site, "docstatus": 0, "ug_auto_created": 1,
	                                                         "name": ["!=", keep or ""]}, pluck="name"):
		if frappe.db.get_value("Material Request", name, "ug_approval_status") in AUTO_DROPPABLE:  # 2026-12-19: not sent yet
			frappe.delete_doc("Material Request", name, ignore_permissions=True, force=True)
			gone.append(name)
	return gone


def material_request_after_insert(doc, method=None):
	"""2026-12-19: a request made by hand for a site replaces the system's draft of that site (no second request)."""
	if not stock_enabled() or not doc.get("ug_site") or doc.get("ug_auto_created") or doc.flags.ug_auto:
		return
	gone = drop_auto_draft(doc.ug_site, keep=doc.name)
	if gone:
		frappe.msgprint(_("The system's draft {0} for this site was replaced by this request.").format(", ".join(gone)),
		                indicator="blue", alert=True)


@frappe.whitelist()
def open_material_request(site):
	"""2026-12-19: the site's open (unsubmitted) Material Request to open instead of making a new one - one made by hand
	first, else the system's draft; None when there is none."""
	frappe.has_permission("UG Site", "read", site, throw=True)
	rows = frappe.get_all("Material Request", filters={"ug_site": site, "docstatus": 0},
	                      fields=["name", "ug_auto_created"], order_by="ug_auto_created asc, creation desc", limit=1)
	return rows[0].name if rows else None


def material_request_validate(doc, method=None):
	if not stock_enabled() or not doc.get("ug_site") or doc.flags.ug_auto:
		return
	from underground.underground.doctype.ug_material_request.ug_material_request import check_stage

	check_stage(doc.ug_site)


def erp_auto_material_request(site):
	"""ERPNext version of the automatic request: a Draft Material Request (Material Transfer to the site's
	warehouse) for what the PO lengths (+ extra %) still need beyond what was already asked for."""
	from underground.underground.doctype.ug_material_request.ug_material_request import EARLY_STAGES, setting, to_metres

	if not cint(setting("auto_material_request", 1)):
		return None
	s = frappe.db.get_value("UG Site", site, ["current_stage", "final_ug_status", "is_mobilization", "site_feasibility",
	                                          "po_civil_length", "po_optical_length", "project_manager", "pm_approval_status",
	                                          "erp_project", "cwip_warehouse_location"], as_dict=True)  # 2026-12-30: + VLC warehouse
	if (not s or s.is_mobilization or s.final_ug_status != "Active" or s.site_feasibility != "Feasible"
			or s.current_stage in EARLY_STAGES):
		drop_auto_draft(site)  # 2026-12-19: site no longer asks for material (completed, dropped ...) - no system draft left
		return None
	if s.project_manager and s.pm_approval_status not in ("In Progress", "Closed"):
		drop_auto_draft(site)  # 2026-12-19: PM not on the site (yet / any more) - no system draft
		return None
	extra = flt(setting("material_extra_percent", 2))
	from underground.underground.doctype.ug_material_request.ug_material_request import spec_needs

	need, prefer = spec_needs(site, s, extra)  # 2026-12-29: duct x ducts, the spec's cable, chambers
	groups = item_groups()
	uoms = dict(frappe.get_all("UG Material Item", fields=["name", "uom"], as_list=True))
	rows = frappe.db.sql(
		"""select mr.name, mr.docstatus, mr.ug_auto_created, i.item_code, i.qty
		from `tabMaterial Request Item` i join `tabMaterial Request` mr on mr.name = i.parent
		where mr.ug_site = %s and mr.docstatus < 2 and mr.status not in ('Stopped', 'Cancelled')
		order by mr.creation""",
		site, as_dict=True,
	)
	draft = next((r.name for r in rows if r.ug_auto_created and r.docstatus == 0), None)
	# 2026-12-19: a request made by hand is still open for this site - it is the one; no system draft next to it
	# 2026-12-21: e2e test - after the PM's own request was sent out, the system made one more draft next to it; the
	# PM's own request (draft or submitted) is the site's request, so the system no longer adds one
	if any(not r.ug_auto_created for r in rows):
		drop_auto_draft(site)
		return None
	asked, used_item = {}, {}
	for r in rows:
		group = groups.get(r.item_code)
		if group in need:
			used_item.setdefault(group, r.item_code)
			if r.name != draft:
				asked[group] = asked.get(group, 0) + to_metres(flt(r.qty), uoms.get(r.item_code))
	from underground.underground.doctype.ug_material_request.ug_material_request import to_item_units

	lines = []
	for group, metres in need.items():
		short = metres - asked.get(group, 0)
		if short < 1:
			continue
		# 2026-12-04: test run 2 - the request took the first item of the group ("Optical Fiber Cable"), which the stores
		# do not have, so the PM changed it by hand every time. Now: the item the stores hold most of, else the first.
		item = (used_item.get(group) or prefer.get(group) or stocked_item(group)  # 2026-12-29: + the spec's item
		        or frappe.db.get_value("UG Material Item", {"item_group": group}, "name", order_by="creation asc"))
		if not item:
			continue
		lines.append({"item_code": item, "qty": flt(to_item_units(short, uoms.get(item)), 3), "uom": uoms.get(item)})
	if not lines:
		drop_auto_draft(site)  # 2026-12-19: the other requests cover it - the system's old draft goes (it stayed before)
		return None
	wh = site_warehouse(site)
	schedule = add_days(nowdate(), 7)
	frappe.db.savepoint("ug_auto_mr")
	try:
		doc = frappe.get_doc("Material Request", draft) if draft else frappe.get_doc({
			"doctype": "Material Request", "material_request_type": "Material Transfer", "company": company(),
			"transaction_date": nowdate(), "schedule_date": schedule, "ug_site": site, "ug_auto_created": 1, "set_warehouse": wh})
		source = s.cwip_warehouse_location  # 2026-12-30: user - "the warehouse picked in VLC: material requested from there"
		doc.set_from_warehouse = source or doc.get("set_from_warehouse")
		doc.set("items", [])
		for line in lines:
			doc.append("items", {**line, "schedule_date": schedule, "warehouse": wh, "project": s.erp_project,
			                     "from_warehouse": doc.set_from_warehouse})  # 2026-12-30: the VLC warehouse
		doc.flags.ignore_permissions = True
		doc.flags.ug_auto = True
		doc.save()
	except Exception:
		frappe.db.rollback(save_point="ug_auto_mr")
		frappe.log_error(title=f"Auto material request (ERPNext) failed for {site}")
		return None
	return doc.name


# ------------------------------------------------------------ switch-over
def setup_stock(migrate=1):
	"""bench --site ug.local execute underground.erp_stock.setup_stock

	Custom fields, ERPNext Items for the UG materials, store and site warehouses, the old app's stock moved
	into ERPNext Stock Entries (migrate=1), cable laid rows posted, then "Use ERPNext Stock" switched on."""
	if "erpnext" not in frappe.get_installed_apps():
		frappe.throw("Install ERPNext first.")
	if not company():
		frappe.throw("Run underground.erp.setup_erpnext first.")
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	create_custom_fields(CUSTOM_FIELDS, update=True)
	for dt in CUSTOM_FIELDS:
		frappe.clear_cache(doctype=dt)
	frappe.local.flags.ug_erp_stock = None
	frappe.local.flags.ug_site_wh = None

	ensure_site_links()
	for name in frappe.get_all("UG Material Item", pluck="name"):
		sync_item(frappe.get_doc("UG Material Item", name))
	ensure_group_warehouse(STORE_GROUP)
	ensure_group_warehouse(SITE_GROUP)
	stores = {}
	if frappe.db.table_exists("UG Warehouse"):
		for w in frappe.get_all("UG Warehouse", fields=["name", "vlc", "zone"]):
			stores[w.name] = store_warehouse(w.name, w.vlc, w.zone)
	for site in frappe.get_all("UG Site", pluck="name"):
		site_warehouse(site)
	frappe.local.flags.ug_site_wh = None
	frappe.db.commit()
	print(f"Items: {len(frappe.get_all('UG Material Item'))}, store warehouses: {len(stores)}, site warehouses made")

	if cint(migrate):
		migrate_legacy(stores)
	frappe.db.set_single_value("UG Settings", "erp_stock_enabled", 1)
	frappe.local.flags.ug_erp_stock = None
	frappe.db.commit()
	posted = 0
	for site in frappe.get_all("UG Site", pluck="name"):
		doc = frappe.get_doc("UG Site", site)
		if doc.get("cable_logs"):  # 2026-12-24: Cable Laid removed
			sync_cable_issues(doc)
			refresh_site(site)
			posted += 1
	frappe.db.commit()
	print(f"ERPNext Stock is on. Sites with cable laid posted: {posted}")


def ensure_site_links():
	"""2026-11-23: the site's Connections show its ERPNext Material Requests and Stock Entries (custom links,
	as Customize Form makes them, since the app's own JSON must load without ERPNext)."""
	for doctype in ("Material Request", "Stock Entry"):
		if frappe.db.exists("DocType Link", {"parent": "UG Site", "link_doctype": doctype, "link_fieldname": "ug_site"}):
			continue
		frappe.get_doc({"doctype": "DocType Link", "parent": "UG Site", "parenttype": "DocType", "parentfield": "links",
		                "link_doctype": doctype, "link_fieldname": "ug_site", "group": "Material", "custom": 1}).db_insert()
	frappe.clear_cache(doctype="UG Site")


def after_migrate():
	"""2026-11-30: hooks after_migrate - the site's Material Request / Stock Entry connections are made on every
	migrate when ERPNext is installed (a fresh / cloud site never ran setup_stock from the bench)."""
	if "erpnext" in frappe.get_installed_apps():
		ensure_site_links()
		setup_role_permissions()
		tidy_lists()  # 2026-12-10


# 2026-12-10: client - lists had too many filters above the records. Material Request / Stock Entry lists: these
# standard filters and columns only (Property Setters, as the Customize Form would; the rest stay in "Filter").
LIST_LAYOUT = {
	"Material Request": {"filters": ["ug_site", "material_request_type", "status", "transaction_date"],
	                     "columns": ["ug_site", "material_request_type", "transaction_date", "set_from_warehouse", "per_ordered"]},
	"Stock Entry": {"filters": ["ug_site", "stock_entry_type", "ug_dc_no", "posting_date"],
	                "columns": ["stock_entry_type", "ug_site", "ug_dc_no", "ug_challan_no", "posting_date"]},
}


def tidy_lists():
	from frappe.custom.doctype.property_setter.property_setter import make_property_setter

	for doctype, layout in LIST_LAYOUT.items():
		meta = frappe.get_meta(doctype)
		for df in meta.fields:
			for prop, wanted in (("in_standard_filter", layout["filters"]), ("in_list_view", layout["columns"])):
				value = 1 if df.fieldname in wanted else 0
				if cint(df.get(prop)) != value:
					make_property_setter(doctype, df.fieldname, prop, value, "Check", validate_fields_for_doctype=False)
		frappe.clear_cache(doctype=doctype)


# 2026-12-01: ERPNext's Material Request and Stock Entry carry the material work, so the client's role sheet is set on
# them too (Custom DocPerm, as the Role Permission Manager would): E = make / submit, V = see, absent = no access.
MATERIAL_PERMS = {
	"Material Request": {"E": ["UG Project Manager", "UG Execution Team", "UG Admin", "UG Survey Team"],  # 2026-12-30: + Survey Team
	                     "V": ["UG COO", "UG Management Representative", "UG Billing Invoicing", "UG MIS", "UG FF1 ATC",
	                           "UG Material", "UG CFO", "UG Group Director", "UG Group Advisor"]},
	"Stock Entry": {"E": ["UG MIS", "UG Material", "UG Admin"],
	                "V": ["UG COO", "UG Management Representative", "UG Billing Invoicing", "UG Project Manager",
	                      "UG FF1 ATC", "UG Execution Team", "UG CFO", "UG Group Director", "UG Group Advisor"]},
}
# what those forms look up (link fields): seen by everyone who has the forms
# 2026-12-15: + Stock Settings - the Stock Entry / Material Request forms read it (default store, batch options);
# without it the material team got "You don't have permission" on the Outward
LOOKUPS = ("Item", "Item Group", "Warehouse", "UOM", "Stock Entry Type", "Company", "Project", "Stock Settings")
# 2026-12-03: demo test - the auto Material Request on a survey save looks up Item as the survey team, and the
# finance roles posting Sales Invoice / Payment Entry look up accounts: read-only lookups for them too
SITE_LOOKUP_ROLES = ("UG Survey Team", "UG Vendor", "UG Accounts")
FINANCE_ROLES = ("UG CFO", "UG Accounts", "UG Billing Invoicing")
FINANCE_LOOKUPS = ("Account", "Company", "Customer", "Cost Center", "Sales Taxes and Charges Template", "Mode of Payment",
                   "Project", "Item", "Address", "Supplier", "Bank Account", "Currency", "Fiscal Year",
                   "Party Type")  # 2026-12-19: role test - Accounts Receivable's filters read Party Type (permission popup)
# 2026-12-03: the books made from the UG documents - Accounts posts the payments (receipts and vendor payments),
# CFO and Billing see them
FINANCE_PERMS = {
	"Payment Entry": {"E": ["UG Accounts"], "V": ["UG CFO", "UG Billing Invoicing"]},
	"Sales Invoice": {"E": [], "V": ["UG Accounts", "UG CFO", "UG Billing Invoicing"]},
	"Journal Entry": {"E": [], "V": ["UG Accounts", "UG CFO"]},
}
# 2026-12-03: stock reports for the store and MIS (report roles + the ledger they read)
STOCK_REPORTS = ("Stock Balance", "Stock Ledger")
STOCK_REPORT_ROLES = ("UG Material", "UG MIS", "UG COO", "UG Project Manager")
STOCK_LEDGERS = ("Stock Ledger Entry", "Bin")
EDIT_FLAGS = ("read", "write", "create", "submit", "cancel", "amend", "report", "print", "email")
VIEW_FLAGS = ("read", "report", "print", "email")
ALL_FLAGS = EDIT_FLAGS + ("delete", "export", "import", "share", "select")


def set_role_perm(doctype, role, flags):
	from frappe.permissions import add_permission, setup_custom_perms, update_permission_property

	setup_custom_perms(doctype)
	if not frappe.db.exists("Custom DocPerm", {"parent": doctype, "role": role, "permlevel": 0, "if_owner": 0}):
		add_permission(doctype, role, 0)
	for flag in ALL_FLAGS:
		update_permission_property(doctype, role, 0, flag, 1 if flag in flags else 0, validate=False)


def setup_role_permissions():
	roles = {r for r in frappe.get_all("Role", pluck="name")}
	for doctype, spec in MATERIAL_PERMS.items():
		for kind, flags in (("E", EDIT_FLAGS), ("V", VIEW_FLAGS)):
			for role in spec[kind]:
				if role in roles:
					set_role_perm(doctype, role, flags)
		# the sheet's "-" for this form (Accounts): no rule at all
		frappe.db.delete("Custom DocPerm", {"parent": doctype, "role": "UG Accounts"})
	users = {r for spec in MATERIAL_PERMS.values() for kind in spec.values() for r in kind if r in roles}
	users |= {r for r in SITE_LOOKUP_ROLES if r in roles}  # 2026-12-03
	for doctype in LOOKUPS:
		if frappe.db.exists("DocType", doctype):
			for role in users:
				set_role_perm(doctype, role, ("read", "select", "report"))
	for doctype, spec in FINANCE_PERMS.items():  # 2026-12-03
		for kind, flags in (("E", EDIT_FLAGS), ("V", VIEW_FLAGS)):
			for role in spec[kind]:
				if role in roles and (kind == "E" or not has_perm_row(doctype, role)):
					set_role_perm(doctype, role, flags)
	# 2026-12-03: finance roles read what Sales Invoice / Payment Entry posting looks up
	for doctype in FINANCE_LOOKUPS:
		if frappe.db.exists("DocType", doctype):
			for role in FINANCE_ROLES:
				if role in roles and not has_perm_row(doctype, role):
					set_role_perm(doctype, role, ("read", "select", "report"))
	# 2026-12-03: Stock Balance / Stock Ledger for the store, MIS, COO and PM
	for doctype in STOCK_LEDGERS:
		for role in STOCK_REPORT_ROLES:
			if role in roles and not has_perm_row(doctype, role):
				set_role_perm(doctype, role, ("read", "report", "print", "export"))
	for report in STOCK_REPORTS:
		if not frappe.db.exists("Report", report):
			continue
		existing = frappe.db.get_value("Custom Role", {"report": report}, "name")
		doc = frappe.get_doc("Custom Role", existing) if existing else frappe.get_doc(
			{"doctype": "Custom Role", "report": report,
			 "roles": [{"role": r.role} for r in frappe.get_doc("Report", report).roles]})
		have = {r.role for r in doc.roles}
		for role in STOCK_REPORT_ROLES:
			if role in roles and role not in have:
				doc.append("roles", {"role": role})
		doc.save(ignore_permissions=True) if existing else doc.insert(ignore_permissions=True)
	frappe.clear_cache()


def has_perm_row(doctype, role):
	"""2026-12-03: the role already has a rule on the doctype (do not narrow a wider one)."""
	return bool(frappe.db.exists("Custom DocPerm", {"parent": doctype, "role": role, "permlevel": 0})
	            or (not frappe.db.exists("Custom DocPerm", {"parent": doctype})
	                and frappe.db.exists("DocPerm", {"parent": doctype, "role": role, "permlevel": 0})))


def migrate_legacy(stores):
	"""Each old GRN / Outward / UG Stock Entry as one ERPNext Stock Entry on its own date (receipts first)."""
	from underground.inventory import legacy_movements

	frappe.local.flags.ug_site_wh = None
	vouchers = {}
	for r in legacy_movements():
		if r.voucher_type == "UG Site":
			continue  # cable laid rows: posted from the sites
		vouchers.setdefault((r.voucher_type, r.voucher_no), []).append(r)
	order = {"Received": 0, "Opening": 0, "Adjustment": 1, "Dispatched": 2, "Transfer": 3, "Returned": 4, "Consumed": 5, "Damaged": 6}
	todo = sorted(vouchers.items(), key=lambda kv: (min(r.date or getdate("1900-01-01") for r in kv[1]),
	                                                 min(order.get(r.kind, 9) for r in kv[1])))
	done = errors = 0
	for seq, ((vtype, vno), rows) in enumerate(todo, 1):
		key = f"{vtype}/{vno}"
		if frappe.db.exists("Stock Entry", {"ug_legacy": key, "docstatus": 1}):
			continue
		loc = lambda r: site_warehouse(r.ug_site) if r.ug_site else stores.get(r.warehouse) or store_warehouse(r.warehouse)
		ins = [r for r in rows if r.qty_in]
		outs = [r for r in rows if r.qty_out]
		lines, purpose, ug_purpose = [], None, None
		if ins and outs:
			purpose = "Material Transfer"
			for o in outs:
				match = next((i for i in ins if i.item == o.item), None)
				if match:
					ins.remove(match)
				lines.append({"item_code": o.item, "qty": o.qty_out, "s_warehouse": loc(o),
				              "t_warehouse": loc(match) if match else None, "ug_cable_id": o.cable_id})
		elif ins:
			purpose = "Material Receipt"
			ug_purpose = "Opening" if any(r.kind == "Opening" for r in ins) else None
			lines = [{"item_code": r.item, "qty": r.qty_in, "t_warehouse": loc(r), "ug_cable_id": r.cable_id} for r in ins]
		elif outs:
			purpose = "Material Issue"
			ug_purpose = "Damage / Scrap" if any(r.kind == "Damaged" for r in outs) else "Consumption"
			lines = [{"item_code": r.item, "qty": r.qty_out, "s_warehouse": loc(r), "ug_cable_id": r.cable_id} for r in outs]
		date = min(r.date or getdate(nowdate()) for r in rows)
		site = next((r.ug_site for r in rows if r.ug_site), None)
		frappe.db.savepoint("ug_migrate")
		try:
			se = frappe.get_doc({
				"doctype": "Stock Entry", "stock_entry_type": purpose, "purpose": purpose, "company": company(),
				"posting_date": date, "posting_time": f"{min(order.get(r.kind, 9) for r in rows):02d}:{seq // 60 % 60:02d}:{seq % 60:02d}",
				"set_posting_time": 1, "ug_site": site, "ug_purpose": ug_purpose, "ug_legacy": key,
				"ug_challan_no": vno, "ug_po_challan_verified": 1, "ug_quantity_checked": 1,
				"remarks": _("Moved from {0} {1}").format(vtype, vno),
				"items": [dict(line, allow_zero_valuation_rate=1) for line in lines if flt(line["qty"]) > 0],
			})
			se.flags.ug_migration = True
			se.flags.ignore_permissions = True
			se.insert()
			se.submit()
			done += 1
		except Exception as e:
			frappe.db.rollback(save_point="ug_migrate")
			frappe.clear_messages()
			errors += 1
			print(f"  not moved {key}: {frappe.utils.strip_html(str(e))[:200]}")
	frappe.db.commit()
	print(f"Old material documents moved to ERPNext: {done}, not moved: {errors}")
