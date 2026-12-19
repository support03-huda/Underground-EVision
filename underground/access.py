# Last edited: 2026-11-19
# Copyright (c) 2026, huda and contributors
"""Access control: who may download UG data.

Downloads (Report Maker, UG report Export, UG list Export / Data Export / report PDF) are open only to System Manager,
UG Admin and users with role "UG Download", unless "Restrict Downloads" is off in UG Settings.
Give the role on the User."""

import frappe
from frappe import _
from frappe.utils import cint

from underground.utils import get_setting

DOWNLOAD_ROLE = "UG Download"
ALWAYS = {"System Manager", "UG Admin", DOWNLOAD_ROLE}



@frappe.whitelist()
def can_download():
	"""Whether the current user may download UG data."""
	return user_can_download(frappe.session.user)


def user_can_download(user):
	if user == "Administrator" or not cint(get_setting("restrict_downloads")):
		return True
	return bool(ALWAYS & set(frappe.get_roles(user)))


def check_download():
	if not can_download():
		frappe.throw(_("You are not allowed to download. Ask the admin for the {0} role.").format(DOWNLOAD_ROLE),
		             frappe.PermissionError)


def is_ug_doctype(doctype):
	return bool(doctype) and frappe.db.get_value("DocType", doctype, "module") == "Underground"


def is_ug_report(report_name):
	return bool(report_name) and frappe.db.get_value("Report", report_name, "module") == "Underground"


# Standard Frappe export buttons, guarded for Underground data only.
@frappe.whitelist()
def export_list(**kwargs):
	from frappe.desk.reportview import export_query

	if is_ug_doctype(frappe.form_dict.get("doctype")):
		check_download()
	return export_query()


@frappe.whitelist()
def export_template(**kwargs):
	"""List > Actions > Export (Data Import exporter)."""
	from frappe.core.doctype.data_import.data_import import download_template

	if is_ug_doctype(frappe.form_dict.get("doctype")) and frappe.form_dict.get("export_records") != "blank_template":
		check_download()
	return frappe.call(download_template, **kwargs)


@frappe.whitelist()
def export_data(**kwargs):
	"""Data Export tool."""
	from frappe.core.doctype.data_export.exporter import export_data as frappe_export_data

	doctype = frappe.parse_json(frappe.form_dict.get("doctype")) if frappe.form_dict.get("doctype") else None
	if isinstance(doctype, list):
		doctype = doctype[0] if doctype else None
	if isinstance(doctype, dict):
		doctype = doctype.get("doctype")
	if is_ug_doctype(doctype) and cint(frappe.form_dict.get("with_data")):
		check_download()
	return frappe.call(frappe_export_data, **kwargs)


@frappe.whitelist()
def report_to_pdf(**kwargs):
	"""Report > Print / PDF. Not tied to a doctype, so it is closed to users with a UG role who may not download."""
	from frappe.utils.print_format import report_to_pdf as frappe_report_to_pdf

	if any(role.startswith("UG ") for role in frappe.get_roles()):
		check_download()
	return frappe.call(frappe_report_to_pdf, **kwargs)


@frappe.whitelist()
def export_report(**kwargs):
	from frappe.desk.query_report import export_query

	if is_ug_report(frappe.form_dict.get("report_name")):
		check_download()
	return export_query()
