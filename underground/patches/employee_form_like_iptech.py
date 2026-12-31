# Last edited: 2026-12-31  (new: Employee entry form as on the IPTECH site)
"""2026-12-31: user's ask - same Employee entry form as RKBG IPTECH. Fields, labels and order from
setup_data/employee_form.json; employees, designations and logins stay as they are (only the code and username are shown)."""

import re  # 2026-12-31: number at the end of a code

import frappe  # 2026-12-31: framework
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields  # 2026-12-31: adds fields
from frappe.custom.doctype.property_setter.property_setter import make_property_setter  # 2026-12-31: labels, order, hidden

from underground.employee_form import CODE, USERNAME, layout, raise_series  # 2026-12-31: shared names


def execute():
	"""2026-12-31: runs once; only where Frappe HR is installed."""
	if "hrms" not in frappe.get_installed_apps():  # 2026-12-31: form needs the HR fields
		return  # 2026-12-31: nothing to do
	data = layout()  # 2026-12-31: the layout file
	fields = {}  # 2026-12-31: {doctype: [fields]}
	for f in data["custom_fields"]:  # 2026-12-31: every new field
		fields.setdefault(f["dt"], []).append({k: v for k, v in f.items() if k != "dt"})  # 2026-12-31: by doctype
	create_custom_fields(fields, update=True)  # 2026-12-31: made or brought in line
	for p in data["property_setters"]:  # 2026-12-31: labels, order, hidden
		if not frappe.db.exists("DocType", p["doctype"]):  # 2026-12-31: not on this site
			continue  # 2026-12-31: skipped
		if p["fieldname"] and not frappe.get_meta(p["doctype"]).has_field(p["fieldname"]):  # 2026-12-31: other HR version
			continue  # 2026-12-31: skipped
		make_property_setter(p["doctype"], p["fieldname"], p["property"], p["value"], p["property_type"],
		                     for_doctype=not p["fieldname"], validate_fields_for_doctype=False)  # 2026-12-31: one change
	frappe.clear_cache()  # 2026-12-31: new fields known below
	company = frappe.db.get_single_value("UG Settings", "hr_company") or frappe.defaults.get_global_default("company")  # 2026-12-31
	for field, value in data["company_values"].items():  # 2026-12-31: code prefix, login ending
		if company and not frappe.db.get_value("Company", company, field):  # 2026-12-31: a value set by the user stays
			frappe.db.set_value("Company", company, field, value, update_modified=False)  # 2026-12-31: first value
	fill_employees()  # 2026-12-31: code, username, counters


def fill_employees():
	"""2026-12-31: codes kept so far in Employee Number, usernames of the logins, and counters up to the numbers in use."""
	top = {}  # 2026-12-31: {series: highest number}
	for e in frappe.get_all("Employee", fields=["name", "employee_number", "user_id", CODE]):  # 2026-12-31: all employees
		code = e[CODE] or e.employee_number  # 2026-12-31: INF-0001 was in the hidden Employee Number
		login = frappe.db.get_value("User", e.user_id, "username") if e.user_id else None  # 2026-12-31: login name
		frappe.db.set_value("Employee", e.name, {CODE: code, USERNAME: login}, update_modified=False)  # 2026-12-31: shown on the form
		for text in (e.name, code):  # 2026-12-31: RKBG-MID-00138 and INF-0009
			m = re.fullmatch(r"(.+-)(\d+)", text or "")  # 2026-12-31: series + number
			if m:  # 2026-12-31: has a number
				top[m.group(1)] = max(top.get(m.group(1), 0), int(m.group(2)))  # 2026-12-31: highest so far
	for key, number in top.items():  # 2026-12-31: each series
		raise_series(key, number)  # 2026-12-31: the next employee gets a free number
