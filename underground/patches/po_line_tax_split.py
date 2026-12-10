# Last edited: 2026-12-10
# 2026-12-10: copy CGST / SGST / IGST / SAC / GBPA no. from each Airtel PO line onto the matching site PO line
import frappe


def execute():
	frappe.reload_doc("underground", "doctype", "ug_po_line")
	src = {}
	for l in frappe.get_all("Airtel PO Line", fields=["parent", "line_no", "item_code", "cgst", "sgst", "igst", "sac", "gbpa_no"]):
		src[(l.parent, str(l.line_no or ""), l.item_code)] = l
	for r in frappe.get_all("UG PO Line", filters={"parenttype": "UG Site", "airtel_po": ["is", "set"]},
			fields=["name", "airtel_po", "line_item", "item_code"]):
		l = src.get((r.airtel_po, str(r.line_item or ""), r.item_code))
		if l:
			frappe.db.set_value("UG PO Line", r.name, {k: l[k] for k in ("cgst", "sgst", "igst", "sac", "gbpa_no")},
				update_modified=False)
