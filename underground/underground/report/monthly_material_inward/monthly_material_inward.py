# Last edited: 2026-11-28
# Copyright (c) 2026, huda and contributors
"""2026-11-28: Monthly Material Inward - month x material: inward entries, qty and length (km) of the Material
Receipts into our stores (opening stock and cancelled / returned inwards left out), like the client's
"Monthly Inward Report" sheet."""

import frappe
from frappe import _
from frappe.utils import flt, getdate

from underground.inventory import item_meta


def execute(filters=None):
	f = frappe._dict(filters or {})
	conditions = ["se.docstatus = 1", "se.purpose = 'Material Receipt'", "ifnull(se.ug_purpose, '') != 'Opening'",
	              "ifnull(se.ug_inward_status, 'Received') = 'Received'"]
	values = {}
	for key, cond in (("from_date", "se.posting_date >= %(from_date)s"), ("to_date", "se.posting_date <= %(to_date)s"),
	                  ("item", "d.item_code = %(item)s"), ("warehouse", "d.t_warehouse = %(warehouse)s")):
		if f.get(key):
			conditions.append(cond)
			values[key] = f.get(key)
	rows = frappe.db.sql(f"""select date_format(se.posting_date, '%%Y-%%m-01') as month, d.item_code as item,
			count(distinct se.name) as entries, sum(d.transfer_qty) as qty
		from `tabStock Entry` se join `tabStock Entry Detail` d on d.parent = se.name
		where {' and '.join(conditions)}
		group by month, d.item_code order by month, d.item_code""", values, as_dict=True)
	meta = item_meta()
	metres = ("mtr", "mtrs", "m", "meter", "metre", "meters", "metres")
	data = []
	for r in rows:
		uom = (meta.get(r.item) or {}).get("uom") or ""
		km = flt(r.qty) / 1000 if uom.lower() in metres else (flt(r.qty) if uom.lower() in ("km", "kms") else None)
		data.append({"month": getdate(r.month), "item": r.item, "uom": uom, "entries": r.entries, "qty": flt(r.qty, 3),
		             "km": flt(km, 3) if km is not None else None})
	columns = [
		{"fieldname": "month", "label": _("Month"), "fieldtype": "Date", "width": 110},
		{"fieldname": "item", "label": _("Material"), "fieldtype": "Link", "options": "UG Material Item", "width": 160},
		{"fieldname": "uom", "label": _("UOM"), "fieldtype": "Data", "width": 70},
		{"fieldname": "entries", "label": _("Inward Entries"), "fieldtype": "Int", "width": 110},
		{"fieldname": "qty", "label": _("Inward Qty"), "fieldtype": "Float", "width": 120},
		{"fieldname": "km", "label": _("Length (Km)"), "fieldtype": "Float", "width": 110},
	]
	months = sorted({d["month"] for d in data})
	chart = None
	if months:
		chart = {"data": {"labels": [m.strftime("%b %y") for m in months],
		                  "datasets": [{"name": _("Inward Entries"), "values": [sum(d["entries"] for d in data if d["month"] == m)
		                                                                       for m in months]}]},
		         "type": "bar", "colors": ["#2a78d6"]}
	return columns, data, None, chart
