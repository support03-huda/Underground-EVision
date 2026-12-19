# Last edited: 2026-11-28
import frappe
from frappe.utils import flt


def execute():
	"""2026-11-28: Airtel dump rows already imported get their movement (receipt / consumption / transfer / return)
	and receipt / issue in our unit."""
	from underground.challan import classify_movement, dump_settings, to_item_qty

	if not frappe.db.has_column("UG Airtel Material Txn", "movement"):
		return
	cfg = dump_settings()
	groups = dict(frappe.get_all("UG Material Item", fields=["name", "item_group"], as_list=True))
	for r in frappe.get_all("UG Airtel Material Txn", fields=["name", "receipt_qty", "issue_qty", "to_sub_inventory", "item", "uom"]):
		conv = lambda q: flt(to_item_qty(abs(flt(q)), None, r.uom, groups.get(r.item)), 3)  # noqa: E731
		frappe.db.set_value("UG Airtel Material Txn", r.name, {
			"movement": classify_movement(r.receipt_qty, r.issue_qty, r.to_sub_inventory, cfg),
			"receipt_converted": conv(r.receipt_qty), "issue_converted": conv(r.issue_qty)}, update_modified=False)
