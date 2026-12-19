# Last edited: 2026-12-12  (ROW Application removed)
# Copyright (c) 2026, huda and contributors
"""Wipe the transactions of a DEVELOPMENT site: sites, PO's, ROW, DPR, material, stock, punch points,
with their child rows, attached files, comments, versions, ToDos, notifications and number series.
Masters, users, roles, settings and saved reports stay.

	bench --site ug.local execute underground.dev_reset.reset_transactions --kwargs "{'confirm': 'ug.local'}"
"""

import frappe

TRANSACTIONS = [
	"UG Vendor Payment",  # 2026-11-25: vendor billing is test data too
	"UG Vendor Commercial",
	"UG Payment Receipt",
	"UG Invoice",
	"UG Billing Certificate",
	"UG Material Reco",  # 2026-11-23: Airtel material reco sheets are test data too
	"UG Punch Point",
	"UG Daily Progress",
	"UG Stock Entry",
	"UG GRN",
	"UG Material Dispatch",
	"UG Material Order",
	"UG Material Request",
	"UG Site",
	"Airtel PO",
	"UG Airtel Material Txn",  # 2026-11-24: imported Airtel material dump rows
]
LOGS = ["Version", "Comment", "ToDo", "Notification Log", "Communication Link", "Communication", "Activity Log",
        "DocShare", "Document Follow", "Email Queue"]


def reset_transactions(confirm=None):
	site = frappe.local.site
	if confirm != site:
		frappe.throw(f"Pass confirm='{site}' to wipe the transactions of {site}.")

	frappe.flags.in_reset = True
	counts = {}
	# 2026-11-23: the ERPNext books and stock made from the test data go too (else e.g. Sales Invoice BAL/UG/2627/1
	# would block the same number on the next test)
	if "erpnext" in frappe.get_installed_apps():
		counts.update(reset_erpnext())
	for doctype in TRANSACTIONS:
		names = frappe.get_all(doctype, pluck="name")
		counts[doctype] = len(names)
		if not names:
			continue
		# attached files, with the file on disk
		for file in frappe.get_all("File", {"attached_to_doctype": doctype}, pluck="name"):
			frappe.delete_doc("File", file, ignore_permissions=True, force=True)
		for log in LOGS:
			meta = frappe.get_meta(log)
			for field in ("reference_doctype", "ref_doctype", "document_type", "link_doctype", "share_doctype"):
				if meta.has_field(field):
					frappe.db.delete(log, {field: doctype})
		for table in frappe.get_meta(doctype).get_table_fields():
			frappe.db.delete(table.options, {"parenttype": doctype})
		frappe.db.delete(doctype)

	# number series start again from 1 (naming series of these doctypes and the Project ID)
	prefixes = set()
	for doctype in TRANSACTIONS:
		options = (frappe.get_meta(doctype).get_field("naming_series") or frappe._dict()).options or ""
		for option in options.splitlines():
			if option.strip():
				prefixes.add(option.split(".")[0])
	state = (frappe.db.get_single_value("UG Settings", "state_code") or "MH").strip().upper()
	prefixes.add(f"{state}-")
	for prefix in prefixes:
		frappe.db.sql("delete from `tabSeries` where name like %s", (prefix.replace("%", r"\%") + "%",))

	frappe.db.commit()
	frappe.clear_cache()
	print("Deleted:", ", ".join(f"{k}: {v}" for k, v in counts.items() if v))
	print("Series reset:", ", ".join(sorted(prefixes)))


# 2026-11-23: ERPNext transactions of the UG company (test data only: this is a development reset)
ERP_TRANSACTIONS = ["Payment Entry", "Sales Invoice", "Stock Entry", "Material Request", "Stock Reconciliation",
                    "Repost Item Valuation", "Repost Payment Ledger", "Project"]
ERP_LEDGERS = ["GL Entry", "Payment Ledger Entry", "Stock Ledger Entry"]


def reset_erpnext():
	"""Every ERPNext transaction of the company in UG Settings → ERPNext, with its ledger rows, and the
	site warehouses; masters (company, accounts, customer, items, store warehouses) stay."""
	company = frappe.db.get_single_value("UG Settings", "erp_company") if frappe.get_meta("UG Settings").has_field(
		"erp_company") else None
	if not company:
		return {}
	counts = {}
	for doctype in ERP_LEDGERS:
		if frappe.db.table_exists(doctype):
			counts[doctype] = frappe.db.count(doctype, {"company": company})
			frappe.db.delete(doctype, {"company": company})
	for doctype in ERP_TRANSACTIONS:
		if not frappe.db.table_exists(doctype) or not frappe.get_meta(doctype).has_field("company"):
			continue
		names = frappe.get_all(doctype, filters={"company": company}, pluck="name")
		counts[doctype] = len(names)
		if not names:
			continue
		for file in frappe.get_all("File", {"attached_to_doctype": doctype, "attached_to_name": ["in", names]}, pluck="name"):
			frappe.delete_doc("File", file, ignore_permissions=True, force=True)
		for log in ("Version", "Comment", "Communication Link"):
			meta = frappe.get_meta(log)
			field = "ref_doctype" if meta.has_field("ref_doctype") else "reference_doctype" if meta.has_field("reference_doctype") else "link_doctype"
			name_field = "docname" if meta.has_field("docname") else "reference_name" if meta.has_field("reference_name") else "link_name"
			frappe.db.delete(log, {field: doctype, name_field: ["in", names]})
		for table in frappe.get_meta(doctype).get_table_fields():
			frappe.db.delete(table.options, {"parenttype": doctype, "parent": ["in", names]})
		frappe.db.delete(doctype, {"name": ["in", names]})
	# stock balances and the site warehouses (made again for the new sites)
	site_warehouses = frappe.get_all("Warehouse", filters={"company": company, "ug_site": ["is", "set"]}, pluck="name") \
		if frappe.get_meta("Warehouse").has_field("ug_site") else []
	warehouses = frappe.get_all("Warehouse", filters={"company": company}, pluck="name")
	if warehouses:
		frappe.db.delete("Bin", {"warehouse": ["in", warehouses]})
	for name in site_warehouses:
		frappe.db.delete("Warehouse", {"name": name})
	counts["Site Warehouse"] = len(site_warehouses)
	# 2026-11-24: the store warehouses (made again by the opening stock import) and the Project Managers'
	# warehouses (made again on the first release) go too; group warehouses and ERPNext's defaults stay
	abbr = frappe.db.get_value("Company", company, "abbr")
	parents = [f"UG Stores - {abbr}", f"UG Project Managers - {abbr}"]
	others = frappe.get_all("Warehouse", filters={"company": company, "is_group": 0, "parent_warehouse": ["in", parents]}, pluck="name")
	for name in others:
		frappe.db.delete("Warehouse", {"name": name})
	counts["Store / PM Warehouse"] = len(others)
	return {f"ERPNext {k}": v for k, v in counts.items()}
