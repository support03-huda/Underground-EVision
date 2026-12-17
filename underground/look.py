# Last edited: 2026-12-16  (Form Look: field box colours / radius and the Styled UG Forms switch; 2026-12-15: phone_layout switch sent to the browser; 2026-12-11: Dashboard Size (%) added - user: smaller dashboard; new: UG Dashboard look and the site form switch from UG Settings, for the boot)
# Copyright (c) 2026, huda and contributors
"""2026-12-11: UG Settings -> Dashboard Look (colours, tint, radius, fonts of the UG Dashboard page) and
"Site Form: Hide Tabs of Later Stages". Nothing in code: underground.js turns these into --ug-* CSS variables."""

import frappe
from frappe.utils import cint

LOOK_FIELDS = ["theme_brand", "theme_brand_dark", "theme_brand_soft", "theme_brand_bright", "theme_page_bg", "theme_card_bg",
               "theme_border", "theme_text", "theme_heading", "theme_radius", "theme_green", "theme_blue", "theme_orange",
               "theme_red", "theme_gray", "theme_teal", "theme_violet", "theme_cyan", "theme_pink", "theme_amber",
               "theme_card_tint","theme_dashboard_scale", "theme_heading_font", "theme_body_font", "theme_font_url",
               # 2026-12-16: Form Look - the field boxes of the UG forms
               "theme_input_border", "theme_input_bg", "theme_readonly_bg", "theme_label", "theme_input_radius",
               "theme_input_hover", "theme_input_ring", "theme_form_accent", "theme_form_line"]  # 2026-12-16: Frappe UI look


def ui_settings():
	s = frappe.get_single("UG Settings")
	theme = {f: s.get(f) for f in LOOK_FIELDS if s.meta.has_field(f) and s.get(f) not in (None, "", 0)}
	# 2026-12-15: + phone_layout - UG Settings switch for the compact form layout on phones (underground.js)
	# 2026-12-16: + form_look - UG Settings switch for the styled UG forms (underground.js)
	return {"theme": theme, "hide_later_tabs": cint(s.get("hide_later_tabs")), "phone_layout": cint(s.get("phone_layout")),
	        "form_look": cint(s.get("form_look"))}
