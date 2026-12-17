# Last edited: 2026-12-17  (new: Form Look follows the UG Dashboard colours - form colour fields left blank, boxes slate)
"""2026-12-17: user - "make it attractive, fresh colours, Frappe UI" then "use these colours only - related to the dashboard".
The UG forms now take the dashboard's own UG Settings colours (brand, brand soft, heading, border, the colour set). The Form
Look colour fields are emptied so they follow the dashboard; filling one in UG Settings overrides it (never in code)."""

import frappe

FOLLOW_DASHBOARD = ("theme_form_accent", "theme_form_soft", "theme_form_page_bg", "theme_form_heading", "theme_input_ring",
                    "theme_input_hover", "theme_form_line", "theme_label")  # 2026-12-17: blank = the dashboard colour
BOXES = {  # 2026-12-17: the field boxes keep their own clear edge / fill (Frappe UI slate)
	"theme_input_border": "#b9c8d8",  # slate-300: clear edge on white
	"theme_input_bg": "#ffffff",  # white boxes
	"theme_readonly_bg": "#f1f5f9",  # slate-100: filled, not editable
}


def execute():
	frappe.reload_doc("underground", "doctype", "ug_settings")  # 2026-12-17: new fields
	for field in FOLLOW_DASHBOARD:  # 2026-12-17: follow the dashboard
		frappe.db.set_single_value("UG Settings", field, None)
	for field, value in BOXES.items():  # 2026-12-17: box colours
		frappe.db.set_single_value("UG Settings", field, value)
	frappe.db.set_single_value("UG Settings", "form_section_colours", 1)  # 2026-12-17: coloured top edges on
	frappe.db.set_single_value("UG Settings", "form_look", 1)  # 2026-12-17: styled forms on
