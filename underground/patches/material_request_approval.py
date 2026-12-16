# Last edited: 2026-12-16  (submitted ones set Approved even when the column default filled Draft; new: Material Request approval fields; open drafts start as Draft)
"""2026-12-16: user's rule - a site's Material Request is approved by the material team (underground.material_approval).
Makes the approval fields on ERPNext's Material Request and marks the requests already there."""

import frappe


def execute():
	if not frappe.db.exists("DocType", "Material Request"):  # 2026-12-16: ERPNext not installed - nothing to do
		return
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	from underground.material_approval import APPROVED, CUSTOM_FIELDS, DRAFT

	create_custom_fields(CUSTOM_FIELDS, update=True)  # 2026-12-16: approval status / by / on / reason
	frappe.clear_cache(doctype="Material Request")
	# 2026-12-16: open drafts wait to be sent; requests already submitted count as approved
	frappe.db.sql("""update `tabMaterial Request` set ug_approval_status=%s
		where docstatus=0 and ifnull(ug_approval_status, '')=''""", DRAFT)
	# 2026-12-16: the new column is filled with its default (Draft) - submitted ones are set to Approved
	frappe.db.sql("""update `tabMaterial Request` set ug_approval_status=%s
		where docstatus=1 and ifnull(ug_approval_status, '') in ('', %s)""", (APPROVED, DRAFT))
