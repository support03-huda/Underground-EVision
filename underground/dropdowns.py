# Last edited: 2026-12-31  (sync keeps a status the live custom field has, e.g. PM Review; 2026-12-24: sync drops the master of a dropdown field that was removed from its form; 2026-12-16: new: every dropdown of the app comes from the UG Dropdown master)
# Copyright (c) 2026, huda and contributors
"""2026-12-16: user's rule - no dropdown list hard-coded. Each Select field of the app (its own forms and the custom
fields it adds to ERPNext forms) has a UG Dropdown record; its options are written to the live form (Property Setter,
or the Custom Field itself), so changing the master changes the dropdown. Made on every migrate for new dropdowns;
an existing master is never overwritten. Options the code acts on (a status it checks) are marked Used by System and
cannot be removed."""

import os
import re
from functools import lru_cache

import frappe

APP_MODULE = "Underground"  # 2026-12-16: the app's module (modules.txt)
SKIP_FIELDS = ("naming_series",)  # 2026-12-16: Frappe's numbering series, not a business list
CUSTOM_PREFIX = "ug_"  # 2026-12-16: the app's custom fields on ERPNext forms start with this


def select_fields():
	"""2026-12-16: (doctype, fieldname, label, options, default, is_custom) of every app dropdown."""
	out = []
	for dt in frappe.get_all("DocType", filters={"module": APP_MODULE}, pluck="name"):
		for df in frappe.get_meta(dt).fields:
			if df.fieldtype == "Select" and df.fieldname not in SKIP_FIELDS:
				out.append((dt, df.fieldname, df.label, df.options or "", df.default, bool(df.get("is_custom_field"))))
	for cf in frappe.get_all("Custom Field", filters={"fieldtype": "Select", "fieldname": ["like", CUSTOM_PREFIX + "%"]},
	                         fields=["dt", "fieldname", "label", "options", "default"]):
		out.append((cf.dt, cf.fieldname, cf.label, cf.options or "", cf.default, True))
	return out


@lru_cache(maxsize=1)
def code_text():
	"""2026-12-16: the app's Python / JS source, to find the options the code checks."""
	root = frappe.get_app_path("underground")
	parts = []
	for base, dirs, files in os.walk(root):
		dirs[:] = [d for d in dirs if d not in ("node_modules", "__pycache__", "patches")]
		for name in files:
			if name.endswith((".py", ".js")) and not name.startswith("_"):
				with open(os.path.join(base, name), encoding="utf-8", errors="ignore") as fh:
					parts.append(fh.read())
	return "\n".join(parts)


def system_options(doctype, fieldname, current=()):
	"""2026-12-16: options written in quotes in the code (or the field's default) - the workflow acts on them.
	Looked for among the options the app was built with and those in the master now."""
	built = (frappe.db.get_value("DocField", {"parent": doctype, "fieldname": fieldname}, "options") or "").split("\n")
	candidates = list(dict.fromkeys(o.strip() for o in [*built, *current] if o and o.strip()))
	text = code_text()
	found = [o for o in candidates if re.search(r"""["']""" + re.escape(o) + r"""["']""", text)]
	df = frappe.get_meta(doctype).get_field(fieldname)
	if df and df.default and df.default in candidates and df.default not in found:
		found.append(df.default)
	return found


def split(options):
	"""2026-12-16: (blank first?, the options) of a Select options text."""
	lines = (options or "").split("\n")
	return (bool(lines) and not lines[0].strip()), [o.strip() for o in lines if o.strip()]


def sync():
	"""2026-12-16: hooks after_migrate - a master for each dropdown that has none (from its options now); an existing
	master gets back any option the code needs, and is applied again (custom fields are rewritten on migrate)."""
	code_text.cache_clear()
	for dt, fieldname, label, options, _default, _custom in select_fields():
		name = frappe.db.get_value("UG Dropdown", {"document_type": dt, "field_name": fieldname})
		if not name:
			blank, opts = split(options)
			doc = frappe.get_doc({"doctype": "UG Dropdown", "document_type": dt, "field_name": fieldname,
			                      "field_label": f"{dt}: {label or fieldname}", "allow_blank": int(blank),
			                      "options": [{"option": o} for o in opts]})
			doc.insert(ignore_permissions=True)
			continue
		doc = frappe.get_doc("UG Dropdown", name)
		have = {r.option for r in doc.options}
		for o in system_options(dt, fieldname, [r.option for r in doc.options] + split(options)[1]):  # 2026-12-31: + the live field's options (a custom field has no DocField, so a new status like PM Review was lost)
			if o not in have:  # 2026-12-16: a status added to the code later reaches the master
				doc.append("options", {"option": o})
		doc.save(ignore_permissions=True)
	drop_removed()  # 2026-12-24: masters of removed fields go


def drop_removed():
	"""2026-12-24: user removed Job ID Mapping Status / Airtel Compliance Status - a master (and its options override) of
	a field no longer on its form is deleted, so it does not stay in Setup -> Dropdowns."""
	for m in frappe.get_all("UG Dropdown", fields=["name", "document_type", "field_name"]):
		if not frappe.db.exists("DocType", m.document_type):  # 2026-12-24: form itself gone - leave it to its own clean-up
			continue
		if frappe.get_meta(m.document_type).has_field(m.field_name):  # 2026-12-24: still on the form - keep
			continue
		frappe.db.delete("Property Setter", {"doc_type": m.document_type, "field_name": m.field_name, "property": "options"})
		frappe.delete_doc("UG Dropdown", m.name, force=1, ignore_permissions=True)  # 2026-12-24: master of the removed field


def apply(doc):
	"""2026-12-16: the master's options onto the live field."""
	value = ("\n" if doc.allow_blank else "") + "\n".join(r.option for r in doc.options)
	cf = frappe.db.get_value("Custom Field", {"dt": doc.document_type, "fieldname": doc.field_name})
	if cf:
		frappe.db.set_value("Custom Field", cf, "options", value)
	else:
		from frappe.custom.doctype.property_setter.property_setter import make_property_setter

		make_property_setter(doc.document_type, doc.field_name, "options", value, "Text", validate_fields_for_doctype=False)
	frappe.clear_cache(doctype=doc.document_type)


@frappe.whitelist()
def options(doctype, fieldname):
	"""2026-12-16: a dropdown's options from its master - for report filters and dialogs that show the same list."""
	frappe.has_permission(doctype, "read", throw=True)
	return frappe.get_meta(doctype).get_options(fieldname) or ""
