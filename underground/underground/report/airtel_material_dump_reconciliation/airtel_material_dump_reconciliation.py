# Last edited: 2026-11-28
# Copyright (c) 2026, huda and contributors
"""2026-11-24: Airtel Material Dump Reconciliation: what Airtel's Oracle dump says it gave us (net receipt per
locator and item, UG Airtel Material Txn) against what we booked as Inward (ERPNext Material Receipts with
that Airtel locator, opening stock left out). View "By Locator" (locator x item) or "By Item" (totals).
2026-11-28: receipts against receipts - Airtel's "Receipt from Airtel" rows (in our unit) vs our Inward, not
Airtel's net after consumption / transfers; rows whose Airtel code is on no material show as "Unmapped code";
From / To dates leave out history before go-live."""

import frappe
from frappe import _
from frappe.utils import flt

from underground.challan import locator_key, site_by_locator

TOLERANCE = 0.5


def execute(filters=None):
	f = frappe._dict(filters or {})
	view = f.view or "By Locator"
	airtel = airtel_qty(f)
	ours = our_qty(f)
	sites = site_by_locator()
	keys = set(airtel) | set(ours)
	if f.item:
		keys = {k for k in keys if k[1] == f.item}
	if f.locator:
		want = locator_key(f.locator) or f.locator
		keys = {k for k in keys if k[0] == want}
	uoms = dict(frappe.get_all("UG Material Item", fields=["name", "uom"], as_list=True))
	unmapped = lambda item: (item or "").startswith(UNMAPPED)  # noqa: E731
	rows = []
	for loc, item in keys:
		a, o = flt(airtel.get((loc, item)), 3), flt(ours.get((loc, item)), 3)
		rows.append({"locator": loc or _("(no locator)"), "ug_site": sites.get(loc), "item": item, "uom": uoms.get(item),
		             "airtel_qty": a, "our_qty": o, "difference": flt(o - a, 3),
		             "status": "Unmapped code" if unmapped(item) else status(a, o)})
	if view == "By Item":
		out = {}
		for r in rows:
			t = out.setdefault(r["item"], {"item": r["item"], "uom": r["uom"], "airtel_qty": 0, "our_qty": 0, "locators": 0})
			t["airtel_qty"] += r["airtel_qty"]
			t["our_qty"] += r["our_qty"]
			t["locators"] += 1
		rows = []
		for t in out.values():
			t["difference"] = flt(t["our_qty"] - t["airtel_qty"], 3)
			t["status"] = "Unmapped code" if unmapped(t["item"]) else status(t["airtel_qty"], t["our_qty"])
			rows.append(t)
		rows.sort(key=lambda r: r["item"] or "")
	else:
		rows.sort(key=lambda r: (r["status"] == "Matched", r["locator"], r["item"] or ""))
	if f.only_differences:
		rows = [r for r in rows if r["status"] != "Matched"]
	return columns(view), rows, None, chart(rows), summary(rows)


def status(a, o):
	if abs(o - a) <= TOLERANCE:
		return "Matched"
	if not o:
		return "Not in our Inward"
	if not a:
		return "Not in Airtel Dump"
	return "Less with us" if o < a else "More with us"


UNMAPPED = "Unmapped code: "


def airtel_qty(f):
	"""2026-11-28: Airtel's receipts into our locators (from its stores / PO receipts), in our unit; an Airtel code on no
	UG Material Item is kept as "Unmapped code: <code>" (in Airtel's unit)."""
	conditions, values = ["(movement = 'Receipt from Airtel' or ifnull(movement, '') = '')", "receipt_qty > 0"], {}
	if f.from_date:
		conditions.append("txn_date >= %(from_date)s")
		values["from_date"] = f.from_date
	if f.to_date:
		conditions.append("txn_date <= %(to_date)s")
		values["to_date"] = f.to_date
	out = {}
	for loc, item, code, qty in frappe.db.sql(f"""select locator_key, item, airtel_item_code,
		sum(if(ifnull(receipt_converted, 0) != 0, receipt_converted, receipt_qty))
		from `tabUG Airtel Material Txn` where {' and '.join(conditions)}
		group by locator_key, item, if(ifnull(item, '') = '', airtel_item_code, '')""", values):
		key = (loc, item or f"{UNMAPPED}{code}")
		out[key] = out.get(key, 0) + flt(qty)
	return out


def our_qty(f):
	conditions = ["se.docstatus = 1", "se.purpose = 'Material Receipt'", "ifnull(se.ug_purpose, '') != 'Opening'",
	              "ifnull(se.ug_inward_status, 'Received') = 'Received'"]
	values = {}
	if f.from_date:
		conditions.append("se.posting_date >= %(from_date)s")
		values["from_date"] = f.from_date
	if f.to_date:
		conditions.append("se.posting_date <= %(to_date)s")
		values["to_date"] = f.to_date
	out = {}
	for loc, wh_vlc, item, qty in frappe.db.sql(f"""select se.ug_locator, w.ug_vlc, d.item_code, sum(d.transfer_qty)
		from `tabStock Entry` se join `tabStock Entry Detail` d on d.parent = se.name
		left join `tabWarehouse` w on w.name = d.t_warehouse
		where {' and '.join(conditions)} group by se.ug_locator, w.ug_vlc, d.item_code""", values):
		key = (locator_key(loc) or locator_key(wh_vlc), item)
		out[key] = out.get(key, 0) + flt(qty)
	return out


def C(fieldname, label, fieldtype="Data", width=110, options=None):
	col = {"fieldname": fieldname, "label": _(label), "fieldtype": fieldtype, "width": width}
	if options:
		col["options"] = options
	return col


def columns(view):
	cols = []
	if view != "By Item":
		cols += [C("locator", "Airtel Locator", width=140), C("ug_site", "UG Site", "Link", 140, "UG Site")]
	cols += [C("item", "Item", "Data", 170), C("uom", "UOM", width=65)]  # 2026-11-28: Data, so unmapped codes show
	if view == "By Item":
		cols.append(C("locators", "Locators", "Int", 80))
	cols += [C("airtel_qty", "Airtel Receipts", "Float", 115), C("our_qty", "Our Inward", "Float", 110),
	         C("difference", "Difference", "Float", 105), C("status", "Status", width=140)]
	return cols


def chart(rows):
	totals = {}
	for r in rows:
		t = totals.setdefault(r["item"], [0, 0])
		t[0] += r["airtel_qty"]
		t[1] += r["our_qty"]
	labels = sorted(k for k in totals if k)
	if not labels:
		return None
	return {"data": {"labels": labels, "datasets": [
		{"name": _("Airtel Receipts"), "values": [flt(totals[k][0], 2) for k in labels]},
		{"name": _("Our Inward"), "values": [flt(totals[k][1], 2) for k in labels]}]},
		"type": "bar", "colors": ["#e34948", "#2a78d6"], "barOptions": {"spaceRatio": 0.3}}


def summary(rows):
	count = lambda s: sum(1 for r in rows if r["status"] == s)  # noqa: E731
	return [{"label": _("Matched"), "value": count("Matched"), "datatype": "Int", "indicator": "Green"},
	        {"label": _("Not in our Inward"), "value": count("Not in our Inward"), "datatype": "Int", "indicator": "Red"},
	        {"label": _("Not in Airtel Dump"), "value": count("Not in Airtel Dump"), "datatype": "Int", "indicator": "Orange"},
	        {"label": _("Qty differs"), "value": count("Less with us") + count("More with us"), "datatype": "Int", "indicator": "Orange"},
	        {"label": _("Unmapped code"), "value": count("Unmapped code"), "datatype": "Int", "indicator": "Red"}]
