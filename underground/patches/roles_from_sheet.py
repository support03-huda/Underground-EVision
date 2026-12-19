# Last edited: 2026-12-02
# Copyright (c) 2026, huda and contributors
"""2026-12-01: the UG roles become the 10 roles of the client's role sheet (Roles_visibility.docx). Old roles are
renamed / merged into the new ones, so every user, permission row and "Who Can Do What" list follows by itself:

	Back Office -> MIS                     ATC Manager, ROW Team -> FF1 ATC
	Material Team, Warehouse -> Material   Supervisor -> Execution Team (Survey Team, Execution Team stay)
	Billing -> Billing Invoicing           Billing Approver -> CFO
	Management -> Management Representative            (new: COO, Accounts, Group Director, Group Advisor;
	                                                    kept: Project Manager, Survey / Execution Team, Vendor, Admin)

Runs before the doctypes are synced (pre_model_sync); before_migrate has already made the new roles, so the old
ones are merged into them."""

import frappe

RENAMES = [
	("UG Back Office", "UG MIS"),
	("UG ATC Manager", "UG FF1 ATC"),
	("UG ROW Team", "UG FF1 ATC"),
	("UG Material Team", "UG Material"),
	("UG Warehouse", "UG Material"),
	("UG Supervisor", "UG Execution Team"),
	("UG Site Team", "UG Execution Team"),  # an interim name, if a site ever had it
	("UG Billing Approver", "UG CFO"),
	("UG Billing", "UG Billing Invoicing"),
	("UG Management", "UG Management Representative"),
]


def execute():
	for old, new in RENAMES:
		if not frappe.db.exists("Role", old):
			continue
		# 2026-12-02: the model's rename_doc (frappe.rename_doc takes no ignore_permissions)
		from frappe.model.rename_doc import rename_doc

		rename_doc(doctype="Role", old=old, new=new, merge=bool(frappe.db.exists("Role", new)), force=True,
		           ignore_permissions=True, show_alert=False, rebuild_search=False)
		frappe.db.set_value("Role", new, "role_name", new, update_modified=False)

	# rows that became doubles after two old roles merged into one
	frappe.db.sql("""delete a from `tabHas Role` a join `tabHas Role` b
		on a.parent = b.parent and a.parenttype = b.parenttype and a.role = b.role and a.name > b.name""")
	frappe.db.sql("""delete a from `tabCustom DocPerm` a join `tabCustom DocPerm` b
		on a.parent = b.parent and a.role = b.role and a.permlevel = b.permlevel and a.if_owner = b.if_owner
		and a.name > b.name""")

	# "Who Can Do What" lists start again from the sheet's defaults (stored by after_migrate)
	if frappe.db.table_exists("UG Role Item"):
		frappe.db.delete("UG Role Item", {"parent": "UG Settings", "parenttype": "UG Settings"})
	frappe.clear_cache()
