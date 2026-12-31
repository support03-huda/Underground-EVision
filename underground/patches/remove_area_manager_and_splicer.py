# Last edited: 2026-11-04
# Copyright (c) 2026, huda and contributors
"""Meeting of 3 Nov 2026: the client has no Area Managers or Splicers. Sites now go to a Project
Manager, a Supervisor and a Vendor, so the UG Splicer master and the two roles are removed."""

import frappe

OLD_ROLES = ("UG Area Manager", "UG Splicer")


def execute():
	frappe.delete_doc("DocType", "UG Splicer", ignore_missing=True, force=True)
	for role in OLD_ROLES:
		frappe.db.delete("Has Role", {"role": role})
		frappe.db.delete("Custom DocPerm", {"role": role})
		frappe.delete_doc("Role", role, ignore_missing=True, force=True)
	# Area Managers become Supervisors: they did the field follow-up the Supervisor now does.
	if frappe.db.exists("DocType", "UG Employee"):  # 2026-12-31: UG Employee removed later
		frappe.db.set_value("UG Employee", {"designation": "Area Manager"}, "designation", "Supervisor")  # 2026-12-31
	# Sites made before the Project Manager / Vendor approval already have them at work.
	site = frappe.qb.DocType("UG Site")
	for field, prefix in (("project_manager", "pm"), ("execution_vendor", "vendor")):
		status = site[f"{prefix}_approval_status"]
		(
			frappe.qb.update(site)
			.set(status, "In Progress")
			.where(site[field].isnotnull() & (site[field] != "") & (status.isnull() | (status == "")))
			.run()
		)
	# The vendor's login now comes from the execution vendor (it came from the splicing vendor).
	frappe.db.sql(
		"""update `tabUG Site` s left join `tabUG Vendor` v on v.name = s.execution_vendor
		set s.vendor_user = v.user"""
	)
	for doctype in ("ROW Application", "UG Daily Progress", "UG Punch Point", "UG Material Request"):
		frappe.db.sql(
			f"""update `tab{doctype}` d join `tabUG Site` s on s.name = d.ug_site
			set d.vendor_user = s.vendor_user, d.supervisor_user = s.supervisor_user"""
		)
