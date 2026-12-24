# Last edited: 2026-12-24
"""2026-12-24: tabUG Site reached MySQL's 65,535-byte row limit ("Row size too large"), so no new field could be added.
Columns of fields that were removed from the site (splicer, area manager, FTV ...) still sit in the table as varchar.
They are turned into TEXT (not counted in the row limit); their old data stays. Runs before the doctype sync."""

import json
import os

import frappe

DOCTYPE = "UG Site"  # 2026-12-24: the table that is full
VARCHAR_TYPES = ("varchar", "char")  # 2026-12-24: column types counted in the row size


def execute():
	table = f"tab{DOCTYPE}"  # 2026-12-24: the site table
	if not frappe.db.table_exists(DOCTYPE):  # 2026-12-24: fresh install - nothing to do
		return
	# 2026-12-24: current fields read from the JSON file (reload_doc would sync the table and hit the same error)
	path = os.path.join(frappe.get_app_path("underground"), "underground", "doctype", "ug_site", "ug_site.json")
	with open(path, encoding="utf8") as f:
		fields = {df["fieldname"] for df in json.load(f)["fields"]}  # 2026-12-24: fields in the JSON
	keep = set(frappe.model.default_fields) | set(frappe.model.child_table_fields) | fields  # 2026-12-24: columns in use
	cols = frappe.db.sql(f"""select column_name, data_type from information_schema.columns
		where table_schema = database() and table_name = %s""", table, as_dict=True)  # 2026-12-24: all columns now
	for c in cols:  # 2026-12-24: leftover varchar columns only
		name, kind = c.get("column_name") or c.get("COLUMN_NAME"), (c.get("data_type") or c.get("DATA_TYPE") or "").lower()
		if name in keep or kind not in VARCHAR_TYPES:
			continue
		frappe.db.sql_ddl(f"alter table `{table}` modify `{name}` text")  # 2026-12-24: TEXT keeps the data, frees row space
