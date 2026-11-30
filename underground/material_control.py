# Last edited: 2026-11-28
# Copyright (c) 2026, huda and contributors
"""2026-11-24: Material Control page (underground/page/ug_material_control): the client's eight questions,
answered from ERPNext stock. An Outward is a transfer of custody, not consumption: material stays traceable
in a store warehouse, a Project Manager's warehouse or a site's warehouse until it is used, returned or
booked as wastage.

1. Received from Airtel          Material Receipts (Inward, not Opening, not returned / cancelled)
2. Available in each warehouse   store warehouses ("UG Stores"), each and in total
3. Which PM holds what           PM's own warehouse (free) + his sites' warehouses (at site)
4. Allocated to each site        sent to the site (Outward / PM allocation) and still at the site
5. Actually consumed             Cable Laid + Consumption at the sites; wastage / damage apart
6. Available for reuse           free in the PMs' warehouses
7. Additional to issue           open Material Requests (still to send) - what the site's PM holds free
8. Pending reconciliation        sites that got material and whose Airtel material reco is not Approved
"""

import frappe
from frappe import _
from frappe.utils import flt

from underground.erp_stock import company, site_of_warehouse, stock_enabled
from underground.inventory import item_meta, movements


def warehouse_groups():
	"""{warehouse: ("store" | "pm" | "site", key)} for the company's warehouses."""
	abbr = frappe.db.get_value("Company", company(), "abbr")
	out = {}
	for w in frappe.get_all("Warehouse", filters={"company": company(), "is_group": 0},
	                        fields=["name", "parent_warehouse", "ug_site", "ug_project_manager"]):
		if w.ug_site:
			out[w.name] = ("site", w.ug_site)
		elif w.ug_project_manager:
			out[w.name] = ("pm", w.ug_project_manager)
		elif w.parent_warehouse == f"UG Stores - {abbr}":
			out[w.name] = ("store", w.name)
	return out


@frappe.whitelist()
def get_data(item=None, project_manager=None, zone=None):
	frappe.has_permission("UG Site", "read", throw=True)
	if not stock_enabled():
		frappe.throw(_("Switch on UG Settings → Use ERPNext Stock first."))
	meta = item_meta()
	uom = lambda i: (meta.get(i) or {}).get("uom")  # noqa: E731
	groups = warehouse_groups()
	site_filters = {"is_mobilization": 0}
	if project_manager:
		site_filters["project_manager"] = project_manager
	if zone:
		site_filters["zone"] = zone
	sites = {s.name: s for s in frappe.get_list("UG Site", filters=site_filters, limit_page_length=0,
	                                            fields=["name", "job_id", "node_name", "project_manager", "final_ug_status",
	                                                    "reconciliation_status", "zone"])}
	want = lambda i: not item or i == item  # noqa: E731

	# current balances by level
	bins = frappe.get_all("Bin", filters={"actual_qty": ["!=", 0]}, fields=["warehouse", "item_code", "actual_qty"])
	stores, pms, at_site = {}, {}, {}
	for b in bins:
		g = groups.get(b.warehouse)
		if not g or not want(b.item_code):
			continue
		kind, key = g
		if kind == "store":
			stores.setdefault(key, {})[b.item_code] = flt(b.actual_qty, 3)
		elif kind == "pm" and (not project_manager or key == project_manager):
			pms.setdefault(key, {"free": {}, "at_site": {}})["free"][b.item_code] = flt(b.actual_qty, 3)
		elif kind == "site" and key in sites:
			at_site.setdefault(key, {})[b.item_code] = flt(b.actual_qty, 3)
	for s, items in at_site.items():
		pm = sites[s].project_manager
		if pm:
			for i, q in items.items():
				d = pms.setdefault(pm, {"free": {}, "at_site": {}})["at_site"]
				d[i] = flt(d.get(i, 0) + q, 3)

	# movements: received from Airtel, sent to sites, consumed, wastage
	received, opening, consumed, wastage = {}, {}, {}, {}
	per_site = {}
	cancelled = set(frappe.get_all("Stock Entry", filters={"docstatus": 1, "purpose": "Material Receipt",
	                                                        "ug_inward_status": ["in", ["Return Inward", "Cancelled"]]}, pluck="name"))
	for r in movements():
		if not want(r.item):
			continue
		if r.kind == "Received" and r.warehouse and r.voucher_no not in cancelled:
			received[r.item] = received.get(r.item, 0) + r.qty_in
		elif r.kind == "Opening" and r.warehouse:
			opening[r.item] = opening.get(r.item, 0) + r.qty_in
		if not r.ug_site or r.ug_site not in sites:
			continue
		row = per_site.setdefault(r.ug_site, {}).setdefault(r.item, {"sent": 0, "consumed": 0, "wastage": 0, "back": 0})
		if r.kind in ("Dispatched", "Transfer") and r.qty_in:
			row["sent"] += r.qty_in
		elif r.kind in ("Returned", "Transfer") and r.qty_out:
			row["back"] += r.qty_out
		elif r.kind == "Consumed":
			row["consumed"] += r.qty_out - r.qty_in
			consumed[r.item] = consumed.get(r.item, 0) + r.qty_out - r.qty_in
		elif r.kind == "Damaged":
			row["wastage"] += r.qty_out - r.qty_in
			wastage[r.item] = wastage.get(r.item, 0) + r.qty_out - r.qty_in

	all_items = sorted(set(received) | set(opening) | {i for d in stores.values() for i in d} | set(consumed)
	                   | {i for p in pms.values() for d in p.values() for i in d})
	store_names = sorted(stores)

	# 7. additional to issue: open requests - PM's free stock
	open_req = {}
	for r in frappe.db.sql("""select mr.ug_site, i.item_code, sum(i.stock_qty - ifnull(i.ordered_qty, 0)) as left_qty
		from `tabMaterial Request Item` i join `tabMaterial Request` mr on mr.name = i.parent
		where mr.docstatus = 1 and mr.material_request_type = 'Material Transfer' and ifnull(mr.ug_site, '') != ''
			and mr.status not in ('Stopped', 'Cancelled') and i.stock_qty > ifnull(i.ordered_qty, 0)
		group by mr.ug_site, i.item_code""", as_dict=True):
		if r.ug_site in sites and want(r.item_code):
			open_req.setdefault(r.ug_site, {})[r.item_code] = flt(r.left_qty, 3)
	free_left = {pm: dict(p["free"]) for pm, p in pms.items()}
	additional = []
	for s, items in sorted(open_req.items()):
		pm = sites[s].project_manager
		for i, need in items.items():
			use = min(need, flt((free_left.get(pm) or {}).get(i)))
			if use:
				free_left[pm][i] -= use
			additional.append({"ug_site": s, "job_id": sites[s].job_id, "project_manager": pm, "item": i, "uom": uom(i),
			                   "required": need, "from_pm": flt(use, 3), "from_store": flt(need - use, 3)})

	# 8. pending reconciliation
	pending_reco = []
	for s, items in per_site.items():
		info = sites[s]
		if info.reconciliation_status == "Approved" or not any(v["sent"] for v in items.values()):
			continue
		pending_reco.append({"ug_site": s, "job_id": info.job_id, "node_name": info.node_name, "project_manager": info.project_manager,
		                     "status": info.final_ug_status, "reco": info.reconciliation_status or "Pending",
		                     "at_site": sum(1 for i, q in (at_site.get(s) or {}).items() if q > 0)})
	pending_reco.sort(key=lambda r: (r["status"] != "Completed", r["ug_site"]))

	totals = {i: {"item": i, "uom": uom(i), "received": flt(received.get(i), 3), "opening": flt(opening.get(i), 3),
	              "stores": flt(sum(d.get(i, 0) for d in stores.values()), 3),
	              "with_pm": flt(sum(p["free"].get(i, 0) for p in pms.values()), 3),
	              "at_sites": flt(sum(d.get(i, 0) for d in at_site.values()), 3),
	              "consumed": flt(consumed.get(i), 3), "wastage": flt(wastage.get(i), 3),
	              "to_issue": flt(sum(a["from_store"] for a in additional if a["item"] == i), 3)} for i in all_items}
	return {
		"items": list(totals.values()),
		"stores": {"names": store_names, "rows": [dict(item=i, uom=uom(i), total=flt(sum(stores[w].get(i, 0) for w in store_names), 3),
		                                                   **{w: stores[w].get(i, 0) for w in store_names}) for i in all_items
		                                              if any(stores[w].get(i) for w in store_names)]},
		"pms": [{"project_manager": pm, "items": [{"item": i, "uom": uom(i), "free": flt(p["free"].get(i), 3),
		                                           "at_site": flt(p["at_site"].get(i), 3),
		                                           "total": flt(p["free"].get(i, 0) + p["at_site"].get(i, 0), 3)}
		                                          for i in sorted(set(p["free"]) | set(p["at_site"]))
		                                          if p["free"].get(i) or p["at_site"].get(i)]}
		        for pm, p in sorted(pms.items())],
		"sites": [{"ug_site": s, "job_id": sites[s].job_id, "node_name": sites[s].node_name, "project_manager": sites[s].project_manager,
		           "status": sites[s].final_ug_status,
		           "items": [{"item": i, "uom": uom(i), "sent": flt(v["sent"], 3), "consumed": flt(v["consumed"], 3),
		                      "wastage": flt(v["wastage"], 3), "back": flt(v["back"], 3),
		                      "at_site": flt((at_site.get(s) or {}).get(i), 3)} for i, v in sorted(items.items())]}
		          for s, items in sorted(per_site.items())],
		"additional": additional,
		"pending_reco": pending_reco,
	}


# ------------------------------------------------------------ Excel
# 2026-11-24: the same answers as an Excel file for the client: a Summary sheet with every question, then one
# sheet per question; title, filters and date on top, coloured header, borders, frozen header, number formats.
NAVY, LIGHT, BAND = "1F3864", "D9E2F3", "F2F6FC"
GREEN, ORANGE, RED, BLUE = "1E7B46", "B45F06", "C00000", "1F4E9C"


@frappe.whitelist()
def download_excel(item=None, project_manager=None, zone=None):
	import io

	from openpyxl import Workbook
	from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
	from openpyxl.utils import get_column_letter
	from openpyxl.worksheet.properties import PageSetupProperties
	from frappe.utils import format_datetime, now_datetime

	d = get_data(item=item, project_manager=project_manager, zone=zone)
	wb = Workbook()
	thin = Side(style="thin", color="B4C0D3")
	box = Border(left=thin, right=thin, top=thin, bottom=thin)
	head_fill, band_fill = PatternFill("solid", fgColor=NAVY), PatternFill("solid", fgColor=BAND)
	filters = ", ".join(f"{k}: {v}" for k, v in (("Material", item), ("Project Manager", project_manager), ("Area", zone)) if v) or "All"
	stamp = format_datetime(now_datetime(), "dd-MM-yyyy HH:mm")

	def sheet(ws, title, question, head, rows, colours=None, widths=None):
		"""head: [(label, is_number)], rows: lists; colours: {col index: hex} for number columns."""
		ws.sheet_view.showGridLines = False
		n = len(head)
		ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=n)
		# 2026-11-28: company name from ERPNext (underground.parties), not fixed text
		from underground.parties import company_details

		ws.cell(1, 1, f"{company_details().name} - Material Control").font = Font(bold=True, size=14, color=NAVY)
		ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=n)
		ws.cell(2, 1, question).font = Font(bold=True, size=12)
		ws.merge_cells(start_row=3, start_column=1, end_row=3, end_column=n)
		ws.cell(3, 1, f"Filters: {filters}    |    As on: {stamp}").font = Font(italic=True, size=9, color="595959")
		r0 = 5
		for c, (label, _num) in enumerate(head, 1):
			cell = ws.cell(r0, c, label)
			cell.font = Font(bold=True, color="FFFFFF")
			cell.fill = head_fill
			cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
			cell.border = box
		ws.row_dimensions[r0].height = 30
		if not rows:
			ws.merge_cells(start_row=r0 + 1, start_column=1, end_row=r0 + 1, end_column=n)
			ws.cell(r0 + 1, 1, "Nothing yet.").font = Font(italic=True, color="7F7F7F")
		for i, row in enumerate(rows, 1):
			for c, v in enumerate(row, 1):
				cell = ws.cell(r0 + i, c, v)
				cell.border = box
				if i % 2 == 0:
					cell.fill = band_fill
				if head[c - 1][1]:
					cell.number_format = "#,##0" if float(v or 0).is_integer() else "#,##0.00"
					cell.alignment = Alignment(horizontal="right")
					if colours and c in colours and v:
						cell.font = Font(bold=True, color=colours[c])
		for c in range(1, n + 1):
			w = (widths or {}).get(c) or max([len(str(head[c - 1][0]))] + [len(str(r[c - 1] or "")) for r in rows] + [8]) + 3
			ws.column_dimensions[get_column_letter(c)].width = min(w, 45)
		ws.freeze_panes = ws.cell(r0 + 1, 1)
		ws.page_setup.orientation = "landscape"
		ws.page_setup.fitToWidth = 1
		ws.page_setup.fitToHeight = 0
		ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
		ws.title = title[:31]

	items = d["items"]
	ws = wb.active
	sheet(ws, "Summary", "Material position at a glance (all levels)",
	      [("Material", 0), ("UOM", 0), ("1. Received from Airtel", 1), ("Opening", 1), ("2. In Warehouses", 1),
	       ("6. With PMs (reuse)", 1), ("4. Allocated at Sites", 1), ("5. Consumed", 1), ("Wastage", 1), ("7. To Issue", 1)],
	      [[r["item"], r["uom"], r["received"], r["opening"], r["stores"], r["with_pm"], r["at_sites"], r["consumed"], r["wastage"],
	        r["to_issue"]] for r in items],
	      {6: GREEN, 7: ORANGE, 9: RED, 10: BLUE})

	sheet(wb.create_sheet(), "1 Received", "1. How much material has been received from Airtel?",
	      [("Material", 0), ("UOM", 0), ("Received from Airtel", 1), ("Opening Stock", 1)],
	      [[r["item"], r["uom"], r["received"], r["opening"]] for r in items if r["received"] or r["opening"]], {3: BLUE})

	names = d["stores"]["names"]
	sheet(wb.create_sheet(), "2 Warehouses", "2. How much material is available in each warehouse? Total from both",
	      [("Material", 0), ("UOM", 0)] + [(w.rsplit(" - ", 1)[0], 1) for w in names] + [("Total (all warehouses)", 1)],
	      [[r["item"], r["uom"]] + [r.get(w, 0) for w in names] + [r["total"]] for r in d["stores"]["rows"]],
	      {len(names) + 3: BLUE})

	sheet(wb.create_sheet(), "3 With PMs", "3. Which PM holds which material and in what quantity?",
	      [("Project Manager", 0), ("Material", 0), ("UOM", 0), ("Free with PM", 1), ("At his Sites", 1), ("Total Held", 1)],
	      [[p["project_manager"], r["item"], r["uom"], r["free"], r["at_site"], r["total"]] for p in d["pms"] for r in p["items"]],
	      {4: GREEN, 5: ORANGE, 6: BLUE})

	sheet(wb.create_sheet(), "4 Sites", "4. How much material has been allocated to each site?",
	      [("Site ID", 0), ("Job ID", 0), ("Site Name", 0), ("Project Manager", 0), ("Site Status", 0), ("Material", 0), ("UOM", 0),
	       ("Allocated", 1), ("Consumed", 1), ("Wastage", 1), ("Returned / Released", 1), ("Still at Site", 1)],
	      [[s["ug_site"], s["job_id"], s["node_name"], s["project_manager"], s["status"], r["item"], r["uom"], r["sent"], r["consumed"],
	        r["wastage"], r["back"], r["at_site"]] for s in d["sites"] for r in s["items"]],
	      {10: RED, 12: ORANGE})

	sheet(wb.create_sheet(), "5 Consumed", "5. How much material has actually been consumed? (Cable Laid + Consumption)",
	      [("Material", 0), ("UOM", 0), ("Consumed", 1), ("Wastage", 1), ("Consumed + Wastage", 1)],
	      [[r["item"], r["uom"], r["consumed"], r["wastage"], flt(r["consumed"] + r["wastage"], 3)] for r in items
	       if r["consumed"] or r["wastage"]], {4: RED})

	sheet(wb.create_sheet(), "6 Reuse", "6. How much material is available for reuse?",
	      [("Material", 0), ("UOM", 0), ("Free with PMs", 1), ("In Warehouses", 1)],
	      [[r["item"], r["uom"], r["with_pm"], r["stores"]] for r in items if r["with_pm"] or r["stores"]], {3: GREEN})

	sheet(wb.create_sheet(), "7 To Issue", "7. How much additional material needs to be issued? (open requests - PM's free stock)",
	      [("Site ID", 0), ("Job ID", 0), ("Project Manager", 0), ("Material", 0), ("UOM", 0), ("Required", 1), ("From PM Stock", 1),
	       ("To Issue from Store", 1)],
	      [[r["ug_site"], r["job_id"], r["project_manager"], r["item"], r["uom"], r["required"], r["from_pm"], r["from_store"]]
	       for r in d["additional"]], {7: GREEN, 8: BLUE})

	sheet(wb.create_sheet(), "8 Pending Reco", "8. Which sites have pending material reconciliation?",
	      [("Site ID", 0), ("Job ID", 0), ("Site Name", 0), ("Project Manager", 0), ("Site Status", 0), ("Reco Status", 0),
	       ("Items still at Site", 1)],
	      [[r["ug_site"], r["job_id"], r["node_name"], r["project_manager"], r["status"], r["reco"], r["at_site"]]
	       for r in d["pending_reco"]])

	out = io.BytesIO()
	wb.save(out)
	frappe.response.filename = f"Material Control {frappe.utils.today()}.xlsx"
	frappe.response.filecontent = out.getvalue()
	frappe.response.type = "download"
