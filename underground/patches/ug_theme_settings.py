# Last edited: 2026-12-11  (white page background (user); Dashboard Size 70% - user: smaller, like TechPark; Dashboard Look only - the app-wide theme, My Work and Sites Board were removed by the user)
"""2026-12-11: user's ask - nothing hard-coded: the UG Dashboard's colours, tint, radius and fonts, and the site form
switch, live in UG Settings. These are only the starting values (from the user's dashboard design), set where a field
is still empty; change them in UG Settings -> Dashboard Look."""

import frappe

VALUES = {
	"theme_brand": "#0284c7", "theme_brand_dark": "#075985", "theme_brand_soft": "#e0f2fe", "theme_brand_bright": "#38bdf8",
	"theme_page_bg": "#ffffff", "theme_card_bg": "#ffffff", "theme_border": "#e5ecf2",
	"theme_text": "#3e3943", "theme_heading": "#0f1f2e", "theme_radius": 12,
	"theme_green": "#16a34a", "theme_blue": "#0284c7", "theme_orange": "#c2410c", "theme_red": "#be123c", "theme_gray": "#6b6570",
	"theme_teal": "#0f766e", "theme_violet": "#4b3ba8", "theme_cyan": "#0284c7", "theme_pink": "#9d1f6b", "theme_amber": "#d97706",
	"theme_card_tint": 13, "theme_dashboard_scale": 70, "theme_heading_font": "Space Grotesk", "theme_body_font": "Inter",
	"theme_font_url": "https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Space+Grotesk:wght@500;600;700&display=swap",
	"hide_later_tabs": 1,
}


def execute():
	frappe.reload_doc("underground", "doctype", "ug_settings")
	s = frappe.get_single("UG Settings")
	for field, value in VALUES.items():
		if s.meta.has_field(field) and not s.get(field):
			s.set(field, value)
	s.flags.ignore_permissions = True
	s.flags.ignore_mandatory = True
	s.save()
	frappe.clear_cache()
