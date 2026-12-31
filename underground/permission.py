# Last edited: 2026-12-31  (UG Settings -> See Sites of Their Reporting Manager: Execution Team sees its PM's sites - no supervisor in UG (user); 2026-12-16: Vendor Work Order: PM its own sites, the vendor only approved orders; 2026-12-12: ROW Application removed; 2026-12-10: Not Sent PM assignment hidden from the PM too)
# Copyright (c) 2026, huda and contributors
"""Record-level access: a Project Manager, Supervisor or Vendor sees only the sites assigned to
them (and those sites' Daily Progress, Punch Points and Material Requests, where
the record carries their user field). Every other UG role sees all sites."""

import frappe

from underground.utils import MANAGER_SITE_FIELD, MANAGER_SITES_KEY, SITE_USER_FIELDS, roles_for, sees_all_sites  # 2026-12-31: + manager's sites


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


# 2026-12-02: user's rule - an assigned PM / Supervisor / Vendor sees the site only once the assignment is approved.
# While it is with the COO, waiting for the person's own acceptance, or rejected, the site is hidden from them (they
# accept it from the assignment request / the app's My Work, which do not need the site to be visible).
# 2026-12-10: + Not Sent (saved by MIS, not yet sent to the COO)
HIDDEN_ASSIGNMENT = ("Not Sent", "With COO", "Pending", "Rejected", "Rejected by COO")


def approval_field(doctype, field):
	"""UG Site: the approval status field of an assignment user field (pm_user -> pm_approval_status ...), else None."""
	if doctype != "UG Site":
		return None
	from underground.underground.doctype.ug_site.ug_site import ASSIGNMENTS

	for a in ASSIGNMENTS.values():
		if a["user_field"] == field:
			return f"{a['prefix']}_approval_status"
	return None


def manager_login(user):
	"""2026-12-31: the login of the person the user reports to (HR Employee -> Reports To), when one of the user's roles
	is in UG Settings -> See Sites of Their Reporting Manager (user: no supervisor in UG - site staff follow their PM)."""
	if not (roles_for(MANAGER_SITES_KEY) - {"System Manager"}) & set(frappe.get_roles(user)):  # 2026-12-31: not in the list
		return None
	boss = frappe.db.get_value("Employee", {"user_id": user, "status": "Active"}, "reports_to")  # 2026-12-31: HR Reports To
	return frappe.db.get_value("Employee", {"name": boss, "status": "Active"}, "user_id") if boss else None  # 2026-12-31: their login


def site_logins(doctype, meta, user):
	"""2026-12-31: (field, login) pairs that give the user a record: own assignment fields + the manager's PM field."""
	pairs = [(field, user) for field in user_fields(doctype, user) or ["pm_user"]]  # 2026-12-31: as before
	boss = manager_login(user)  # 2026-12-31: the PM the user reports to
	if boss and meta.has_field(MANAGER_SITE_FIELD):
		pairs.append((MANAGER_SITE_FIELD, boss))  # 2026-12-31: the PM's sites, approved-only like the PM's own
	return pairs


def get_conditions(doctype, user=None):
	user = user or frappe.session.user
	if sees_all_sites(user):
		return ""
	pairs = site_logins(doctype, frappe.get_meta(doctype), user)  # 2026-12-31: own fields + manager's PM field
	hidden = ", ".join(frappe.db.escape(s) for s in HIDDEN_ASSIGNMENT)
	parts = []
	for field, login in pairs:
		cond = f"`tab{doctype}`.`{field}` = {frappe.db.escape(login)}"  # 2026-12-31: own or manager's login
		status = approval_field(doctype, field)
		if status:  # 2026-12-02: only approved assignments
			cond = f"({cond} and ifnull(`tab{doctype}`.`{status}`, '') not in ({hidden}))"
		parts.append(cond)
	return "(" + " or ".join(parts) + ")"


def has_site_permission(doc, ptype=None, user=None, debug=False):
	user = user or frappe.session.user
	if sees_all_sites(user) or doc.is_new():
		return True
	# 2026-12-02: an assignment not yet approved does not give access (see HIDDEN_ASSIGNMENT)
	return any(doc.get(field) == login and not (approval_field(doc.doctype, field)
	                                            and doc.get(approval_field(doc.doctype, field)) in HIDDEN_ASSIGNMENT)
	           for field, login in site_logins(doc.doctype, doc.meta, user))  # 2026-12-31: + the manager's PM sites


def has_app_permission():
	"""Show the Underground app icon only to System Managers and users with a UG role."""
	from underground.install import ROLES

	roles = set(frappe.get_roles())
	return "System Manager" in roles or bool(roles & set(ROLES))


def ug_site_conditions(user=None, doctype=None):
	return get_conditions("UG Site", user)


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


def _vendor_only(user):
	"""2026-12-16: a vendor login that is not also a PM / site person (sees only what is issued to it)."""
	roles = set(frappe.get_roles(user))
	return "UG Vendor" in roles and not (set(SITE_USER_FIELDS) - {"UG Vendor"}) & roles and not sees_all_sites(user)


def work_order_conditions(user=None, doctype=None):
	"""2026-12-16: PM - his sites' Work Orders; vendor - only the approved ones issued to him."""
	user = user or frappe.session.user
	cond = get_conditions("UG Vendor Work Order", user)
	if _vendor_only(user):  # 2026-12-16: drafts / orders with the COO are not shown to the vendor
		cond = f"({cond} and `tabUG Vendor Work Order`.`docstatus` = 1)"
	return cond


def has_work_order_permission(doc, ptype=None, user=None, debug=False):
	"""2026-12-16: as the site's records; a vendor only reads its approved order."""
	user = user or frappe.session.user
	if _vendor_only(user) and (doc.docstatus != 1 or ptype not in (None, "read", "print")):
		return False
	return has_site_permission(doc, ptype, user)
