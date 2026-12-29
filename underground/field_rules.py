# Last edited: 2026-12-29  (an Old Site skips Required Before Next Step - user: old data entry has no restrictions)
# Copyright (c) 2026, huda and contributors
"""2026-12-19: user - "add validations on fields" (formats, numbers, dates in order, required before the next step; all UG
forms). One check, run on save of every Underground form and its tables (hooks.py doc_events "*" validate). The rules are
in UG Settings -> Field Checks (nothing in code):
  - Field Formats: field names + a pattern (GSTIN, PAN, mobile, email, IRN ...), optionally made capital letters
  - numbers: an editable number below zero is refused (except UG Settings -> Fields Allowed Below Zero); a % over 100 too
  - Date Rules: a date "Not in the Future", or "Not Before" another date of the same form / row
  - Required Before Next Step: when a field is set to a value (or ticked), other fields must be filled
Only values that are new or changed in this save are checked, so an older record with bad data can still be saved for
other changes; the app's own steps that fill fields run before this check (Frappe runs the form's validate first)."""

import re

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, today

NUMBER_TYPES = ("Float", "Currency", "Int", "Percent")  # 2026-12-19: fields checked for below zero
PERCENT_MAX = 100  # 2026-12-19: a percent field cannot be more than the whole
SKIP_TYPES = ("Table", "Table MultiSelect")  # 2026-12-19: tables are walked row by row instead


def split(text):
	"""2026-12-19: "a, b,c" -> ["a", "b", "c"]."""
	return [x.strip() for x in (text or "").replace("\n", ",").split(",") if x.strip()]


def rules():
	"""2026-12-19: the rules from UG Settings (cached doc - refreshed when the settings are saved)."""
	s = frappe.get_cached_doc("UG Settings")
	return frappe._dict(
		off=cint(s.get("field_checks_off")),
		negative_ok=set(split(s.get("allow_negative_fields"))),
		formats=[r for r in s.get("field_formats") or [] if not r.disabled],
		dates=[r for r in s.get("date_rules") or [] if not r.disabled],
		required=[r for r in s.get("required_rules") or [] if not r.disabled],
	)


def empty(value):
	"""2026-12-19: nothing entered (0 counts as empty for a tick box)."""
	return value in (None, "", 0, "0")


def changed(row, before, field):
	"""2026-12-19: new value in this save (new record / new row / different from before)."""
	if before is None:
		return not empty(row.get(field))
	return (row.get(field) or None) != (before.get(field) or None)


def check_row(row, before, meta, r, where):
	"""2026-12-19: the messages for one form or one table row."""
	out = []
	label = lambda f: _(meta.get_label(f))  # noqa: E731 - 2026-12-19: the field's label as the user sees it

	for df in meta.fields:  # 2026-12-19: numbers - not below zero, a percent not over 100
		if df.fieldtype not in NUMBER_TYPES or df.read_only or not changed(row, before, df.fieldname):
			continue
		value = flt(row.get(df.fieldname))
		if value < 0 and df.fieldname not in r.negative_ok:
			out.append(_("{0}{1} cannot be below zero.").format(where, label(df.fieldname)))
		if df.fieldtype == "Percent" and value > PERCENT_MAX:
			out.append(_("{0}{1} cannot be more than {2}%.").format(where, label(df.fieldname), PERCENT_MAX))

	for fmt in r.formats:  # 2026-12-19: formats (GSTIN, PAN, mobile, email, IRN ...)
		for field in split(fmt.fieldnames):
			df = meta.get_field(field)
			if not df or df.fieldtype != "Data" or df.read_only or not changed(row, before, field):
				continue
			value = (row.get(field) or "").strip()
			if not value:
				continue
			if cint(fmt.upper_case):
				value = value.upper()
			row.set(field, value)  # 2026-12-19: kept trimmed (and in capitals when the format says so)
			try:
				ok = re.fullmatch(fmt.pattern, value)
			except re.error:  # 2026-12-19: a wrong pattern in UG Settings must not stop work
				continue
			if not ok:
				out.append(_("{0}{1} \"{2}\" is not a valid {3}{4}.").format(
					where, label(field), value, _(fmt.format_name), _(" (e.g. {0})").format(fmt.example) if fmt.example else ""))

	for d in r.dates:  # 2026-12-19: dates - not in the future / not before another date
		if d.doc_type and d.doc_type != meta.name or not meta.get_field(d.fieldname):
			continue
		value = row.get(d.fieldname)
		if not value:
			continue
		if d.rule == "Not in the Future":
			if changed(row, before, d.fieldname) and getdate(value) > getdate(today()):
				out.append(_("{0}{1} cannot be a future date.").format(where, label(d.fieldname)))
		elif d.rule == "Not Before" and d.other_fieldname and meta.get_field(d.other_fieldname):
			other = row.get(d.other_fieldname)
			if other and (changed(row, before, d.fieldname) or changed(row, before, d.other_fieldname)) \
					and getdate(value) < getdate(other):
				out.append(_("{0}{1} cannot be before {2}.").format(where, label(d.fieldname), label(d.other_fieldname)))

	for q in r.required:  # 2026-12-19: required before the next step - checked when the step is taken
		if q.doc_type != meta.name or not meta.get_field(q.when_field) or not changed(row, before, q.when_field):
			continue
		value = row.get(q.when_field)
		wanted = split(q.when_values)
		hit = not empty(value) if "*" in wanted else str(value or "") in wanted
		if not hit:
			continue
		missing = [label(f) for f in split(q.required_fields) if meta.get_field(f) and empty(row.get(f))]
		if missing:
			shown = _("ticked") if meta.get_field(q.when_field).fieldtype == "Check" else _(str(value))
			out.append(_("{0}{1} is {2}: fill {3} first.").format(where, label(q.when_field), shown, ", ".join(missing)))
	return out


def validate(doc, method=None):
	"""2026-12-19: doc_events "*" validate - every Underground form (and its table rows) against UG Settings -> Field
	Checks; all problems shown together."""
	if doc.meta.module != "Underground" or doc.meta.istable:
		return
	if frappe.flags.in_install or frappe.flags.in_migrate or frappe.flags.in_patch or frappe.flags.in_import:
		return  # 2026-12-19: setup / data loads are not user entries
	if not frappe.db.exists("DocType", "UG Field Format"):
		return  # 2026-12-19: before the migrate that adds the rules
	r = rules()
	if r.off:
		return
	if doc.get("old_site"):  # 2026-12-29: user - "skip the date rule for old sites too": no Required Before Next Step
		r.required = []  # 2026-12-29: formats, numbers and date order are still checked
	before = None if doc.is_new() else doc.get_doc_before_save()
	problems = check_row(doc, before, doc.meta, r, "")
	for tf in doc.meta.get_table_fields():  # 2026-12-19: each table row against its own form's rules
		child_meta = frappe.get_meta(tf.options)
		old_rows = {x.name: x for x in (before.get(tf.fieldname) if before else []) or []}
		for row in doc.get(tf.fieldname) or []:
			where = _("{0} row {1}: ").format(_(tf.label or tf.fieldname), row.idx)
			problems += check_row(row, old_rows.get(row.name), child_meta, r, where)
	if problems:
		frappe.throw("<br>".join(problems), title=_("Please check these fields"))
