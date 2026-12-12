# Last edited: 2026-12-12  (ROW Application removed)
# Copyright (c) 2026, huda and contributors
"""2026-11-28: delete ALL UG sites (test / sample data) with everything made for them, but KEEP the store stock
(opening receipts into the store warehouses Pune Warje / Raigad), masters and settings. Unlike dev_reset this does
not wipe the stores. Run step by step by a System Manager:

	underground.site_purge.purge(confirm="ug.local", step=1..4)
"""

import frappe
from frappe import _

LEDGERS = ("Stock Ledger Entry", "GL Entry", "Payment Ledger Entry")
UG_DOCTYPES = ["UG Vendor Payment", "UG Vendor Commercial", "UG Payment Receipt", "UG Invoice", "UG Billing Certificate",
               "UG Material Reco", "UG Punch Point", "UG Daily Progress", "UG Stock Entry", "UG GRN",
               "UG Material Dispatch", "UG Material Order", "UG Material Request", "UG Site", "Airtel PO"]


def drop_ledgers(voucher_type, names):
	for ledger in LEDGERS:
		if names and frappe.db.table_exists(ledger):
			frappe.db.delete(ledger, {"voucher_type": voucher_type, "voucher_no": ["in", names]})


def cancel_and_delete(doctype, names):
	"""Cancel (submitted), then delete; ledger rows of the (now cancelled) vouchers go too."""
	done = []
	for name in names:
		if not frappe.db.exists(doctype, name):
			continue
		doc = frappe.get_doc(doctype, name)
		if doc.docstatus == 1:
			if doc.meta.has_field("cancel_reason") and not doc.get("cancel_reason"):
				doc.db_set("cancel_reason", "Test data removed", update_modified=False)
			doc.flags.ignore_links = True
			doc.cancel()
		done.append(name)
	drop_ledgers(doctype, done)
	for name in done:
		frappe.delete_doc(doctype, name, force=True, ignore_permissions=True, ignore_on_trash=True)
	return done


def store_receipts():
	"""Opening / inward receipts into the store warehouses that are still active (kept)."""
	# active store warehouses under "UG Stores" (Pune Warje, Raigad)
	stores = frappe.get_all("Warehouse", filters={"parent_warehouse": ["like", "UG Stores - %"], "is_group": 0, "disabled": 0},
	                        pluck="name")
	keep = set()
	for se in frappe.get_all("Stock Entry", filters={"docstatus": 1, "purpose": "Material Receipt"}, fields=["name", "remarks"]):
		targets = set(frappe.get_all("Stock Entry Detail", filters={"parent": se.name}, pluck="t_warehouse"))
		if targets and targets <= set(stores) and "Demo" not in (se.remarks or ""):
			keep.add(se.name)
	return keep


@frappe.whitelist()
def purge(confirm=None, step=None, only=None):
	frappe.only_for("System Manager")
	if confirm != frappe.local.site:
		frappe.throw(_("Pass confirm='{0}'.").format(frappe.local.site))
	frappe.flags.in_reset = True
	step = int(step or 0)
	out = {}
	if step == 1:
		# stock: every Stock Entry except the kept store receipts; newest first so transfers are undone before receipts
		keep = store_receipts()
		names = [n for n in frappe.get_all("Stock Entry", order_by="creation desc", pluck="name") if n not in keep]
		out["Stock Entry deleted"] = cancel_and_delete("Stock Entry", names)
		out["Stock Entry kept"] = sorted(keep)
		mr = frappe.get_all("Material Request", order_by="creation desc", pluck="name")
		out["Material Request"] = cancel_and_delete("Material Request", mr)
	elif step == 2:
		# money: ERPNext Payment Entries / Sales Invoices made from UG documents, then the UG billing documents
		out["Payment Entry"] = cancel_and_delete("Payment Entry", frappe.get_all("Payment Entry", pluck="name"))
		out["Sales Invoice"] = cancel_and_delete("Sales Invoice", frappe.get_all("Sales Invoice", pluck="name"))
		# the UG billing documents themselves are removed in step 3 (raw delete: their cancel hooks would re-save
		# vendor commercials / sites that are going anyway)
	elif step == 3:
		# UG documents and the sites (raw delete with child rows, files and logs, like dev_reset)
		for doctype in ([only] if only else UG_DOCTYPES):  # one doctype per call keeps each request short
			if not frappe.db.exists("DocType", doctype):
				continue
			names = frappe.get_all(doctype, pluck="name")
			out[doctype] = len(names)
			if not names:
				continue
			for file in frappe.get_all("File", {"attached_to_doctype": doctype}, pluck="name"):
				frappe.delete_doc("File", file, ignore_permissions=True, force=True)
			for log in ("Version", "Comment", "ToDo", "Notification Log", "DocShare", "Document Follow"):
				meta = frappe.get_meta(log)
				for field in ("reference_doctype", "ref_doctype", "document_type", "share_doctype"):
					if meta.has_field(field):
						frappe.db.delete(log, {field: doctype})
			for table in frappe.get_meta(doctype).get_table_fields():
				frappe.db.delete(table.options, {"parenttype": doctype})
			frappe.db.delete(doctype)
		# the Airtel material dump stays (store level), only its site link goes
		if not only and frappe.db.exists("DocType", "UG Airtel Material Txn"):
			frappe.db.sql("update `tabUG Airtel Material Txn` set ug_site = null")
	elif step == 4:
		# ERPNext projects of the sites, site warehouses, and the disabled extra stores (no ledger rows left now)
		projects = frappe.get_all("Project", pluck="name")
		gone = []
		for p in projects:
			try:
				frappe.db.savepoint("purge_project")
				frappe.delete_doc("Project", p, force=True, ignore_permissions=True)
				gone.append(p)
			except Exception:
				frappe.db.rollback(save_point="purge_project")
				frappe.clear_last_message()
		out["Project"] = gone
		whs = frappe.get_all("Warehouse", filters={"is_group": 0}, or_filters={"ug_site": ["is", "set"], "disabled": 1},
		                     fields=["name"], pluck="name")
		deleted, kept = [], []
		for w in whs:
			if frappe.db.exists("Stock Ledger Entry", {"warehouse": w}):
				kept.append(w)
				continue
			frappe.db.delete("Bin", {"warehouse": w})
			frappe.db.delete("Warehouse", {"name": w})
			deleted.append(w)
		out["Warehouse deleted"], out["Warehouse kept (has ledger)"] = deleted, kept
		# numbering starts again for sites and UG documents
		prefixes = set()
		for doctype in UG_DOCTYPES:
			if not frappe.db.exists("DocType", doctype):
				continue
			options = (frappe.get_meta(doctype).get_field("naming_series") or frappe._dict()).options or ""
			prefixes |= {o.split(".")[0] for o in options.splitlines() if o.strip()}
		state = (frappe.db.get_single_value("UG Settings", "state_code") or "MH").strip().upper()
		prefixes.add(f"{state}-")
		# 2026-12-04: sites named with a district code (MH12-UG-...) start again too
		prefixes |= {f"{c.strip().upper()}-" for c in frappe.get_all("UG District", pluck="area_code") if (c or "").strip()}
		for prefix in prefixes:
			frappe.db.sql("delete from `tabSeries` where name like %s", (prefix.replace("%", r"\%") + "%",))
		out["Series reset"] = sorted(prefixes)
	frappe.db.commit()
	return out
