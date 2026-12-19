# Last edited: 2026-12-19  (new: site ATC tab filled from the ATC certificates already submitted)
"""2026-12-19: user - the site's ATC tab follows the submitted ATC certificate (date, certificate, AT offer date). Sites whose
certificate was submitted before get the same values once (the latest submitted ATC certificate of the site)."""

import frappe


def execute():
	frappe.reload_doc("underground", "doctype", "ug_site")  # 2026-12-19: new ATC fields
	certs = frappe.get_all("UG Billing Certificate", filters={"certificate_type": "ATC", "docstatus": 1},
	                       fields=["name", "ug_site", "certificate_no", "certificate_date", "at_offer_acceptance_date",
	                               "at_clearance_date"], order_by="certificate_date asc, creation asc")  # 2026-12-19: latest last
	for c in certs:
		if not c.ug_site or not frappe.db.exists("UG Site", c.ug_site):  # 2026-12-19: site gone
			continue
		values = {"atc_status": "Approved", "atc_date": c.certificate_date, "atc_certificate": c.name,  # 2026-12-19
		          "atc_certificate_no": c.certificate_no, "at_offer_acceptance_date": c.at_offer_acceptance_date}
		if c.at_clearance_date:  # 2026-12-19: clearance date is the clock-off
			values["clock_off_date"] = c.at_clearance_date
		frappe.db.set_value("UG Site", c.ug_site, values, update_modified=False)  # 2026-12-19
