# Last edited: 2026-12-31  (new: Team on the Employee - Fiber Team, Gas Pipeline Team)
"""2026-12-31: user's ask - tell the fiber (UG) people from the gas pipeline people. Makes the teams and the Team field;
employees who have a UG Designation go to the Underground team, everyone else is left for HR to choose."""

import json  # 2026-12-31: reads the starting teams

import frappe  # 2026-12-31: framework
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields  # 2026-12-31: adds the field

from underground.employee import DESIGNATION  # 2026-12-31: Employee field - UG Designation
from underground.employee_team import TEAM  # 2026-12-31: Employee field - Team


def execute():
	"""2026-12-31: runs once."""
	frappe.reload_doc("underground", "doctype", "employee_team")  # 2026-12-31: the master
	with open(frappe.get_app_path("underground", "setup_data", "employee_teams.json"), encoding="utf-8") as f:  # 2026-12-31
		teams = json.load(f)  # 2026-12-31: starting teams
	for t in teams:  # 2026-12-31: each team
		if not frappe.db.exists("Employee Team", t["team_name"]):  # 2026-12-31: one made by hand stays
			frappe.get_doc({"doctype": "Employee Team", **t}).insert(ignore_permissions=True)  # 2026-12-31
	create_custom_fields({"Employee": [{"fieldname": TEAM, "fieldtype": "Link", "options": "Employee Team", "label": "Team",
	                                    "insert_after": "company", "reqd": 1, "in_list_view": 1,
	                                    "in_standard_filter": 1}]}, update=True)  # 2026-12-31: must be chosen, shown in the list
	order = frappe.db.get_value("Property Setter", {"doc_type": "Employee", "property": "field_order"}, ["name", "value"], as_dict=True)  # 2026-12-31
	if order and TEAM not in json.loads(order.value):  # 2026-12-31: own field order on the form
		fields = json.loads(order.value)  # 2026-12-31: order now
		fields.insert(fields.index("company") + 1, TEAM)  # 2026-12-31: under Company Name
		frappe.db.set_value("Property Setter", order.name, "value", json.dumps(fields))  # 2026-12-31: saved
	frappe.clear_cache(doctype="Employee")  # 2026-12-31: form shows it
	ug = next((t["team_name"] for t in teams if t["used_in_underground"]), None)  # 2026-12-31: the UG team
	for name in frappe.get_all("Employee", filters={DESIGNATION: ["is", "set"], TEAM: ["is", "not set"]}, pluck="name"):  # 2026-12-31
		frappe.db.set_value("Employee", name, TEAM, ug, update_modified=False)  # 2026-12-31: UG people
