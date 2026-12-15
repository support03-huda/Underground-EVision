# Last edited: 2026-12-15  (new: ROW flow - ROW Manager role, payment purposes, existing ROW rows onto the new statuses)
"""2026-12-15: user's ask - the client's ROW flow (ROW_update.docx).

- Role "UG ROW Manager" (UG Settings -> Who Can Do What -> ROW Budget / Payment Requests), given to the
  "ROW & ATC Manager" designation (user: ROW & ATC Manager is the ROW Manager) and to its people now.
- The starting purposes of a ROW payment request (from the document's example); SD / BG are refundable and kept out
  of the budget. Change them in UG ROW Payment Purpose.
- Existing ROW rows get the new statuses from what they already have (application PDF -> Applied, demand note /
  payment dates -> its status, permission letter -> Received), then every site recalculates ageing / SLA / totals."""

import frappe

ROLE = "UG ROW Manager"  # 2026-12-15
DESIGNATION = "ROW & ATC Manager"  # 2026-12-15: the ROW Manager (user)
PURPOSES = [  # 2026-12-15: (purpose, counts against the budget, refundable)
	("Application Charges", 1, 0), ("Permission Charges", 1, 0), ("Restoration Charges", 1, 0),
	("Additional ROW Charges", 1, 0), ("Security Deposit", 0, 1), ("Bank Guarantee", 0, 1),
]


def execute():
	for dt in ("ug_row_payment_purpose", "ug_row_budget_line", "ug_row_budget", "ug_row_payment_request",
	           "ug_row_budget_extension", "ug_site_row_authority", "ug_site", "ug_settings", "row_authority_type"):
		frappe.reload_doc("underground", "doctype", dt)  # 2026-12-15: new / changed doctypes before using them
	if not frappe.db.exists("Role", ROLE):
		frappe.get_doc({"doctype": "Role", "role_name": ROLE, "desk_access": 1}).insert(ignore_permissions=True)
	if frappe.db.exists("UG Designation", DESIGNATION):
		d = frappe.get_doc("UG Designation", DESIGNATION)
		if ROLE not in [r.role for r in d.roles]:
			d.append("roles", {"role": ROLE})
			d.save(ignore_permissions=True)
	for user in frappe.get_all("Employee", filters={"ug_designation": DESIGNATION, "user_id": ["is", "set"]}, pluck="user_id"):
		u = frappe.get_doc("User", user)
		if ROLE not in [r.role for r in u.roles]:
			u.add_roles(ROLE)  # 2026-12-15: people already in the designation
	for purpose, counts, refundable in PURPOSES:
		if not frappe.db.exists("UG ROW Payment Purpose", purpose):
			frappe.get_doc({"doctype": "UG ROW Payment Purpose", "purpose": purpose, "counts_against_budget": counts,
			                "refundable": refundable}).insert(ignore_permissions=True)
	t = "`tabUG Site ROW Authority`"
	frappe.db.sql(f"update {t} set application_status='Applied' where ifnull(application_pdf,'')!='' "
	              "and ifnull(application_status,'') in ('','Not Applied')")
	frappe.db.sql(f"update {t} set permission_status='Received' where permission_received=1")
	frappe.db.sql(f"update {t} set payment_required=1 where demand_note_paid_date is not null")
	from underground.underground.doctype.ug_site.ug_site import refresh_site

	for site in frappe.get_all("UG Site", pluck="name"):  # 2026-12-15: statuses, ageing / SLA, totals
		refresh_site(site)
