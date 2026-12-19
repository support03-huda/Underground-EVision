# Last edited: 2026-12-19  (new: starting list for Go to Site Material Tab Button On)
"""2026-12-19: user - "in material, every tab - outward, inward and everything - an option to go to the site's material tab".
Starting list for UG Settings -> Go to Site Material Tab Button On: the material forms that carry a UG Site; changed on the
settings screen afterwards."""

import frappe

START = ("Stock Entry", "Material Request", "UG Material Request", "UG Material Reco", "UG Material Dispatch",
         "UG Airtel Material Txn")  # 2026-12-19: outward / inward / consumption, requests, reco, dispatch, Airtel txn


def execute():
	frappe.reload_doc("underground", "doctype", "ug_settings")  # 2026-12-19: new field site_material_doctypes
	settings = frappe.get_single("UG Settings")
	if settings.get("site_material_doctypes"):  # 2026-12-19: already set - keep it
		return
	for doctype in START:
		if frappe.db.exists("DocType", doctype) and frappe.get_meta(doctype).has_field("ug_site"):  # 2026-12-19: has a site
			settings.append("site_material_doctypes", {"doc_type": doctype})
	settings.flags.ignore_mandatory = True
	settings.save(ignore_permissions=True)
