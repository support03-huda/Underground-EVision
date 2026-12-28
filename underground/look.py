# Last edited: 2026-12-28  (fin_closed_colour - UG Site list Financially Closed pill colour; 2026-12-19: theme_subtab - colour of the site form's sub-tabs; setup_menu_section for the side menu; 2026-12-18: report switches - fit columns, widest column, column search row; 2026-12-17: ug_reports - report look on UG reports + reports in the UG menu; ug_doctypes - UG doctypes + doctypes linked from the UG side menu; theme_font_scale - font size % on UG screens; full_width switch, UG pages / workspaces; keep_sidebar switch + the app's sidebar name; + UG doctype names for the list-page look; fresh Form Look colours - page tint, soft tint, heading colour, coloured section edges switch; Form Look: field box colours / radius and the Styled UG Forms switch; 2026-12-15: phone_layout switch sent to the browser; 2026-12-11: Dashboard Size (%) added - user: smaller dashboard; new: UG Dashboard look and the site form switch from UG Settings, for the boot)
# Copyright (c) 2026, huda and contributors
"""2026-12-11: UG Settings -> Dashboard Look (colours, tint, radius, fonts of the UG Dashboard page) and
"Site Form: Hide Tabs of Later Stages". Nothing in code: underground.js turns these into --ug-* CSS variables."""

import frappe

from underground.utils import get_setting  # 2026-12-19: value with its starting default
from frappe.utils import cint

LOOK_FIELDS = ["theme_brand", "theme_brand_dark", "theme_brand_soft", "theme_brand_bright", "theme_page_bg", "theme_card_bg",
               "theme_border", "theme_text", "theme_heading", "theme_radius", "theme_green", "theme_blue", "theme_orange",
               "theme_red", "theme_gray", "theme_teal", "theme_violet", "theme_cyan", "theme_pink", "theme_amber",
               "theme_card_tint","theme_dashboard_scale", "theme_heading_font", "theme_body_font", "theme_font_url",
               # 2026-12-16: Form Look - the field boxes of the UG forms
               "theme_input_border", "theme_input_bg", "theme_readonly_bg", "theme_label", "theme_input_radius",
               "theme_input_hover", "theme_input_ring", "theme_form_accent", "theme_form_line",  # 2026-12-16: Frappe UI look
               "theme_form_page_bg", "theme_form_soft", "theme_form_heading",  # 2026-12-17: fresh colours - page, tint, headings
               "theme_subtab",  # 2026-12-19: user - sub-tabs in their own colour (not the brand blue)
               "theme_font_scale"]  # 2026-12-17: user - bigger default fonts on UG screens (%)


def ug_doctypes():
	"""2026-12-17: user - "the list look for stock, material, billing too - everything same": the Underground DocTypes plus
	every DocType the Underground side menu links to (Stock Entry, Material Request, Sales Invoice ...). Read from the menu
	itself, so a menu item added later gets the look too."""
	own = frappe.get_all("DocType", filters={"module": "Underground"}, pluck="name")  # 2026-12-17: the app's own doctypes
	bars = frappe.get_all("Workspace Sidebar", filters={"app": "underground"}, pluck="name")  # 2026-12-17: this app's menu
	linked = frappe.get_all("Workspace Sidebar Item", filters={"parent": ["in", bars or [""]], "link_type": "DocType",
	                        "link_to": ["is", "set"]}, pluck="link_to")  # 2026-12-17: the DocTypes it opens
	return sorted(set(own) | set(linked))  # 2026-12-17: one list, no repeats


def ug_reports():
	"""2026-12-17: user - "better UI for all the reports in the dashboard colours": the Underground reports plus every report
	the Underground side menu opens (Stock Balance, General Ledger ...). Read from the menu, like ug_doctypes."""
	own = frappe.get_all("Report", filters={"module": "Underground"}, pluck="name")  # 2026-12-17: the app's own reports
	bars = frappe.get_all("Workspace Sidebar", filters={"app": "underground"}, pluck="name")  # 2026-12-17: this app's menu
	linked = frappe.get_all("Workspace Sidebar Item", filters={"parent": ["in", bars or [""]], "link_type": "Report",
	                        "link_to": ["is", "set"]}, pluck="link_to")  # 2026-12-17: the reports it opens
	return sorted(set(own) | set(linked))  # 2026-12-17: one list, no repeats


def ui_settings():
	s = frappe.get_single("UG Settings")
	theme = {f: s.get(f) for f in LOOK_FIELDS if s.meta.has_field(f) and s.get(f) not in (None, "", 0)}
	# 2026-12-15: + phone_layout - UG Settings switch for the compact form layout on phones (underground.js)
	# 2026-12-16: + form_look - UG Settings switch for the styled UG forms (underground.js)
	return {"theme": theme, "hide_later_tabs": cint(s.get("hide_later_tabs")), "phone_layout": cint(s.get("phone_layout")),
	        "form_look": cint(s.get("form_look")),
	        "fin_closed_colour": get_setting("fin_closed_list_colour"),  # 2026-12-28: UG Site list - Financially Closed pill
	        "form_section_colours": cint(s.get("form_section_colours")),  # 2026-12-17: switch - coloured section edges
	        "reports": ug_reports(),  # 2026-12-17: reports that get the report look, full width and font size
	        # 2026-12-18: user - "make the reports easy": columns fit their text (up to the widest), column search row shown or not
	        "report_fit_columns": cint(s.get("report_fit_columns")),
	        "report_col_max_width": cint(s.get("report_col_max_width")),
	        "report_column_search": cint(s.get("report_column_search")),
	        "report_column_totals": cint(s.get("report_column_totals")),  # 2026-12-18: Total row at the foot shown or not
	        "setup_menu_section": get_setting("setup_menu_section"),  # 2026-12-19: Setup section of the side menu (by role)
	        "doctypes": ug_doctypes(),  # 2026-12-17: UG doctypes + ERPNext doctypes in the UG side menu - they get the look
	        # 2026-12-17: user - ERPNext pages opened from UG keep the Underground side menu (switch + this app's sidebar name)
	        "keep_sidebar": cint(s.get("keep_ug_sidebar")),
	        "sidebar": frappe.db.get_value("Workspace Sidebar", {"app": "underground"}, "name"),
	        # 2026-12-17: user - "use full screen": switch + the app's pages / workspaces that open full width
	        "full_width": cint(s.get("ug_full_width")),
	        "pages": frappe.get_all("Page", filters={"module": "Underground"}, pluck="name"),
	        "workspaces": frappe.get_all("Workspace", filters={"module": "Underground"}, pluck="name")}
