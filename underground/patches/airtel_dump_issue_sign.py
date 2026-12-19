# Last edited: 2026-11-28
import frappe
from frappe.utils import flt


def execute():
	"""2026-11-28: Airtel dump rows imported before the fix added negative issues to receipts: recompute the net qty."""
	from underground.challan import to_item_qty

	groups = dict(frappe.get_all("UG Material Item", fields=["name", "item_group"], as_list=True))
	for r in frappe.get_all("UG Airtel Material Txn", fields=["name", "receipt_qty", "issue_qty", "item", "uom"]):
		receipt, issue = abs(flt(r.receipt_qty)), abs(flt(r.issue_qty))
		net = to_item_qty(receipt - issue, None, r.uom, groups.get(r.item))
		frappe.db.set_value("UG Airtel Material Txn", r.name, {"receipt_qty": receipt, "issue_qty": issue, "qty": flt(net, 3)},
		                    update_modified=False)
