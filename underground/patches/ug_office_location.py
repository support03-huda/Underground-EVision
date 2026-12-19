# Last edited: 2026-12-14  (office is the Shift Location "Pune" from the user; office = on the office shift; new: office location for office staff punches - same set-up as the 8005 HR site)
"""2026-12-14: user's ask - "set office location same as 8005": there the office staff's Shift Assignment carries the
Shift Location "Pune Plant" (200 m), field staff none. Starting value only; changed in UG Settings later."""

import frappe

START = "Pune"  # 2026-12-14: the office Shift Location (18.5046744, 73.8287992, 200 m) - starting value of UG Settings


def execute():
	frappe.reload_doc("underground", "doctype", "ug_settings")  # 2026-12-14: new field
	if "hrms" not in frappe.get_installed_apps() or not frappe.db.exists("Shift Location", START):
		return
	if not frappe.db.get_single_value("UG Settings", "hr_office_location"):
		frappe.db.set_single_value("UG Settings", "hr_office_location", START)
	loc = frappe.db.get_single_value("UG Settings", "hr_office_location")
	# 2026-12-14: active shifts of office staff without a place get the office
	from underground.hr_leave import office_location

	for sa in frappe.get_all("Shift Assignment", filters={"docstatus": 1, "status": "Active", "shift_location": ["is", "not set"]},
	                         fields=["name", "employee", "shift_type"]):
		if office_location(sa.shift_type):  # 2026-12-14: office shift = office staff
			frappe.db.set_value("Shift Assignment", sa.name, "shift_location", loc, update_modified=False)
			frappe.db.set_value("Employee", sa.employee, "custom_employee_type", "Office Employee", update_modified=False)
