# Last edited: 2026-12-12  (ROW Application removed)
# Copyright (c) 2026, huda and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document

# 2026-11-28: records that carry the site's vendor login (see underground.permission / utils.SITE_USER_FIELDS)
SITE_LINKED = ("UG Daily Progress", "UG Punch Point", "UG Material Request")


class UGVendor(Document):
	def on_update(self):
		# 2026-11-28: every UG Vendor is an ERPNext Supplier (made / kept in step here)
		from underground.erp import sync_supplier

		sync_supplier(self)
		# 2026-11-28: a login given / changed later reaches the vendor's sites at once (vendor_user is only fetched
		# when a site is saved), so the vendor sees them in the desk and the mobile app
		if self.has_value_changed("user"):
			set_vendor_user(self.name, self.user)


def set_vendor_user(vendor, user):
	"""2026-11-28: vendor_user on the vendor's sites and on their linked records."""
	sites = frappe.get_all("UG Site", filters={"execution_vendor": vendor}, pluck="name")
	if not sites:
		return
	frappe.db.set_value("UG Site", {"name": ["in", sites]}, "vendor_user", user, update_modified=False)
	for doctype in SITE_LINKED:
		frappe.db.set_value(doctype, {"ug_site": ["in", sites]}, "vendor_user", user, update_modified=False)
