# Last edited: 2026-12-30  (status options set on the existing field too; new: Material Request PM Review step - status option, Checked by PM field, Survey Team may request)
"""2026-12-30: user - "the survey person requests material, it goes to the PM, the PM changes it if needed, then it goes to
the material person" (underground.material_approval). Adds the PM Review option and the Checked by PM field, and lets
the Survey Team make Material Requests (erp_stock.MATERIAL_PERMS)."""

import frappe


def execute():
	if not frappe.db.exists("DocType", "Material Request"):  # 2026-12-30: ERPNext not installed - nothing to do
		return
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	from underground.erp_stock import EDIT_FLAGS, MATERIAL_PERMS, set_role_perm
	from underground.material_approval import CUSTOM_FIELDS

	create_custom_fields(CUSTOM_FIELDS, update=True)  # 2026-12-30: + Checked by PM
	for field in CUSTOM_FIELDS["Material Request"]:  # 2026-12-30: the existing Approval Status kept its old options
		name = frappe.db.get_value("Custom Field", {"dt": "Material Request", "fieldname": field["fieldname"]})
		if name and field.get("options"):
			frappe.db.set_value("Custom Field", name, "options", field["options"])  # 2026-12-30: + PM Review
	roles = set(frappe.get_all("Role", pluck="name"))
	for role in MATERIAL_PERMS["Material Request"]["E"]:  # 2026-12-30: the Survey Team now included
		if role in roles:
			set_role_perm("Material Request", role, EDIT_FLAGS)
	frappe.clear_cache(doctype="Material Request")
