# Last edited: 2026-12-31  (Employee entry form as on IPTECH: employee_form events + form scripts; 2026-12-19: role home page on login; role access sync after migrate; 2026-12-16: after_migrate: dropdown masters; 2026-12-14: Employee events (one employee master); leave flow events on Leave Application; new UG app icon - blue tile, white tray; 2026-12-12: ROW Application removed; 2026-12-11: JS link carries a version so browsers take updates; app-wide theme and My Work removed (user); Warehouse dropdowns: stores only; Stop All Emails switch; 2026-12-10: stock forms: ug_warehouse.js; saved views on migrate; UG Approval Log never blocks deleting a record)
app_name = "underground"
app_title = "Underground"
app_publisher = "huda"
app_description = "RKBG Infratech underground module"  # 2026-12-01: was Evision
app_email = "support03@softworld.co.in"
app_license = "mit"

# UG Fiber ERP: Airtel underground fiber sites from PO receipt to handover.

before_migrate = ["underground.install.create_roles", "underground.install.setup_assignment_board"]
after_install = "underground.install.after_install"
# 2026-11-24: challan / opening / Airtel dump custom fields on ERPNext Stock Entry kept after every migrate
# 2026-11-28: + role lists (Who Can Do What)
after_migrate = ["underground.install.setup_defaults", "underground.challan.after_migrate", "underground.vendor_billing.setup_defaults", "underground.utils.setup_role_settings", "underground.utils.setup_print_options", "underground.erp_stock.after_migrate", "underground.list_views.setup_saved_views", "underground.dropdowns.sync", "underground.role_access.after_migrate"]  # 2026-12-19: + role homes / money mask / ERPNext view-only rights  # 2026-12-16: + dropdown masters (last: custom fields are rewritten before it)  # 2026-12-10: + shared saved views  # 2026-11-30: + UG Site Material connections  # 2026-11-28: + Signature tick box in print view  # 2026-11-25: + vendor billing slab percents

permission_query_conditions = {
	"UG Site": "underground.permission.ug_site_conditions",
	"UG Daily Progress": "underground.permission.daily_progress_conditions",
	"UG Punch Point": "underground.permission.punch_point_conditions",
	"UG Material Request": "underground.permission.material_request_conditions",
	"UG Vendor Commercial": "underground.permission.vendor_commercial_conditions",  # 2026-11-25: PM sees own sites
	"UG Vendor Payment": "underground.permission.vendor_payment_conditions",  # 2026-11-25
	"UG Vendor Work Order": "underground.permission.work_order_conditions",  # 2026-12-16: PM own sites, vendor approved orders
}
has_permission = {
	"UG Site": "underground.permission.has_site_permission",
	"UG Daily Progress": "underground.permission.has_site_permission",
	"UG Punch Point": "underground.permission.has_site_permission",
	"UG Material Request": "underground.permission.has_site_permission",
	"UG Vendor Commercial": "underground.permission.has_site_permission",  # 2026-11-25
	"UG Vendor Payment": "underground.permission.has_site_permission",  # 2026-11-25
	"UG Vendor Work Order": "underground.permission.has_work_order_permission",  # 2026-12-16
}

scheduler_events = {
	"cron": {
		"30 6 * * *": ["underground.tasks.daily"],
	},
}

# Downloads of Underground lists / reports only for allowed users (underground.access).
override_whitelisted_methods = {
	"frappe.desk.reportview.export_query": "underground.access.export_list",
	"frappe.desk.query_report.export_query": "underground.access.export_report",
	"frappe.core.doctype.data_import.data_import.download_template": "underground.access.export_template",
	"frappe.core.doctype.data_export.exporter.export_data": "underground.access.export_data",
	"frappe.utils.print_format.report_to_pdf": "underground.access.report_to_pdf",
}

# Apps
# ------------------

# 2026-11-30: ERPNext must be installed first (Frappe Cloud install order)
required_apps = ["erpnext"]

# 2026-12-14: user's new UG icon (blue tile, white tray)
app_logo_url = "/assets/underground/images/ug-icon.svg?v=20261214c"  # 2026-12-14: ?v= so browsers load the new Organization-blue icon
app_home = "/app/ug-dashboard"
app_color = "#1D4E89"

# Each item in the list will be shown as an app in the apps page (no picture: plain tile)
add_to_apps_screen = [
	{
		"name": "underground",
		"logo": app_logo_url,  # 2026-12-14: the UG icon on the apps screen (was a plain tile)
		"title": "Underground",
		"route": app_home,
		"has_permission": "underground.permission.has_app_permission",
	}
]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# 2026-12-11: the file's change time in the link - assets are cached for a year, so without it browsers kept the
# old JS after an update
def _asset(path):
	import os

	full = os.path.join(os.path.dirname(__file__), "public", path)
	return f"/assets/underground/{path}?v={int(os.path.getmtime(full))}" if os.path.exists(full) else f"/assets/underground/{path}"


app_include_js = _asset("js/underground.js")

# include js, css files in header of web template
# RKBG logo on the login page (the logo itself: patches/set_login_logo.py)
web_include_css = "/assets/underground/css/underground_web.css"
# web_include_js = "/assets/underground/js/underground.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "underground/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
# doctype_js = {"doctype" : "public/js/doctype.js"}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "underground/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# automatically load and sync documents of this doctype from downstream apps
# importable_doctypes = [doctype_1]

# Jinja
# ----------

# add methods and filters to jinja environment
# 2026-11-28: prints read our company / the customer from ERPNext (underground.parties)
jinja = {"methods": ["underground.parties.company_details", "underground.parties.customer_details"]}
# jinja = {
# 	"methods": "underground.utils.jinja_methods",
# 	"filters": "underground.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "underground.install.before_install"
# after_install = "underground.install.after_install"

# Uninstallation
# ------------

# before_uninstall = "underground.uninstall.before_uninstall"
# after_uninstall = "underground.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "underground.utils.before_app_install"
# after_app_install = "underground.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "underground.utils.before_app_uninstall"
# after_app_uninstall = "underground.utils.after_app_uninstall"

# Build
# ------------------
# To hook into the build process

# after_build = "underground.build.after_build"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "underground.notifications.get_notification_config"

# Awesome Bar
# -----------
# Extra search results: list of dicts with label, description, route, index.
# route: ["List", "ToDo"], "/desk/docs/some/page", or "https://example.com"
# awesomebar_search = ["underground.search.awesomebar_results"]

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
# has_permission = {
# 	"Event": "frappe.desk.doctype.event.event.has_permission",
# }

# Document Events
# ---------------
# Hook on document methods and events

# Photo latitude / longitude from the geo-tagged photo itself.
doc_events = {
	doctype: {"validate": "underground.utils.fill_photo_locations"}
	for doctype in ("UG Site", "UG Daily Progress", "UG Punch Point")
}
# 2026-11-21: Airtel's "Approved" reply on a Material Reco mail approves the reco by itself
doc_events["Communication"] = {
	"after_insert": "underground.underground.doctype.ug_material_reco.ug_material_reco.on_communication"
}
# 2026-11-23: ERPNext books (only when ERPNext is installed and "Post to ERPNext" is on): a Project per site,
# a Sales Invoice for each approved bill, a Payment Entry for each receipt
doc_events["UG Site"]["on_update"] = ["underground.erp.site_on_update", "underground.erp_stock.site_on_update",
                                      "underground.vendor_billing.ensure_commercial"]  # 2026-11-25: Draft Site Commercial for the PM
# 2026-11-23: ERPNext Stock is the material ledger (phase 2): Stock Entry / Material Request checks and the
# site's totals, the ERPNext Item kept with each UG Material Item, and the app's own material documents closed
doc_events["Stock Entry"] = {
	# 2026-11-24: + Airtel locator on an Inward, D.C. No on an Outward (underground.challan)
	"before_validate": ["underground.erp_stock.stock_entry_before_validate", "underground.challan.stock_entry_before_validate"],
	"validate": "underground.erp_stock.stock_entry_validate",
	"before_submit": ["underground.erp_stock.stock_entry_before_submit", "underground.challan.stock_entry_before_submit"],
	"on_submit": "underground.erp_stock.stock_entry_on_change",
	"on_cancel": "underground.erp_stock.stock_entry_on_change",
}
doc_events["Material Request"] = {
	"before_validate": "underground.erp_stock.material_request_before_validate",
	# 2026-12-16: + approval by the material team (underground.material_approval): locked while waiting, submitted
	# only by Approve
	"validate": ["underground.erp_stock.material_request_validate", "underground.material_approval.validate"],
	"before_submit": "underground.material_approval.before_submit",
	"after_insert": "underground.erp_stock.material_request_after_insert",  # 2026-12-19: hand-made replaces the system's draft
}
doc_events["UG Material Item"] = {"on_update": "underground.erp_stock.sync_item"}
# 2026-12-19: user - field checks on every Underground form (formats, numbers, dates, required before the next step);
# the rules are in UG Settings -> Field Checks; only Underground forms are checked (underground.field_rules)
doc_events["*"] = {"validate": "underground.field_rules.validate"}
for _legacy in ("UG GRN", "UG Material Dispatch", "UG Stock Entry", "UG Material Order", "UG Material Request"):
	doc_events.setdefault(_legacy, {})["before_insert"] = "underground.erp_stock.block_legacy"

# 2026-11-23: Outward fills its rows from the site; the forms know whether material runs on ERPNext Stock
# 2026-11-24: Material Request form shows the PM's material in hand
# 2026-11-24: + public/js/pm_card.js (PM material / net requirement card) loaded with both forms
# 2026-12-10: + ug_warehouse.js (only the stores in the warehouse lists; site warehouse read-only)
doctype_js = {"Stock Entry": ["public/js/pm_card.js", "public/js/ug_warehouse.js", "public/js/stock_entry.js"],
              "Material Request": ["public/js/pm_card.js", "public/js/ug_warehouse.js", "public/js/material_request.js"]}
boot_session = "underground.erp_stock.boot_session"
on_session_creation = ["underground.role_access.login_home"]  # 2026-12-19: each role lands on its own home page after login
# 2026-12-14: the Employee is the one employee master - roles from its UG Designation, HR set-up (underground.employee)
# 2026-12-31: + Employee Code on insert, Work Type / Username on save (underground.employee_form, as on the IPTECH site)
doc_events["Employee"] = {"before_insert": "underground.employee_form.before_insert",  # 2026-12-31: INF-0010 ...
                          "validate": ["underground.employee.validate", "underground.employee_form.validate"],  # 2026-12-31
                          "on_update": "underground.employee.on_update"}  # 2026-12-14: roles / HR set-up
doctype_js["Employee"] = "public/js/employee.js"  # 2026-12-31: code preview, Create User without e-mail
doctype_list_js = {"Employee": "public/js/employee_list.js"}  # 2026-12-31: Actions > Create Users
# 2026-12-14: leave flow - the approver of UG Settings gets every leave, decided = submitted, employee / HR told
doc_events["Leave Application"] = {"before_validate": "underground.hr_leave.before_validate",
                                   "after_insert": "underground.hr_leave.after_insert",
                                   "on_submit": "underground.hr_leave.on_submit"}
doc_events["UG Invoice"] = {"on_submit": "underground.erp.invoice_on_submit", "on_cancel": "underground.erp.invoice_on_cancel"}
doc_events["UG Payment Receipt"] = {"on_submit": "underground.erp.receipt_on_submit", "on_cancel": "underground.erp.receipt_on_cancel"}
# 2026-11-28: cancelling the ERPNext Payment Entry of a vendor payment puts the UG Vendor Payment back to Unpaid
doc_events.setdefault("Payment Entry", {})["on_cancel"] = "underground.erp.payment_entry_on_cancel"
# 2026-12-02: the IRN / Ack / QR India Compliance makes for a Sales Invoice go back onto its UG Invoice
doc_events.setdefault("e-Invoice Log", {})["on_update"] = "underground.erp.e_invoice_log_on_update"
# 2026-11-30: every bell alert is also pushed to the user's phones (mobile app, underground.push)
doc_events.setdefault("Notification Log", {})["after_insert"] = "underground.push.on_notification_log"
# 2026-12-11: every Warehouse dropdown lists only the stores (Pune Warje, Raigad)
standard_queries = {"Warehouse": "underground.erp_stock.warehouse_query",
                    "Employee": "underground.employee_team.employee_query"}  # 2026-12-31: UG forms list only the Fiber Team
# 2026-12-11: UG Settings -> Stop All Emails: every outgoing mail is held back (never sent), see utils.hold_email
doc_events.setdefault("Email Queue", {})["before_insert"] = "underground.utils.hold_email"

# doc_events = {
# 	"*": {
# 		"on_update": "method",
# 		"on_cancel": "method",
# 		"on_trash": "method"
# 	}
# }

# Scheduled Tasks
# ---------------

# scheduler_events = {
# 	"all": [
# 		"underground.tasks.all"
# 	],
# 	"daily": [
# 		"underground.tasks.daily"
# 	],
# 	"hourly": [
# 		"underground.tasks.hourly"
# 	],
# 	"weekly": [
# 		"underground.tasks.weekly"
# 	],
# 	"monthly": [
# 		"underground.tasks.monthly"
# 	],
# }

# Testing
# -------

# before_tests = "underground.install.before_tests"

# Extend DocType Class
# ------------------------------
#
# Specify custom mixins to extend the standard doctype controller.
# extend_doctype_class = {
# 	"Task": "underground.custom.task.CustomTaskMixin"
# }

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "underground.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "underground.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]
# 2026-12-10: live - a site could not be deleted because the Approval Inbox's log pointed at it; the log is history only
ignore_links_on_delete = ["UG Approval Log"]

# Request Events
# ----------------
# before_request = ["underground.utils.before_request"]
# after_request = ["underground.utils.after_request"]

# Job Events
# ----------
# before_job = ["underground.utils.before_job"]
# after_job = ["underground.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"underground.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# Translation
# ------------
# List of apps whose translatable strings should be excluded from this app's translations.
# ignore_translatable_strings_from = []

# 2026-12-01: "Trigger -> Notify" of the client's process sheet (underground.alerts), added to the events above
def _add_event(doctype, event, method):
	events = doc_events.setdefault(doctype, {})
	have = events.get(event)
	events[event] = [*(have if isinstance(have, list) else [have] if have else []), method]


for _doctype, _event, _method in (
	("UG Site", "on_update", "underground.alerts.site_on_update"),
	("Material Request", "on_submit", "underground.alerts.material_request_on_submit"),
	("Stock Entry", "on_submit", "underground.alerts.stock_entry_on_submit"),
	("UG Vendor Payment", "after_insert", "underground.alerts.vendor_payment_after_insert"),
	("UG Vendor Payment", "on_submit", "underground.alerts.vendor_payment_on_submit"),
	("UG Punch Point", "after_insert", "underground.alerts.punch_point_after_insert"),
	("UG Punch Point", "on_update", "underground.alerts.punch_point_on_update"),
	("UG Material Reco", "on_update", "underground.alerts.material_reco_on_update"),
):
	_add_event(_doctype, _event, _method)
