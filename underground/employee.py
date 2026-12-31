# Last edited: 2026-12-31  (employee picker lists only the teams shown in Underground; 2026-12-19: designation change takes off the old designation's roles - no mixed roles; 2026-12-14: who opens the full site in the app - from the designation; HR / Admin logins are not limited to their own employee record; new: the Frappe HR / ERPNext Employee is the one employee master of UG - was UG Employee)
"""2026-12-14: user's ask - "when we make an employee in HR with designation, no need for UG employee". The Employee
carries the UG Designation (custom field ug_designation) and Zone (ug_zone); saving it gives the login the roles of
its designation (UG Designation master) and, when Frappe HR is installed, the leave approver / leave policy / shift
of UG Settings. Vendors are never set up for attendance or leave."""

import frappe

DESIGNATION = "ug_designation"  # 2026-12-14: Employee custom field (patch ug_employee_to_employee)
ZONE = "ug_zone"  # 2026-12-14: Employee custom field


def designation_roles():
	"""2026-12-14: {designation: [roles]} from the UG Designation master (active ones only)."""
	out = {}
	for row in frappe.get_all("UG Designation Role", filters={"parenttype": "UG Designation"},
	                          fields=["parent", "role"], order_by="parent asc, idx asc"):
		out.setdefault(row.parent, []).append(row.role)
	active = set(frappe.get_all("UG Designation", filters={"is_active": 1}, pluck="name"))
	return {d: roles for d, roles in out.items() if d in active}


def designation_for(user):
	"""2026-12-14: the first designation whose roles the login all has (when the Employee has none)."""
	if not user:
		return None
	have = set(frappe.get_roles(user))
	return next((d for d, roles in designation_roles().items() if roles and set(roles) <= have), None)


def employee_of(user):
	"""2026-12-14: the active Employee of a login."""
	return frappe.db.get_value("Employee", {"user_id": user, "status": "Active"}, "name") if user else None


def designation_of(user):
	"""2026-12-14: the UG Designation of a login - from its Employee, else the one its roles match."""
	emp = employee_of(user)
	des = frappe.db.get_value("Employee", emp, DESIGNATION) if emp and frappe.get_meta("Employee").has_field(DESIGNATION) else None
	return des or designation_for(user)


def validate(doc, method=None):
	"""2026-12-14: no UG Designation yet = the one the login's roles match."""
	if doc.meta.has_field(DESIGNATION) and doc.user_id and not doc.get(DESIGNATION):
		doc.set(DESIGNATION, designation_for(doc.user_id))


def on_update(doc, method=None):
	"""2026-12-14: the login gets the roles of its designation (roles it has are kept); HR set-up when HR is installed.
	2026-12-19: on a designation change the old designation's roles that the new one does not have are taken off,
	so a moved employee does not keep a mix of both jobs. Roles given by hand (in no designation) stay."""
	if not (doc.user_id and frappe.db.exists("User", doc.user_id)) or doc.status != "Active":
		return
	roles = designation_roles().get(doc.get(DESIGNATION)) or []
	before = doc.get_doc_before_save()  # 2026-12-19: the Employee as it was
	old = before.get(DESIGNATION) if before and before.meta.has_field(DESIGNATION) else None  # 2026-12-19: old designation
	if old and old != doc.get(DESIGNATION):
		old_roles = set(frappe.get_all("UG Designation Role", filters={"parenttype": "UG Designation", "parent": old},
		                               pluck="role"))  # 2026-12-19: also when the old designation is no longer active
		drop = old_roles - set(roles)  # 2026-12-19: the old job's roles the new job does not have
		if drop:
			user = frappe.get_doc("User", doc.user_id)
			user.flags.ignore_permissions = True  # 2026-12-19: HR / Admin keep employees, not users
			user.remove_roles(*drop)
	user = frappe.get_doc("User", doc.user_id)
	missing = [r for r in roles if r not in {x.role for x in user.roles}]  # 2026-12-14: only the new ones
	if missing:
		user.flags.ignore_permissions = True  # 2026-12-14: HR / Admin keep employees, not users
		user.add_roles(*missing)
	free_managers(doc)
	from underground.hr_leave import hr_setup

	hr_setup(doc)


def free_managers(doc):
	"""2026-12-14: a login whose role may edit Employees (HR, UG Admin - from the Employee role permissions) manages
	all employees, so ERPNext's "own employee record only" user permission is taken off it and not made again."""
	managers = set(frappe.get_all("Custom DocPerm", filters={"parent": "Employee", "permlevel": 0, "write": 1}, pluck="role"))
	if not (managers & set(frappe.get_roles(doc.user_id))):
		return
	if doc.get("create_user_permission"):
		frappe.db.set_value("Employee", doc.name, "create_user_permission", 0, update_modified=False)
	for n in frappe.get_all("User Permission", filters={"user": doc.user_id, "allow": "Employee"}, pluck="name"):
		frappe.delete_doc("User Permission", n, ignore_permissions=True)


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def pick_employee(doctype, txt, searchfield, start, page_len, filters):
	"""2026-12-14: the employee picker of UG filters (dashboard / reports) - active employees by name, optionally of one
	UG Designation. Only ID + name are returned, for anyone who may pick an Employee (select right)."""
	if not frappe.has_permission("Employee", "select"):
		return []
	from underground.employee_team import ug_team_filter  # 2026-12-31: teams shown in Underground

	cond = {"status": "Active", **ug_team_filter()}  # 2026-12-31: not the gas pipeline team
	if (filters or {}).get(DESIGNATION):
		cond[DESIGNATION] = filters[DESIGNATION]
	return frappe.get_all("Employee", filters=cond, or_filters={"name": ["like", f"%{txt}%"], "employee_name": ["like", f"%{txt}%"]},
	                      fields=["name", "employee_name"], order_by="employee_name asc", start=start, page_length=page_len, as_list=True)


def full_site_in_app(user=None):
	"""2026-12-14: user's ask - only people who need the app (UG Designation > Full Site in App: PM, survey, site team,
	ROW) open the full site in the app; everyone else (COO, MIS, accounts ...) goes to the site on the Frappe desk.
	Vendors keep the app as before."""
	user = user or frappe.session.user
	if "UG Vendor" in frappe.get_roles(user):
		return True
	des = designation_of(user)
	return bool(des and frappe.db.get_value("UG Designation", des, "full_site_in_app"))


def site_desk_path():
	"""2026-12-14: desk path of a UG Site without its name (the app adds the name) - e.g. /desk/ug-site/."""
	from urllib.parse import urlparse

	return urlparse(frappe.utils.get_url_to_form("UG Site", "x")).path[:-1]
