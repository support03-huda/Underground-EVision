# Last edited: 2026-12-01
# Copyright (c) 2026, huda and contributors
"""Record-level access: a Project Manager, Supervisor or Vendor sees only the sites assigned to
them (and those sites' ROW Applications, Daily Progress, Punch Points and Material Requests, where
the record carries their user field). Every other UG role sees all sites."""

import frappe

from underground.utils import SITE_USER_FIELDS, sees_all_sites


def user_fields(doctype, user):
	"""The site-assignment fields of `doctype` that apply to the user's roles."""
	roles = set(frappe.get_roles(user))
	meta = frappe.get_meta(doctype)
	# 2026-12-01: a role may carry several fields (Site Team: supervisor or assigned surveyor)
	fields = []
	for role, value in SITE_USER_FIELDS.items():
		if role in roles:
			fields += [f for f in ((value,) if isinstance(value, str) else value) if meta.has_field(f)]
	return fields


def get_conditions(doctype, user=None):
	user = user or frappe.session.user
	if sees_all_sites(user):
		return ""
	fields = user_fields(doctype, user) or ["pm_user"]
	user = frappe.db.escape(user)
	return "(" + " or ".join(f"`tab{doctype}`.`{field}` = {user}" for field in fields) + ")"


def has_site_permission(doc, ptype=None, user=None, debug=False):
	user = user or frappe.session.user
	if sees_all_sites(user) or doc.is_new():
		return True
	return any(doc.get(field) == user for field in user_fields(doc.doctype, user) or ["pm_user"])


def has_app_permission():
	"""Show the Underground app icon only to System Managers and users with a UG role."""
	from underground.install import ROLES

	roles = set(frappe.get_roles())
	return "System Manager" in roles or bool(roles & set(ROLES))


def ug_site_conditions(user=None, doctype=None):
	return get_conditions("UG Site", user)


def row_application_conditions(user=None, doctype=None):
	return get_conditions("ROW Application", user)


def daily_progress_conditions(user=None, doctype=None):
	return get_conditions("UG Daily Progress", user)


def punch_point_conditions(user=None, doctype=None):
	return get_conditions("UG Punch Point", user)


def material_request_conditions(user=None, doctype=None):
	return get_conditions("UG Material Request", user)



# 2026-11-25: Vendor Billing - a PM sees only the commercials / payment requests of his own sites (pm_user).
def vendor_commercial_conditions(user=None, doctype=None):
	return get_conditions("UG Vendor Commercial", user)


def vendor_payment_conditions(user=None, doctype=None):
	return get_conditions("UG Vendor Payment", user)
