# Last edited: 2026-12-12
"""2026-12-12: ROW Application removed (user) - the documents live on the site's ROW table. Before the doctype goes, each
application's permission letter, demand note / SD-BG PDFs and demand-note dates are copied onto its ROW table row (only
into empty boxes). Then the doctype, its BG renewal table, the ROW Payment Dashboard report and the saved list views go,
and the sites' ROW status is worked out again from the ROW tables."""

import frappe


def execute():
	if frappe.db.table_exists("ROW Application"):
		copy_documents()
	for doctype, name in (("Report", "ROW Payment Dashboard"), ("DocType", "ROW Application"), ("DocType", "UG BG Renewal")):
		if frappe.db.exists(doctype, name):
			frappe.delete_doc(doctype, name, force=True, ignore_permissions=True, ignore_missing=True)
	frappe.db.delete("List Filter", {"reference_doctype": "ROW Application"})
	# migrate may already have removed the DocType records (orphans) while their tables stay: drop them
	for table in ("ROW Application", "UG BG Renewal"):
		frappe.db.sql_ddl(f"drop table if exists `tab{table}`")

	from underground.underground.doctype.ug_site.ug_site import refresh_site

	for site in frappe.get_all("UG Site ROW Authority", filters={"parenttype": "UG Site"}, pluck="parent", distinct=True):
		refresh_site(site)


def copy_documents():
	child = "UG Site ROW Authority"
	linked = frappe.db.has_column(child, "row_application")
	apps = frappe.db.sql("""select name, ug_site, authority_type, row_authority, application_pdf, demand_note_pdf, sd_bg_pdf,
		permission_letter, permission_status, demand_note_date, payment_date from `tabROW Application`
		where ifnull(ug_site, '') != ''""", as_dict=True)
	for app in apps:
		rows = frappe.get_all(child, filters={"parenttype": "UG Site", "parent": app.ug_site},
		                      fields=["name", "authority_type", "row_authority", *(["row_application"] if linked else []),
		                              "application_pdf", "demand_note_pdf", "sd_bg_pdf", "permission_letter",
		                              "demand_note_received_date", "demand_note_paid_date"], order_by="idx")
		row = next((r for r in rows if linked and r.row_application == app.name), None) or next(
			(r for r in rows if r.authority_type == app.authority_type
			 and (not r.row_authority or not app.row_authority or r.row_authority == app.row_authority)), None)
		if not row:
			continue
		values = {
			"application_pdf": app.application_pdf, "demand_note_pdf": app.demand_note_pdf, "sd_bg_pdf": app.sd_bg_pdf,
			"permission_letter": app.permission_letter,
			"demand_note_received_date": app.demand_note_date, "demand_note_paid_date": app.payment_date,
		}
		values = {k: v for k, v in values.items() if v and not row.get(k)}
		if values.get("permission_letter") or row.permission_letter:
			values["permission_received"] = 1
		if values:
			frappe.db.set_value(child, row.name, values, update_modified=False)
