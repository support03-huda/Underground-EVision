# Last edited: 2026-11-27
# Copyright (c) 2026, huda and contributors
"""2026-11-27: what was filled from a document goes with it.

1. An attachment that fills fields (site KMZ, Post-Survey KMZ, PO, Mobilization PO, ROW portal PDF) is
   cleared: the fields it filled are cleared too.
2. A UG Site is deleted: its own records go with it (its Airtel PO when no other site is on it, ROW,
   Daily Progress, Punch Points, certificates, material requests, Site Commercial, drafts, its ERPNext
   project and warehouse when empty). Anything with money or stock posted (submitted invoice, vendor
   payment, payment receipt, stock entry) stops the delete: cancel those first."""

import frappe
from frappe import _

# 2026-11-27: fields filled by reading the pre-survey KMZ (UG Site.fill_from_kmz)
KMZ_FIELDS = ("kmz_type", "kmz_start_latitude", "kmz_start_longitude", "kmz_latitude", "kmz_longitude",
              "kmz_tapping_point", "kmz_tapping_distance", "kmz_route_length", "kmz_existing_route_length", "kmz_map",
              "kmz_received", "kmz_received_date", "kmz_received_from")
# fields filled by reading the Post-Survey KMZ (UG Site.fill_from_post_survey_kmz)
POST_KMZ_FIELDS = ("survey_start_latitude", "survey_start_longitude", "survey_latitude", "survey_longitude",
                   "kmz_post_survey", "post_survey_kmz_map", "survey_length")
# fields filled from the first PO PDF (create_sites_from_po); PO Number stays (mandatory)
PO_FIELDS = ("po_rev_no", "po_rev_date", "po_start_date", "po_end_date", "nfa_no")


def cleared(doc, field):
	"""The field had a file before this save and is empty now."""
	before = doc.get_doc_before_save()
	return bool(before and before.get(field) and not doc.get(field))


def clear(doc, fields):
	for f in fields:
		df = doc.meta.get_field(f)
		if df:
			doc.set(f, [] if df.fieldtype in ("Table", "Table MultiSelect") else None)


# ---------------------------------------------------------------- 1. cleared attachments
def site_attachments(doc):
	"""2026-11-27 (UG Site validate, first): clear what each removed file had filled."""
	if doc.is_new():
		return
	before = doc.get_doc_before_save()
	notes = []
	if cleared(doc, "kmz_file"):
		clear(doc, KMZ_FIELDS)
		if doc.get("route_from_kmz"):  # 2026-11-27: the Route Name read from that KMZ goes too
			clear(doc, ("route", "route_from_kmz"))
			doc.flags.route_from_kmz = True
		notes.append(_("KMZ"))
	if cleared(doc, "post_survey_kmz"):
		clear(doc, POST_KMZ_FIELDS)
		notes.append(_("Post-Survey KMZ"))
	if cleared(doc, "mo_po_copy"):
		from underground.underground.doctype.ug_site.ug_site import MO_FIELDS

		clear(doc, MO_FIELDS)
		for row in [r for r in doc.po_history if r.po_type == "Mobilization" and r.po_copy == before.mo_po_copy]:
			doc.remove(row)
		notes.append(_("Mobilization PO"))
	if cleared(doc, "po_copy"):
		if frappe.utils.cint(doc.revised_po_count):
			frappe.throw(_("This site has revised POs: the first PO cannot be removed."))
		clear(doc, PO_FIELDS + ("po_lines",))
		for row in [r for r in doc.po_history if r.po_copy == before.po_copy]:
			doc.remove(row)
		unlink_airtel_po(doc.name, before.po_copy)
		notes.append(_("PO (PO lines and dates)"))
	if notes:
		frappe.msgprint(_("Removed with the file: the details read from {0}.").format(", ".join(notes)),
		                indicator="orange", alert=True)


def row_portal_fields():
	"""The ROW Application fields the portal PDF fills (row_reader labels + fee lines)."""
	from underground.row_reader import LABELS

	fields = {f for _label, f in LABELS if not f.startswith("_")}
	return fields | {"fee_length_km", "fee_rate_per_km", "total_fee", "initial_fee", "initial_fee_percent",
	                 "balance_fee", "balance_fee_percent", "portal_check"}


def row_application_pdf(doc):
	"""2026-11-27 (ROW Application validate, first): portal PDF removed -> its portal fields cleared."""
	if not doc.is_new() and cleared(doc, "application_pdf"):
		clear(doc, row_portal_fields())
		frappe.msgprint(_("Portal application PDF removed: its details cleared."), indicator="orange", alert=True)


@frappe.whitelist()
def row_portal_field_list():
	"""For the form: the fields to clear when the portal PDF is removed before the first save."""
	return sorted(row_portal_fields())


# ---------------------------------------------------------------- 2. site deleted
def unlink_airtel_po(site, file_url=None):
	"""The site off its Airtel PO lines; an Airtel PO left with no site is deleted (with its PDF)."""
	parents = set(frappe.get_all("Airtel PO Line", filters={"ug_site": site}, pluck="parent"))
	if file_url:
		parents |= set(frappe.get_all("Airtel PO", filters={"po_file": file_url}, pluck="name")) \
			if frappe.get_meta("Airtel PO").has_field("po_file") else set()
	frappe.db.set_value("Airtel PO Line", {"ug_site": site}, "ug_site", None, update_modified=False)
	for po in parents:
		other = frappe.db.exists("Airtel PO Line", {"parent": po, "ug_site": ["is", "set"]}) or \
			frappe.db.exists("UG PO Line", {"airtel_po": po, "parent": ["!=", site]})
		if not other:
			frappe.delete_doc("Airtel PO", po, force=True, ignore_permissions=True)


def blockers(site):
	"""Posted money / stock on the site: these must be cancelled before the site can go."""
	found = []
	checks = [("UG Invoice", {"ug_site": site, "docstatus": 1}),
	          ("UG Vendor Payment", {"site": site, "docstatus": 1})]
	if frappe.db.exists("DocType", "Stock Entry") and frappe.get_meta("Stock Entry").has_field("ug_site"):
		checks.append(("Stock Entry", {"ug_site": site, "docstatus": 1}))
	for doctype, filters in checks:
		found += [f"{doctype} {n}" for n in frappe.get_all(doctype, filters=filters, pluck="name")]
	for parent in set(frappe.get_all("UG Payment Allocation", filters={"ug_site": site}, pluck="parent")):
		if frappe.db.get_value("UG Payment Receipt", parent, "docstatus") == 1:
			found.append(f"UG Payment Receipt {parent}")
	return found


def remove(doctype, filters):
	"""Delete every record of doctype matching filters (submitted ones cancelled first)."""
	if not frappe.db.exists("DocType", doctype):
		return
	field = next(iter(filters))
	if not frappe.get_meta(doctype).has_field(field):
		return
	for name in frappe.get_all(doctype, filters=filters, pluck="name"):
		if frappe.db.get_value(doctype, name, "docstatus") == 1:
			frappe.get_doc(doctype, name).cancel()
		frappe.delete_doc(doctype, name, force=True, ignore_permissions=True)


def site_on_trash(doc):
	"""2026-11-27 (UG Site on_trash): take the site's own records with it."""
	stop = blockers(doc.name)
	if stop:
		frappe.throw(_("Site {0} has posted money / stock. Cancel these first:").format(doc.name)
		             + "<br>• " + "<br>• ".join(stop), title=_("Cannot delete site"))
	frappe.flags.ug_deleting_site = doc.name  # linked records do not refresh the site being deleted
	try:
		unlink_airtel_po(doc.name, doc.po_copy)
		# money drafts / cancelled, then the site's own records
		remove("UG Vendor Payment", {"site": doc.name})
		remove("UG Vendor Commercial", {"site": doc.name})
		# draft receipts may cover other sites too: only this site's allocation rows go
		frappe.db.delete("UG Payment Allocation", {"ug_site": doc.name})
		remove("UG Invoice", {"ug_site": doc.name})
		for doctype in ("UG Billing Certificate", "UG Material Reco", "UG Punch Point", "UG Daily Progress",
		                "ROW Application", "UG Material Request"):
			remove(doctype, {"ug_site": doc.name})
		# ERPNext: draft / cancelled stock entries and material requests of the site
		remove("Stock Entry", {"ug_site": doc.name})
		remove("Material Request", {"ug_site": doc.name})
		# references that only point at the site
		for doctype, field in (("UG Airtel Material Txn", "ug_site"), ("Stock Entry", "ug_airtel_site"),
		                       ("UG Material Dispatch", "ug_site"), ("UG Material Dispatch Item", "ug_site"),
		                       ("UG Material Order Item", "ug_site"), ("UG GRN Item", "ug_site"),
		                       ("UG Stock Entry Item", "ug_site")):
			if frappe.db.exists("DocType", doctype) and frappe.get_meta(doctype).has_field(field):
				frappe.db.set_value(doctype, {field: doc.name}, field, None, update_modified=False)
		# the site's empty ERPNext warehouse and project
		for doctype, name in (("Warehouse", doc.get("erp_warehouse")), ("Project", doc.get("erp_project"))):
			if name and frappe.db.exists(doctype, name):
				try:
					frappe.db.savepoint("ug_site_trash")
					frappe.delete_doc(doctype, name, ignore_permissions=True)
				except Exception:
					frappe.db.rollback(save_point="ug_site_trash")
					frappe.clear_last_message()
					if doctype == "Warehouse":
						frappe.db.set_value("Warehouse", name, {"ug_site": None, "disabled": 1}, update_modified=False)
		frappe.db.set_value("UG Site", doc.name, {"erp_warehouse": None, "erp_project": None}, update_modified=False)
	finally:
		frappe.flags.ug_deleting_site = None
