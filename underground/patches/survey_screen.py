# Last edited: 2026-11-05
"""Survey screen from the 03-11 meeting: Survey Status is Pending / Done, Survey Authorities are a
checkbox list (from the old authority table), and Length Extension is Recommended / Not Required."""

import frappe


def execute():
	frappe.db.sql("""update `tabUG Site` set survey_status = if(survey_status = 'Completed', 'Done', 'Pending')
		where ifnull(survey_status, '') not in ('Pending', 'Done')""")

	if frappe.db.table_exists("UG Site ROW Authority"):
		rows = frappe.db.sql("""select parent, authority_type, row_authority from `tabUG Site ROW Authority`
			where parenttype = 'UG Site' order by parent, idx""", as_dict=True)
		ticked = {}
		for row in rows:
			kind = row.authority_type or frappe.db.get_value("ROW Authority", row.row_authority, "authority_type")
			if kind and kind not in ticked.setdefault(row.parent, []):
				ticked[row.parent].append(kind)
		for site, kinds in ticked.items():
			if not frappe.db.exists("UG Site", site) or frappe.db.exists("UG Survey Authority", {"parent": site}):
				continue
			for idx, kind in enumerate(kinds, 1):
				frappe.get_doc({"doctype": "UG Survey Authority", "parent": site, "parenttype": "UG Site",
				                "parentfield": "survey_authorities", "idx": idx, "authority_type": kind}).db_insert()

	if frappe.db.has_column("UG Site", "length_extension_recommended"):
		frappe.db.sql("""update `tabUG Site` set length_extension_recommendation = 'Recommended',
			length_extension_reason = ifnull(length_extension_reason, 'Recommended before the reason was asked.')
			where length_extension_recommended = 1 and ifnull(length_extension_recommendation, '') = ''""")
