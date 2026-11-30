# Last edited: 2026-11-19
import frappe


def execute():
	"""Open Material Requests saved before To Send existed: To Send = Qty Needed."""
	if not frappe.db.has_column("UG Material Request Item", "net_qty"):
		return
	frappe.db.sql(
		"""update `tabUG Material Request Item` i join `tabUG Material Request` r on r.name = i.parent
		set i.net_qty = i.qty
		where i.parenttype = 'UG Material Request' and i.net_qty is null and r.status in ('Requested', 'Ordered')"""
	)
