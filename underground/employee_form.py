# Last edited: 2026-12-31  (new: Employee entry form as on the IPTECH site - code by company, username, Create User)
"""2026-12-31: user's ask - the Employee entry form of RKBG IPTECH, for RKBG Infratech. The layout itself is data
(setup_data/employee_form.json), put in once by a patch, so Customize Form changes made later stay. The code prefix and
the login ending are fields of the Company; the roles of a new login come from the UG Designation."""

import json  # 2026-12-31: reads the layout file
import re  # 2026-12-31: checks codes and login names

import frappe  # 2026-12-31: framework
from frappe import _  # 2026-12-31: translatable messages
from frappe.model.naming import make_autoname  # 2026-12-31: next number of a series

CODE = "custom_employee_code"  # 2026-12-31: Employee field - Employee Code
PREFIX = "custom_employee_code_prefix"  # 2026-12-31: Company field - Employee Code Prefix
ENDING = "custom_login_ending"  # 2026-12-31: Company field - Employee Login Ending
USERNAME = "custom_username"  # 2026-12-31: Employee field - login name of the linked User


def layout():
	"""2026-12-31: the form layout file (fields, labels, order, first Company values)."""
	with open(frappe.get_app_path("underground", "setup_data", "employee_form.json"), encoding="utf-8") as f:  # 2026-12-31: shipped file
		return json.load(f)  # 2026-12-31: as a dict


def company_value(company, field):
	"""2026-12-31: a Company setting of this module, blank when the field or the company is not there."""
	if not company or not frappe.get_meta("Company").has_field(field):  # 2026-12-31: before the patch ran
		return ""  # 2026-12-31: nothing set
	return (frappe.db.get_value("Company", company, field) or "").strip()  # 2026-12-31: trimmed value


def code_prefix(company):
	"""2026-12-31: INF for INF-0001 (Company > Employee Code Prefix)."""
	return company_value(company, PREFIX).strip("-").upper()  # 2026-12-31: without the dash


def series_current(key):
	"""2026-12-31: last number given in a series (tabSeries has no normal doctype)."""
	row = frappe.db.sql("select `current` from `tabSeries` where `name`=%s", key)  # 2026-12-31: read the counter
	return int(row[0][0] or 0) if row else 0  # 2026-12-31: 0 = never used


def raise_series(key, number):
	"""2026-12-31: moves a series up to a number already in use, never down."""
	frappe.db.sql("""insert into `tabSeries` (`name`, `current`) values (%s, %s)
		on duplicate key update `current`=greatest(`current`, values(`current`))""", (key, number))  # 2026-12-31: one statement


@frappe.whitelist()
def next_code(company: str):
	"""2026-12-31: preview for a new Employee; the number is only taken on save."""
	frappe.has_permission("Employee", "create", throw=True)  # 2026-12-31: only who may add employees
	prefix = code_prefix(company)  # 2026-12-31: of the picked company
	return f"{prefix}-{series_current(prefix + '-') + 1:04d}" if prefix else None  # 2026-12-31: no prefix = no code


def before_insert(doc, method=None):
	"""2026-12-31: a new Employee gets its code: a free code of the right prefix is kept, anything else = next number."""
	prefix = code_prefix(doc.company)  # 2026-12-31: of the employee's company
	if not prefix or not doc.meta.has_field(CODE):  # 2026-12-31: company without codes
		return  # 2026-12-31: left as typed
	code = (doc.get(CODE) or "").strip().upper()  # 2026-12-31: typed, imported or previewed code
	match = re.fullmatch(rf"{re.escape(prefix)}-(\d+)", code)  # 2026-12-31: own prefix + number
	if match and not frappe.db.exists("Employee", {CODE: code}):  # 2026-12-31: right and free
		raise_series(f"{prefix}-", int(match.group(1)))  # 2026-12-31: so it is not given again
	else:  # 2026-12-31: blank, other prefix or taken
		code = make_autoname(f"{prefix}-.####", "Employee", doc)  # 2026-12-31: next number
		while frappe.db.exists("Employee", {CODE: code}):  # 2026-12-31: skip numbers typed by hand
			code = make_autoname(f"{prefix}-.####", "Employee", doc)  # 2026-12-31: the one after
	doc.set(CODE, code)  # 2026-12-31: final code


def validate(doc, method=None):
	"""2026-12-31: Work Type follows Employee Type; Username is the login name of the linked User."""
	sync_work_type(doc)  # 2026-12-31: one value to fill, as on IPTECH
	sync_username(doc)  # 2026-12-31: show / rename the login


def sync_work_type(doc):
	"""2026-12-31: Field Employee -> Field, Office Employee -> Office, matched on the options of the two fields."""
	field = doc.meta.get_field("custom_work_type")  # 2026-12-31: hidden on the form
	kind = doc.get("custom_employee_type")  # 2026-12-31: what HR fills
	if field and kind:  # 2026-12-31: blank type = Work Type left alone
		match = next((o for o in (field.options or "").split("\n") if o and kind.startswith(o)), None)  # 2026-12-31: same first word
		doc.custom_work_type = match or doc.custom_work_type  # 2026-12-31: no match = unchanged


def sync_username(doc):
	"""2026-12-31: a Username typed over on the form renames the login (HR / Admin only); else it follows the User."""
	if not doc.meta.has_field(USERNAME):  # 2026-12-31: before the patch ran
		return  # 2026-12-31: nothing to do
	if not doc.user_id:  # 2026-12-31: no login
		doc.set(USERNAME, None)  # 2026-12-31: so no username
		return  # 2026-12-31: done
	current = frappe.db.get_value("User", doc.user_id, "username")  # 2026-12-31: login name now
	before = doc.get_doc_before_save()  # 2026-12-31: the Employee as it was
	typed = (doc.get(USERNAME) or "").strip()  # 2026-12-31: what the form sent
	if not typed or typed == current or typed == ((before and before.get(USERNAME)) or ""):  # 2026-12-31: not changed by hand
		doc.set(USERNAME, current)  # 2026-12-31: follows the User
		return  # 2026-12-31: done
	frappe.has_permission("Employee", "create", throw=True)  # 2026-12-31: an employee cannot rename his own login
	check_login(typed, doc.user_id)  # 2026-12-31: allowed and free
	user = frappe.get_doc("User", doc.user_id)  # 2026-12-31: through the User, so its own checks run
	user.username = typed  # 2026-12-31: new login name
	user.flags.ignore_permissions = True  # 2026-12-31: HR keeps employees, not users
	user.save()  # 2026-12-31: password stays the same
	doc.set(USERNAME, user.username)  # 2026-12-31: as saved


def check_login(login, user=None):
	"""2026-12-31: letters, digits, '.', '-', '_' only, and not the login of someone else."""
	if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", login or ""):  # 2026-12-31: Frappe's rule for usernames
		frappe.throw(_("Username {0} may only have letters, digits, '-', '_' and '.'").format(frappe.bold(login)))  # 2026-12-31
	if frappe.db.exists("User", {"username": login, "name": ["!=", user or ""]}):  # 2026-12-31: taken
		frappe.throw(_("Username {0} is already used by another login.").format(frappe.bold(login)))  # 2026-12-31


def suggest_login(emp):
	"""2026-12-31: first.last.<ending of the company>, numbered when taken; the Employee ID when there is no ending."""
	ending = company_value(emp.company, ENDING).lower()  # 2026-12-31: e.g. infratech
	name = re.sub(r"\([^)]*\)?", " ", emp.employee_name or "")  # 2026-12-31: notes in brackets left out
	words = [w for w in (re.sub(r"[^a-z0-9]", "", x.lower()) for x in name.split()) if w]  # 2026-12-31: plain letters
	if not ending or not words:  # 2026-12-31: nothing to build from
		return emp.name  # 2026-12-31: Employee Master ID
	base = ".".join(dict.fromkeys([words[0], words[-1]]))  # 2026-12-31: middle name left out
	login, n = f"{base}.{ending}", 1  # 2026-12-31: first try
	while frappe.db.exists("User", {"username": login}):  # 2026-12-31: same name twice
		n += 1  # 2026-12-31: next number
		login = f"{base}{n}.{ending}"  # 2026-12-31: rahul.patil2.infratech
	return login  # 2026-12-31: free login name


def roles_of(emp):
	"""2026-12-31: the roles the UG Designation gives."""
	from underground.employee import DESIGNATION, designation_roles  # 2026-12-31: one place for designation roles

	return designation_roles().get(emp.get(DESIGNATION)) or []  # 2026-12-31: no designation = none


@frappe.whitelist()
def login_defaults(employee: str):
	"""2026-12-31: what the Create User pop-up shows."""
	frappe.has_permission("Employee", "create", throw=True)  # 2026-12-31: HR / Admin
	emp = frappe.get_doc("Employee", employee)  # 2026-12-31: the employee
	return {"login": suggest_login(emp), "designation": emp.get("ug_designation"), "roles": roles_of(emp)}  # 2026-12-31


@frappe.whitelist(methods=["POST"])
def create_login(employee: str, login: str, password: str):
	"""2026-12-31: a User without needing an e-mail, linked to the Employee; its roles come from the UG Designation."""
	frappe.has_permission("Employee", "create", throw=True)  # 2026-12-31: HR / Admin
	return make_login(frappe.get_doc("Employee", employee), (login or "").strip(), password)  # 2026-12-31


@frappe.whitelist(methods=["POST"])
def create_logins(employees: str | list, password: str):
	"""2026-12-31: the same for the rows ticked in the Employee list; one that fails is listed, the others are made."""
	frappe.has_permission("Employee", "create", throw=True)  # 2026-12-31: HR / Admin
	made, skipped = [], []  # 2026-12-31: result lists
	for name in frappe.parse_json(employees):  # 2026-12-31: each ticked employee
		emp = frappe.get_doc("Employee", name)  # 2026-12-31: the employee
		frappe.db.savepoint("ug_login")  # 2026-12-31: only this one is undone on an error
		try:  # 2026-12-31: one login
			made.append({"employee": name, "name": emp.employee_name, "login": make_login(emp, suggest_login(emp), password)})  # 2026-12-31
		except Exception as e:  # 2026-12-31: has a login already, bad password ...
			frappe.db.rollback(save_point="ug_login")  # 2026-12-31: nothing half made
			frappe.clear_messages()  # 2026-12-31: shown in the list instead
			skipped.append({"employee": name, "name": emp.employee_name, "reason": frappe.utils.strip_html(str(e))})  # 2026-12-31
	return {"made": made, "skipped": skipped}  # 2026-12-31: shown to the user


def make_login(emp, login, password):
	"""2026-12-31: checks, then the User (official e-mail when there is one, else a placeholder), then the link."""
	if emp.user_id:  # 2026-12-31: one login each
		frappe.throw(_("{0} already has a login: {1}").format(emp.employee_name, emp.user_id))  # 2026-12-31
	if not password:  # 2026-12-31: must be typed
		frappe.throw(_("Type a password."))  # 2026-12-31
	check_login(login)  # 2026-12-31: allowed and free
	email = (emp.company_email or f"{login}@{frappe.local.site}").strip().lower()  # 2026-12-31: Frappe's User ID is an e-mail
	if frappe.db.exists("User", email):  # 2026-12-31: someone has it
		frappe.throw(_("A login {0} already exists.").format(frappe.bold(email)))  # 2026-12-31
	first, _sep, last = (emp.employee_name or login).partition(" ")  # 2026-12-31: name of the User
	user = frappe.get_doc({"doctype": "User", "email": email, "username": login, "first_name": first, "last_name": last,
	                       "user_type": "System User", "send_welcome_email": 0, "new_password": password,
	                       "roles": [{"role": r} for r in roles_of(emp)]})  # 2026-12-31: no mail is sent
	user.flags.ignore_permissions = True  # 2026-12-31: HR keeps employees, not users
	user.insert()  # 2026-12-31: password policy applies
	emp.user_id = user.name  # 2026-12-31: linked
	emp.set(USERNAME, user.username)  # 2026-12-31: shown on the form
	emp.save()  # 2026-12-31: underground.employee.on_update sets leave approver / shift
	return login  # 2026-12-31: what the person types to sign in
