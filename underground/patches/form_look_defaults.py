# Last edited: 2026-12-16  (new: Form Look starting values - the Frappe UI look: white, grey-bordered boxes, near-black accent)
"""2026-12-16: user - "the fields we fill are very light, make the boxes dark, white only but aesthetic - use Frappe UI".
Starting values in UG Settings -> Form Look, taken from Frappe UI's grey scale (changed there later, never in code)."""

import frappe

DEFAULTS = {  # 2026-12-16: Frappe UI grey scale
	"theme_input_border": "#c7c7c7",  # gray-400: the box edge, clearly visible on white
	"theme_input_hover": "#999999",  # gray-500
	"theme_input_ring": "#e2e2e2",  # gray-300: soft ring around the box being typed in
	"theme_input_bg": "#ffffff",
	"theme_readonly_bg": "#f3f3f3",  # gray-100: filled, not editable
	"theme_label": "#525252",  # gray-700
	"theme_form_accent": "#171717",  # gray-900: tabs, focus, main button
	"theme_form_line": "#ededed",  # gray-200: section / table lines
	"theme_input_radius": 8,
}


def execute():
	frappe.reload_doc("underground", "doctype", "ug_settings")  # 2026-12-16: new fields
	for field, value in DEFAULTS.items():  # 2026-12-16: runs once - the Frappe UI values
		frappe.db.set_single_value("UG Settings", field, value)
	frappe.db.set_single_value("UG Settings", "form_look", 1)  # 2026-12-16: switched on
