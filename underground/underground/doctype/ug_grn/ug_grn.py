# Last edited: 2026-11-28
# Copyright (c) 2026, huda and contributors
"""UG GRN — Inward: material received at a warehouse (from Airtel or another supplier).

Steps: Material received (Draft) → PO / Challan verified + Physical quantity checked → Verified →
Approved & Posted (stock goes in) — or Rejected. Only Posted GRNs count:
- lines made from a Material Order fill that order's Received Qty, drum numbers and dates, so the
  stock comes in through the order (underground.inventory reads the order);
- lines without an order come into the warehouse directly from the GRN."""

import frappe

from underground.utils import can
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate, today

# 2026-11-28: approver roles from UG Settings -> Who Can Do What (roles_grn_approver)


class UGGRN(Document):
	def validate(self):
		self.lock_posted()
		for row in self.items:
			row.cable_id = "\n".join(d.strip() for d in (row.cable_id or "").replace(",", "\n").splitlines() if d.strip()) or None
			# 2026-11-23: accepted left blank (import / API / no rejection) means all of the received qty is accepted
			if not flt(row.accepted_qty) and not row.rejection_reason:
				row.accepted_qty = flt(row.received_qty)
			if flt(row.received_qty) < 0 or flt(row.accepted_qty) < 0:
				frappe.throw(_("Row {0}: quantities cannot be negative.").format(row.idx))
			if flt(row.accepted_qty) > flt(row.received_qty):
				frappe.throw(_("Row {0}: accepted {1} is more than received {2}.").format(
					row.idx, flt(row.accepted_qty), flt(row.received_qty)))
			row.rejected_qty = flt(flt(row.received_qty) - flt(row.accepted_qty), 3)
		lines = [row for row in self.items if flt(row.ordered_qty)]
		self.grn_completed = int(bool(lines) and all(flt(r.received_qty) >= flt(r.ordered_qty) for r in lines))

	def lock_posted(self):
		previous = self.get_doc_before_save()
		if not previous or previous.grn_status != "Posted" or self.grn_status != "Posted":
			return
		before = [(r.item, flt(r.accepted_qty), r.cable_id) for r in previous.items]
		now = [(r.item, flt(r.accepted_qty), (r.cable_id or "").strip() or None) for r in self.items]
		if before != now or previous.warehouse != self.warehouse:
			frappe.throw(_("This GRN is posted to stock; it cannot be changed. Reject it and make a new one."))

	def on_update(self):
		sync_orders({self.material_order} | {o for o in [self.get_doc_before_save() and self.get_doc_before_save().material_order] if o})

	def on_trash(self):
		if self.grn_status == "Posted" and not can("roles_grn_approver"):
			frappe.throw(_("A posted GRN can be deleted only by the Material Team."))

	def after_delete(self):
		sync_orders({self.material_order})


def get_grn(name, ptype="write"):
	doc = frappe.get_doc("UG GRN", name)
	doc.check_permission(ptype)
	return doc


@frappe.whitelist()
def verify(name):
	doc = get_grn(name)
	if doc.grn_status != "Draft":
		frappe.throw(_("This GRN is already {0}.").format(_(doc.grn_status)))
	missing = [label for field, label in (("po_challan_verified", _("PO / Challan Verified")),
	                                      ("quantity_checked", _("Physical Quantity Checked"))) if not doc.get(field)]
	if missing:
		frappe.throw(_("Tick first: {0}.").format(", ".join(missing)))
	doc.grn_status = "Verified"
	doc.verified_by = frappe.session.user
	doc.save()
	return doc.grn_status


@frappe.whitelist()
def post(name):
	"""Approve the GRN and post the accepted quantities to stock."""
	if not can("roles_grn_approver"):
		frappe.throw(_("Only the Material Team approves and posts a GRN."), frappe.PermissionError)
	doc = get_grn(name)
	if doc.grn_status != "Verified":
		frappe.throw(_("Verify the GRN before posting it."))
	if not any(flt(r.accepted_qty) for r in doc.items):
		frappe.throw(_("Nothing is accepted on this GRN."))
	doc.grn_status = "Posted"
	doc.approved_by = frappe.session.user
	doc.approved_on = today()
	doc.save()
	return doc.grn_status


@frappe.whitelist()
def reject(name, reason):
	doc = get_grn(name)
	if doc.grn_status == "Posted" and not can("roles_grn_approver"):
		frappe.throw(_("A posted GRN can be rejected only by the Material Team."), frappe.PermissionError)
	reason = (reason or "").strip()
	if not reason:
		frappe.throw(_("Give the reason."))
	doc.grn_status = "Rejected"
	doc.remarks = "\n".join(filter(None, [doc.remarks, _("Rejected: {0}").format(reason)]))
	doc.flags.ignore_lock = True
	doc.save()
	return doc.grn_status


@frappe.whitelist()
def get_order_items(material_order):
	"""Lines of a Material Order still to receive, for a new GRN."""
	order = frappe.get_doc("UG Material Order", material_order)
	order.check_permission("read")
	received = received_by_order_line(material_order)
	out = []
	for row in order.items:
		pending = flt(row.ordered_qty) - flt(received.get(row.name, 0))
		if pending <= 0:
			continue
		out.append({"item": row.item, "ordered_qty": flt(row.ordered_qty), "received_qty": pending, "accepted_qty": pending,
		            "ug_site": row.ug_site, "order_item": row.name, "uom": row.uom})
	return {"items": out, "warehouse": order.warehouse, "challan": order.delivery_challan_no}


def received_by_order_line(material_order, posted_only=True):
	rows = frappe.db.sql(
		"""select i.order_item, sum(i.accepted_qty) from `tabUG GRN Item` i join `tabUG GRN` g on g.name = i.parent
		where i.parenttype = 'UG GRN' and g.material_order = %s and ifnull(i.order_item, '') != ''
		{} group by i.order_item""".format("and g.grn_status = 'Posted'" if posted_only else ""),
		material_order,
	)
	return {k: flt(v) for k, v in rows}


def sync_orders(orders):
	"""Received Qty, drum numbers, warehouse and dates of Material Order lines from their posted GRNs."""
	for order_name in filter(None, orders):
		if not frappe.db.exists("UG Material Order", order_name):
			continue
		grns = frappe.get_all("UG GRN", filters={"material_order": order_name, "grn_status": "Posted"},
		                      fields=["name", "received_date", "warehouse", "invoice_no"], order_by="received_date asc")
		has_grn = frappe.db.sql(
			"""select distinct i.order_item from `tabUG GRN Item` i join `tabUG GRN` g on g.name = i.parent
			where g.material_order = %s and ifnull(i.order_item, '') != ''""", order_name)
		lines_with_grn = {r[0] for r in has_grn}
		if not lines_with_grn:
			continue
		by_name = {g.name: g for g in grns}
		rows = frappe.get_all("UG GRN Item", filters={"parent": ["in", list(by_name) or [""]], "parenttype": "UG GRN"},
		                      fields=["parent", "order_item", "accepted_qty", "cable_id"])
		order = frappe.get_doc("UG Material Order", order_name)
		for line in order.items:
			if line.name not in lines_with_grn:
				continue
			mine = [r for r in rows if r.order_item == line.name]
			line.received_qty = flt(sum(flt(r.accepted_qty) for r in mine), 3)
			drums = []
			for r in mine:
				drums += [d.strip() for d in (r.cable_id or "").splitlines() if d.strip()]
			line.cable_id = "\n".join(dict.fromkeys(drums)) or line.cable_id
			if mine:
				last = by_name[mine[-1].parent]
				line.delivery_date = last.received_date
				line.warehouse = last.warehouse or line.warehouse
		if grns:
			order.material_received_date = order.material_received_date or grns[0].received_date
			order.delivery_challan_no = ", ".join(dict.fromkeys(g.invoice_no for g in grns if g.invoice_no))[:140] or order.delivery_challan_no
		order.flags.ignore_permissions = True
		order.save()
