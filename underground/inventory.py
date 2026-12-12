# Last edited: 2026-12-12  (FTV date dropped - FTV is not in the UG flow)
# Copyright (c) 2026, huda and contributors
"""Material inventory, worked out from the records that move material (there is no separate ledger table):

- UG Material Order: received qty            -> IN to the warehouse (filled from posted GRNs)
- UG GRN (posted) lines with no order         -> IN to the warehouse
- UG Material Dispatch (Dispatched ticked)    -> OUT of the warehouse, IN at the site
- UG Stock Entry                              -> Opening / Return / Transfer / Consumption / Damage / Adjustment
- UG Site "Cable Laid" rows (meter readings)  -> consumed at the site

Each movement is at one location: a Warehouse, or a Site (material lying with the vendor / team at that site).
"""

import re

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate

from underground.utils import get_setting

KM_UOMS = ("km", "kms", "kilometer", "kilometre", "kilometers", "kilometres")


def item_meta():
	"""item -> {uom, item_group, item_name, rate, min_stock}"""
	return {
		r.name: r
		for r in frappe.get_all("UG Material Item", fields=["name", "item_name", "material_code", "uom", "item_group", "rate", "min_stock"], limit_page_length=0)
	}


def movements(to_date=None, exclude=None):
	"""Every material movement up to to_date, oldest first.

	2026-11-23: from ERPNext's Stock Ledger once UG Settings → Use ERPNext Stock is on (underground.erp_stock),
	else from the app's own material documents (legacy_movements).

	exclude: (doctype, name) of a record being saved, left out so its own old rows don't count."""
	from underground.erp_stock import erp_movements, stock_enabled

	if stock_enabled():
		return erp_movements(to_date=to_date, exclude=exclude)
	return legacy_movements(to_date=to_date, exclude=exclude)


def warehouse_zones():
	"""2026-11-23: {warehouse: zone} for the ERPNext store warehouses or the old UG Warehouses."""
	from underground.erp_stock import stock_enabled

	if stock_enabled():
		return dict(frappe.get_all("Warehouse", filters={"ug_zone": ["is", "set"]}, fields=["name", "ug_zone"], as_list=True))
	return dict(frappe.get_all("UG Warehouse", fields=["name", "zone"], as_list=True))


def legacy_movements(to_date=None, exclude=None):
	"""Movements from the app's own GRN / Material Order / Outward / UG Stock Entry / Cable Laid records."""
	rows = []
	ex_type, ex_name = exclude or (None, None)

	def skip(doctype, name):
		return doctype == ex_type and name == ex_name

	def add(date, voucher_type, voucher_no, kind, item, qty, warehouse=None, ug_site=None, cable_id=None, other_warehouse=None):
		qty = flt(qty)
		if not item or not qty:
			return
		# 2026-11-23: other_warehouse - where a dispatch came from / a return went to (for the Airtel reco)
		rows.append(frappe._dict(
			date=getdate(date) if date else None, voucher_type=voucher_type, voucher_no=voucher_no, kind=kind,
			item=item, warehouse=warehouse, ug_site=ug_site, cable_id=cable_id, other_warehouse=other_warehouse,
			from_cable=voucher_type == "UG Site", qty_in=qty if qty > 0 else 0, qty_out=-qty if qty < 0 else 0,
		))

	# 1. received against Material Orders
	for r in frappe.db.sql(
		"""select o.name, coalesce(i.delivery_date, o.material_received_date, o.order_email_date) as date,
			coalesce(i.warehouse, o.warehouse) as warehouse, i.item, i.received_qty, i.cable_id
		from `tabUG Material Order Item` i join `tabUG Material Order` o on o.name = i.parent
		where i.parenttype = 'UG Material Order' and i.received_qty > 0""",
		as_dict=True,
	):
		if not skip("UG Material Order", r.name):
			add(r.date, "UG Material Order", r.name, "Received", r.item, r.received_qty, warehouse=r.warehouse,
			    cable_id=r.cable_id)

	# 1b. posted GRN lines that are not against a Material Order (those come in through the order)
	if frappe.db.table_exists("UG GRN"):
		for r in frappe.db.sql(
			"""select g.name, g.received_date as date, g.warehouse, i.item, i.accepted_qty, i.cable_id
			from `tabUG GRN Item` i join `tabUG GRN` g on g.name = i.parent
			where i.parenttype = 'UG GRN' and g.grn_status = 'Posted' and ifnull(i.order_item, '') = ''
			and i.accepted_qty > 0""",
			as_dict=True,
		):
			if not skip("UG GRN", r.name):
				add(r.date, "UG GRN", r.name, "Received", r.item, r.accepted_qty, warehouse=r.warehouse, cable_id=r.cable_id)

	# 2. dispatched to sites
	for r in frappe.db.sql(
		"""select d.name, d.dispatch_date as date, d.warehouse, i.ug_site, i.item, i.qty, i.cable_id
		from `tabUG Material Dispatch Item` i join `tabUG Material Dispatch` d on d.name = i.parent
		where i.parenttype = 'UG Material Dispatch' and d.dispatched = 1 and i.qty > 0""",
		as_dict=True,
	):
		if skip("UG Material Dispatch", r.name):
			continue
		add(r.date, "UG Material Dispatch", r.name, "Dispatched", r.item, -flt(r.qty), warehouse=r.warehouse, cable_id=r.cable_id)
		add(r.date, "UG Material Dispatch", r.name, "Dispatched", r.item, r.qty, ug_site=r.ug_site, cable_id=r.cable_id,
		    other_warehouse=r.warehouse)

	# 3. stock entries
	for r in frappe.db.sql(
		"""select e.name, e.entry_type, e.posting_date as date, e.from_warehouse, e.to_warehouse,
			i.ug_site, i.item, i.qty, i.cable_id
		from `tabUG Stock Entry Item` i join `tabUG Stock Entry` e on e.name = i.parent
		where i.parenttype = 'UG Stock Entry'""",
		as_dict=True,
	):
		if skip("UG Stock Entry", r.name):
			continue
		for loc, qty in entry_effects(r.entry_type, r.from_warehouse, r.to_warehouse, r.ug_site, r.qty):
			kind = KIND_BY_TYPE.get(r.entry_type, r.entry_type)
			# 2026-11-23: a return's site leg remembers the warehouse it went to
			other = r.to_warehouse if r.entry_type == "Return to Warehouse" and loc.get("ug_site") else None
			add(r.date, "UG Stock Entry", r.name, kind, r.item, qty, cable_id=r.cable_id, other_warehouse=other, **loc)

	# 4. cable laid at sites (meter readings on the UG Site)
	meta = item_meta()
	for r in frappe.db.sql(
		"""select c.parent as ug_site, c.laid_date as date, c.item, c.length_m, c.cable_id
		from `tabUG Site Cable` c where c.parenttype = 'UG Site' and c.length_m > 0""",
		as_dict=True,
	):
		if skip("UG Site", r.ug_site):
			continue
		uom = ((meta.get(r.item) or {}).get("uom") or "").strip().lower()
		qty = flt(r.length_m) / 1000 if uom in KM_UOMS else flt(r.length_m)
		add(r.date, "UG Site", r.ug_site, "Consumed", r.item, -qty, ug_site=r.ug_site, cable_id=r.cable_id)

	if to_date:
		to_date = getdate(to_date)
		rows = [r for r in rows if not r.date or r.date <= to_date]
	rows.sort(key=lambda r: (r.date or getdate("1900-01-01"), r.qty_out > 0))
	return rows


KIND_BY_TYPE = {
	"Opening Stock": "Opening",
	"Return to Warehouse": "Returned",
	"Warehouse Transfer": "Transfer",
	"Site Consumption": "Consumed",
	"Damage / Scrap": "Damaged",
	"Stock Adjustment": "Adjustment",
}


def entry_effects(entry_type, from_warehouse, to_warehouse, ug_site, qty):
	"""(location, signed qty) pairs for one Stock Entry row."""
	qty = flt(qty)
	if entry_type == "Opening Stock":
		return [({"warehouse": to_warehouse}, qty)]
	if entry_type == "Return to Warehouse":
		return [({"ug_site": ug_site}, -qty), ({"warehouse": to_warehouse}, qty)]
	if entry_type == "Warehouse Transfer":
		return [({"warehouse": from_warehouse}, -qty), ({"warehouse": to_warehouse}, qty)]
	if entry_type == "Site Consumption":
		return [({"ug_site": ug_site}, -qty)]
	if entry_type == "Damage / Scrap":
		return [({"warehouse": from_warehouse}, -qty)] if from_warehouse else [({"ug_site": ug_site}, -qty)]
	if entry_type == "Stock Adjustment":
		return [({"warehouse": to_warehouse}, qty)]
	return []


def warehouse_balance(warehouse, item, exclude=None):
	return sum(r.qty_in - r.qty_out for r in movements(exclude=exclude) if r.warehouse == warehouse and r.item == item)


def check_warehouse_stock(needed, exclude):
	"""needed: {(warehouse, item): qty going out}. Throw when a warehouse has less than that,
	unless UG Settings allows negative stock."""
	needed = {k: flt(v) for k, v in needed.items() if k[0] and k[1] and flt(v) > 0}
	if not needed or cint(get_setting("allow_negative_stock")):
		return
	balance = {}
	for r in movements(exclude=exclude):
		key = (r.warehouse, r.item)
		if key in needed:
			balance[key] = balance.get(key, 0) + r.qty_in - r.qty_out
	short = [
		_("{0} at {1}: needed {2}, in stock {3}").format(
			frappe.bold(item), frappe.bold(warehouse), flt(qty, 3), flt(balance.get((warehouse, item), 0), 3))
		for (warehouse, item), qty in needed.items()
		if flt(balance.get((warehouse, item), 0), 3) < flt(qty, 3)
	]
	if short:
		frappe.throw("<br>".join(short), title=_("Not enough stock"))


@frappe.whitelist()
def get_stock(warehouse=None, item=None):
	"""Current balance of an item in a warehouse (used by the forms)."""
	if not (warehouse and item):
		return 0
	return flt(warehouse_balance(warehouse, item), 3)


# ------------------------------------------------------------ Inventory dashboard
@frappe.whitelist()
def get_dashboard(zone=None, item=None, item_group=None, warehouse=None):
	"""Stock in warehouses, material lying at sites and with vendors, what is on order, open
	requests and the latest movements, for the Inventory page. Quantities are per item in its own unit."""
	from underground.erp_stock import stock_enabled

	erp = stock_enabled()
	# 2026-11-23: on ERPNext Stock, whoever reads Stock Entries sees the inventory
	allowed = frappe.has_permission("Stock Entry", "read") if erp else (
		frappe.has_permission("UG Material Dispatch", "read") or frappe.has_permission("UG Stock Entry", "read"))
	if not allowed:
		frappe.throw(_("Not permitted."), frappe.PermissionError)
	meta = item_meta()
	sites = {
		s.name: s
		for s in frappe.get_list("UG Site", fields=["name", "node_id", "node_name", "zone", "execution_vendor", "final_ug_status"],
		                        filters={"zone": zone} if zone else {}, limit_page_length=0)
	}

	def wanted(r):
		if item and r.item != item:
			return False
		if item_group and (meta.get(r.item) or {}).get("item_group") != item_group:
			return False
		if r.warehouse:
			if warehouse and r.warehouse != warehouse:
				return False
			if zone and warehouse_zone.get(r.warehouse) not in (None, zone):
				return False
			return True
		return r.ug_site in sites and not warehouse

	warehouse_zone = warehouse_zones()
	rows = [r for r in movements() if wanted(r)]

	in_wh, at_site, vendor_stock, by_item = {}, {}, {}, {}
	month_start = getdate(frappe.utils.today()).replace(day=1)
	flow = {"received": {}, "dispatched": {}, "consumed": {}}
	for r in rows:
		net = r.qty_in - r.qty_out
		entry = by_item.setdefault(r.item, {"warehouse": 0, "sites": 0})
		if r.warehouse:
			key = (r.warehouse, r.item)
			in_wh[key] = in_wh.get(key, 0) + net
			entry["warehouse"] += net
		else:
			key = (r.ug_site, r.item)
			at_site[key] = at_site.get(key, 0) + net
			entry["sites"] += net
			vendor = sites[r.ug_site].execution_vendor or _("(No vendor)")
			vendor_stock[(vendor, r.item)] = vendor_stock.get((vendor, r.item), 0) + net
		if r.date and r.date >= month_start:
			if r.kind == "Received":
				flow["received"][r.item] = flow["received"].get(r.item, 0) + r.qty_in
			elif r.kind == "Dispatched" and r.warehouse:
				flow["dispatched"][r.item] = flow["dispatched"].get(r.item, 0) + r.qty_out
			elif r.kind == "Consumed":
				flow["consumed"][r.item] = flow["consumed"].get(r.item, 0) + r.qty_out

	uom = lambda i: (meta.get(i) or {}).get("uom") or ""
	items = sorted(i for i, v in by_item.items() if flt(v["warehouse"], 3) or flt(v["sites"], 3))
	site_rows = sorted(
		({"site": s, "node_id": sites[s].node_id, "node_name": sites[s].node_name, "vendor": sites[s].execution_vendor,
		  "zone": sites[s].zone, "status": sites[s].final_ug_status, "item": i, "uom": uom(i), "qty": flt(q, 3)}
		 for (s, i), q in at_site.items() if flt(q, 3)),
		key=lambda x: -x["qty"],
	)

	# On order: ordered but not yet received, per item
	on_order = {}
	# 2026-11-23: on ERPNext Stock, "on order" is what Airtel still has to send against Customer Provided requests
	order_sql = """select i.item_code as item, sum(greatest(i.qty - ifnull(i.received_qty, 0), 0)) as qty
		from `tabMaterial Request Item` i join `tabMaterial Request` mr on mr.name = i.parent
		where mr.docstatus = 1 and mr.material_request_type = 'Customer Provided' and mr.status not in ('Stopped', 'Cancelled')
		group by i.item_code""" if erp else """select i.item, sum(greatest(i.ordered_qty - ifnull(i.received_qty, 0), 0)) as qty
		from `tabUG Material Order Item` i join `tabUG Material Order` o on o.name = i.parent
		where i.parenttype = 'UG Material Order' and o.docstatus < 2 and ifnull(o.auto_draft, 0) = 0 group by i.item"""
	for r in frappe.db.sql(order_sql, as_dict=True):
		if (not item or r.item == item) and flt(r.qty):
			on_order[r.item] = flt(r.qty, 3)

	site_filter = {"ug_site": ["in", list(sites)]} if zone else {}
	if erp:
		requests = frappe.get_list(
			"Material Request",
			filters={"docstatus": 1, "status": ["in", ["Pending", "Partially Ordered"]], "ug_site": ["is", "set"], **site_filter},
			fields=["name", "ug_site", "status", "schedule_date as required_by", "transaction_date as request_date"],
			order_by="schedule_date asc, creation asc",
			limit_page_length=50,
		)
		for r in requests:
			r.doctype = "Material Request"
			r.node_id = frappe.db.get_value("UG Site", r.ug_site, "node_id")
	else:
		requests = frappe.get_list(
			"UG Material Request",
			filters={"status": ["in", ["Requested", "Ordered"]], **site_filter},
			fields=["name", "ug_site", "node_id", "status", "required_by", "request_date"],
			order_by="required_by asc, creation asc",
			limit_page_length=50,
		)
	negative = [
		{"warehouse": w, "item": i, "uom": uom(i), "qty": flt(q, 3)}
		for (w, i), q in in_wh.items() if flt(q, 3) < 0
	]
	latest = sorted(rows, key=lambda r: (r.date or getdate("1900-01-01")), reverse=True)[:15]
	rate = lambda i: flt((meta.get(i) or {}).get("rate"))
	all_rows = movements()
	drums = [d for d in drum_balance([r for r in rows], sites) if d["balance"] > 0]
	return {
		"items": [{"item": i, "uom": uom(i), "warehouse": flt(by_item[i]["warehouse"], 3), "sites": flt(by_item[i]["sites"], 3),
		           "on_order": on_order.get(i, 0), "rate": rate(i),
		           "value": flt((by_item[i]["warehouse"] + by_item[i]["sites"]) * rate(i), 2)} for i in items],
		"value_warehouse": flt(sum(max(v["warehouse"], 0) * rate(i) for i, v in by_item.items()), 2),
		"value_sites": flt(sum(max(v["sites"], 0) * rate(i) for i, v in by_item.items()), 2),
		"low_stock": [r for r in low_stock(all_rows) if not item or r["item"] == item],
		"return_due": [r for r in return_due(all_rows, {"zone": zone} if zone else None)
		               if r["site"] in sites and (not item or r["item"] == item)],
		"drums": sorted(drums, key=lambda d: -d["balance"])[:100],
		"warehouses": sorted(
			({"warehouse": w or _("(Not set)"), "item": i, "uom": uom(i), "qty": flt(q, 3)} for (w, i), q in in_wh.items() if flt(q, 3)),
			key=lambda x: (x["warehouse"], x["item"])),
		"sites": site_rows[:200],
		"site_count": len({r["site"] for r in site_rows}),
		"vendors": sorted(
			({"vendor": v, "item": i, "uom": uom(i), "qty": flt(q, 3)} for (v, i), q in vendor_stock.items() if flt(q, 3)),
			key=lambda x: (x["vendor"], x["item"])),
		"requests": requests,
		"negative": negative,
		"month": {k: {i: flt(q, 3) for i, q in v.items()} for k, v in flow.items()},
		"latest": [
			{"date": str(r.date or ""), "kind": r.kind, "item": r.item, "uom": uom(r.item),
			 "qty": flt(r.qty_in or -r.qty_out, 3), "where": r.warehouse or r.ug_site,
			 "voucher_type": r.voucher_type, "voucher_no": r.voucher_no}
			for r in latest
		],
	}


# ------------------------------------------------------------ drums, returns, low stock, value
def split_drums(cable_id):
	"""'D1, D2' -> ['D1', 'D2'] (a Material Order line can carry several drum numbers)."""
	return [p.strip() for p in re.split(r"[,;\n]+", cable_id or "") if p.strip()]


def drum_balance(rows, sites=None):
	"""Per cable drum: material, received, laid, damaged, where it is now and how much is left on it.
	A line carrying several drum numbers is shared equally between them."""
	out = {}
	for r in rows:
		drums = split_drums(r.cable_id)
		if not drums:
			continue
		share = 1 / len(drums)
		for drum in drums:
			row = out.setdefault(drum, {"cable_id": drum, "item": r.item, "received": 0, "laid": 0, "damaged": 0,
			                            "returned": 0, "places": {}, "last_date": None})
			qty_in, qty_out = r.qty_in * share, r.qty_out * share
			place = ("Warehouse", r.warehouse) if r.warehouse else ("Site", r.ug_site)
			row["places"][place] = row["places"].get(place, 0) + qty_in - qty_out
			if r.kind in ("Received", "Opening"):
				row["received"] += qty_in
			elif r.kind == "Consumed":
				row["laid"] += qty_out
			elif r.kind == "Damaged":
				row["damaged"] += qty_out
			elif r.kind == "Returned" and r.warehouse:
				row["returned"] += qty_in
			if r.date and (not row["last_date"] or r.date > row["last_date"]):
				row["last_date"] = r.date
	data = []
	for row in out.values():
		places = [(kind, name, flt(q, 3)) for (kind, name), q in row.pop("places").items() if flt(q, 3)]
		label = lambda kind, name: (((sites or {}).get(name) or {}).get("node_id") or name) if kind == "Site" else (name or _("(Not set)"))
		row.update({
			"balance": flt(sum(q for _k, _n, q in places), 3),
			"location_type": ", ".join(sorted({_(k) for k, _n, q in places if q > 0})) or _("Finished"),
			"location": ", ".join(f"{label(k, n)} ({q:g})" for k, n, q in places),
			"received": flt(row["received"], 3), "laid": flt(row["laid"], 3), "damaged": flt(row["damaged"], 3),
			"returned": flt(row["returned"], 3),
			"places": [{"type": k, "name": n, "qty": q} for k, n, q in places],
		})
		data.append(row)
	return sorted(data, key=lambda x: (x["item"] or "", x["cable_id"]))


def site_done(site):
	"""(done, date) - a site whose work is over: Completed / Truncated, or handed over."""
	done = site.final_ug_status in ("Completed", "Truncated") or site.handover_status == "Handed Over"
	if not done:
		return False, None
	# 2026-12-12: FTV date dropped (FTV removed from the UG flow)
	date = site.handover_date or site.clock_off_date or site.atc_date or site.modified
	return True, getdate(date)


def return_due(rows=None, site_filters=None):
	"""Material still lying at sites whose work is over: per site and item, with days since completion."""
	meta = item_meta()
	limit = cint(get_setting("return_due_days"))
	sites = {
		s.name: s
		for s in frappe.get_all("UG Site", filters=site_filters or {}, limit_page_length=0,
		                        fields=["name", "node_id", "node_name", "zone", "execution_vendor", "pm_user", "vendor_user",
		                                "final_ug_status", "handover_status", "handover_date", "clock_off_date",
		                                "atc_date", "modified"])
	}
	held = {}
	for r in rows if rows is not None else movements():
		if r.warehouse or r.ug_site not in sites:
			continue
		held[(r.ug_site, r.item)] = held.get((r.ug_site, r.item), 0) + r.qty_in - r.qty_out
	today_ = getdate(frappe.utils.today())
	data = []
	for (name, item), qty in held.items():
		site = sites[name]
		done, date = site_done(site)
		if not done or flt(qty, 3) <= 0:
			continue
		days = (today_ - date).days
		rate = flt((meta.get(item) or {}).get("rate"))
		data.append({"site": name, "node_id": site.node_id, "node_name": site.node_name, "zone": site.zone,
		             "vendor": site.execution_vendor, "pm_user": site.pm_user, "vendor_user": site.vendor_user,
		             "item": item, "uom": (meta.get(item) or {}).get("uom"), "qty": flt(qty, 3), "rate": rate,
		             "value": flt(qty * rate, 2), "done_on": str(date), "days": days, "overdue": int(days > limit)})
	return sorted(data, key=lambda x: -x["days"])


def low_stock(rows=None):
	"""Materials whose total warehouse stock is below their Minimum Stock."""
	meta = item_meta()
	stock = {}
	for r in rows if rows is not None else movements():
		if r.warehouse:
			stock[r.item] = stock.get(r.item, 0) + r.qty_in - r.qty_out
	return [
		{"item": name, "uom": m.get("uom"), "min_stock": flt(m.get("min_stock"), 3), "stock": flt(stock.get(name, 0), 3),
		 "short": flt(flt(m.get("min_stock")) - stock.get(name, 0), 3)}
		for name, m in sorted(meta.items())
		if flt(m.get("min_stock")) > 0 and flt(stock.get(name, 0), 3) < flt(m.get("min_stock"), 3)
	]


# ------------------------------------------------------------ Project Manager-wise material
# 2026-11-24: what each Project Manager has already taken: material sent to his sites (Outward), used there
# (Cable Laid / Consumption), damaged, returned to the store, and what is still lying with him. Shown on the
# Material Request and Outward forms when a site is picked, and in the "PM Material Ledger" report, so the
# store gives the next lot knowing what the PM already holds.
def material_by_site(sites, to_date=None):
	"""{(site, item): row} from the movements at the given sites."""
	out = {}
	for r in movements(to_date=to_date):
		if not r.ug_site or r.ug_site not in sites:
			continue
		row = out.setdefault((r.ug_site, r.item), frappe._dict(
			ug_site=r.ug_site, item=r.item, issued=0, consumed=0, damaged=0, returned=0, adjusted=0, in_hand=0, last_issue=None))
		if r.kind in ("Dispatched", "Transfer") and r.qty_in:
			row.issued += r.qty_in
			if r.date and (not row.last_issue or r.date > row.last_issue):
				row.last_issue = r.date
		elif r.kind in ("Returned", "Transfer") and r.qty_out:
			row.returned += r.qty_out
		elif r.kind == "Consumed":
			row.consumed += r.qty_out - r.qty_in
		elif r.kind == "Damaged":
			row.damaged += r.qty_out - r.qty_in
		else:
			row.adjusted += r.qty_in - r.qty_out
		row.in_hand += r.qty_in - r.qty_out
	for row in out.values():
		for k in ("issued", "consumed", "damaged", "returned", "adjusted", "in_hand"):
			row[k] = flt(row[k], 3)
	return out


def pm_sites(project_manager=None, zone=None, use_permissions=False):
	"""{site: site row} of one Project Manager (or of all, project_manager None); the report goes through
	the user's permissions, the form card does not (the store sees all of the PM's sites)."""
	filters = {"is_mobilization": 0}
	if project_manager:
		filters["project_manager"] = project_manager
	if zone:
		filters["zone"] = zone
	return {s.name: s for s in (frappe.get_list if use_permissions else frappe.get_all)(
		"UG Site", filters=filters, limit_page_length=0,
		fields=["name", "job_id", "node_id", "node_name", "project_manager", "final_ug_status", "zone"])}


@frappe.whitelist()
def pm_material(site=None, project_manager=None):
	"""Material already with the Project Manager of a site (all his sites): per item issued / used / damaged /
	returned / in hand, and the sites still holding material."""
	frappe.has_permission("UG Site", "read", throw=True)
	if site and not project_manager:
		frappe.has_permission("UG Site", "read", site, throw=True)
		project_manager = frappe.db.get_value("UG Site", site, "project_manager")
	if not project_manager:
		return {"project_manager": None}
	sites = pm_sites(project_manager)
	meta = item_meta()
	items, by_site = {}, {}
	for (s, item), r in material_by_site(sites).items():
		t = items.setdefault(item, frappe._dict(item=item, uom=(meta.get(item) or {}).get("uom"), issued=0, consumed=0,
		                                        damaged=0, returned=0, in_hand=0, last_issue=None, sites=0))
		for k in ("issued", "consumed", "damaged", "returned", "in_hand"):
			t[k] = flt(t[k] + r[k], 3)
		if r.last_issue and (not t.last_issue or r.last_issue > t.last_issue):
			t.last_issue = r.last_issue
		if r.in_hand > 0:
			t.sites += 1
			info = sites[s]
			b = by_site.setdefault(s, {"ug_site": s, "job_id": info.job_id, "node_name": info.node_name,
			                            "status": info.final_ug_status, "items": []})
			b["items"].append({"item": item, "qty": r.in_hand})
	# 2026-11-24: + the PM's own warehouse (left-over released from his finished sites, free for the next site)
	from underground.erp_stock import stock_enabled

	free = {}
	if stock_enabled():
		from underground.pm_stock import pm_free_stock

		free = pm_free_stock(project_manager)
	for item, qty in free.items():
		items.setdefault(item, frappe._dict(item=item, uom=(meta.get(item) or {}).get("uom"), issued=0, consumed=0,
		                                    damaged=0, returned=0, in_hand=0, last_issue=None, sites=0))
	for t in items.values():
		t.free = flt(free.get(t.item), 3)
		t.with_pm = flt(t.in_hand + t.free, 3)
	return {
		"project_manager": project_manager,
		"site_count": len(sites),
		"active_sites": sum(1 for s in sites.values() if s.final_ug_status == "Active"),
		"items": sorted(items.values(), key=lambda r: -r.issued),
		"holding": sorted(by_site.values(), key=lambda b: (b["ug_site"] != site, b["ug_site"])),
		"current": site,
	}
