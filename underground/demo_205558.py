# Last edited: 2026-11-23
# Copyright (c) 2026, huda and contributors
"""2026-11-23: a clean full-flow demo on the client's real Job 205558 (PATAS/KHADKIGAON, PO 10007949).

	bench --site ug.local execute underground.demo_205558.make_demo --kwargs "{'confirm': 'ug.local'}"

1. wipes the earlier test data (dev_reset: sites, POs, material, billing ...), masters stay
2. reads the real Airtel PO PDF and makes the UG Site from it, exactly like "Create Sites from PO" in the UI
3. attaches the ATC certificate, the Airtel reco approval mail and the client's own signed invoice
   (for comparing) to the site, so the tester can download them at the right step

Files: underground/demo_files/205558/ (split from the client's "BAL-UG-2627-06-Other Documents.pdf")."""

import os

import frappe

FOLDER = ("demo_files", "205558")
PO_FILE = "PO_10007949.pdf"
# 2026-11-23: the KMZ goes into the site's Pre-Survey KMZ field (attach_kmz), the rest into the sidebar
ATTACH = ["ATC_205558.pdf", "Reco_Approval_Mail_205558.pdf", "Reference_Signed_Invoice_BAL-UG-2627-06.pdf"]


def save_file(file_name, doctype=None, name=None):
	"""2026-11-23: a private File from the demo folder, attached to doctype/name when given."""
	# 2026-11-23: os.path.join, because get_app_path lower-cases each part and Linux file names are case-sensitive
	path = os.path.join(frappe.get_app_path("underground"), *FOLDER, file_name)
	with open(path, "rb") as f:
		content = f.read()
	file = frappe.get_doc({
		"doctype": "File",
		"file_name": file_name,
		"is_private": 1,
		"content": content,
		"attached_to_doctype": doctype,
		"attached_to_name": name,
	})
	file.flags.ignore_permissions = True
	file.insert()
	return file.file_url


def make_demo(confirm=None):
	from underground.dev_reset import reset_transactions
	from underground.underground.doctype.ug_site.ug_site import create_sites_from_po

	# 2026-11-23: same guard as dev_reset, so a live site is never wiped by mistake
	reset_transactions(confirm=confirm)

	# 2026-11-23: the PO goes in through the same code as the "Create Sites from PO" button
	po_url = save_file(PO_FILE)
	result = create_sites_from_po(po_url, po_receipt_date="2025-07-06")
	if not result.get("created"):
		frappe.throw(f"No site made from the PO: {result}")
	site = result["created"][0]["name"]

	for file_name in ATTACH:
		save_file(file_name, "UG Site", site)
	frappe.db.commit()
	# 2026-11-23: the KMZ is read in the same run (route, tapping point, map)
	attach_kmz()

	doc = frappe.get_doc("UG Site", site)
	print(f"UG Site {site} made from PO {result['po_number']}")
	print(f"  Node: {doc.node_id} | CWIP: {doc.cwip_id} | Work Type: {doc.work_type} | Stage: {doc.get('current_stage')}")
	for line in doc.po_lines:
		print(f"  PO line {line.line_item}: {line.item_code} {line.qty:g} {line.uom} x {line.rate:g} = {line.qty * line.rate:,.0f}")
	print("  Attached:", ", ".join(ATTACH))
	return site



def check_po():
	"""2026-11-23: what the server's PO reader makes of the demo PO PDF."""
	import pypdf

	from underground.po_reader import parse_po_pdf

	with open(os.path.join(frappe.get_app_path("underground"), *FOLDER, PO_FILE), "rb") as f:
		data = parse_po_pdf(f.read())
	print("pypdf", pypdf.__version__)
	print({k: v for k, v in data.items() if k != "lines"})
	print(data["lines"])


def attach_kmz():
	"""2026-11-23: puts the demo KMZ in the site's Pre-Survey KMZ field and saves, so the site reads it
	(route, tapping point, map) the same way as an upload on the form.

	bench --site ug.local execute underground.demo_205558.attach_kmz"""
	site = frappe.db.get_value("UG Site", {"node_id": "PATAS/KHADKIGAON"}, "name")
	if not site:
		frappe.throw("No UG Site with Node PATAS/KHADKIGAON: run make_demo first.")
	doc = frappe.get_doc("UG Site", site)
	doc.kmz_file = save_file("PATAS_KHADKIGAON_205558.kmz", "UG Site", site)
	doc.kmz_received_from = doc.kmz_received_from or "Airtel"
	doc.flags.ignore_permissions = True
	doc.save()
	frappe.db.commit()
	print(f"KMZ attached to {site}: {doc.kmz_type} | route {doc.kmz_route_length} m | tapping {doc.kmz_tapping_point}"
	      f" | tower {doc.kmz_latitude}, {doc.kmz_longitude} | node name {doc.node_name}")
