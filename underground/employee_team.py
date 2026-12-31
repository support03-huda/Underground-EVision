# Last edited: 2026-12-31  (new: Fiber Team / Gas Pipeline Team - UG dropdowns list only the teams ticked for Underground)
"""2026-12-31: user's ask - one company, two teams that do not mix. Employee > Team says which; Employee Team > Show in
Underground says whose people the Underground dropdowns list. HR forms (leave, salary ...) still list everyone."""

import frappe  # 2026-12-31: framework

TEAM = "custom_team"  # 2026-12-31: Employee field - Team


def ug_team_filter():
	"""2026-12-31: {field: filter} for the employees of the Underground teams; empty before the patch ran."""
	if not frappe.get_meta("Employee").has_field(TEAM):  # 2026-12-31: field not there yet
		return {}  # 2026-12-31: no limit
	return {TEAM: ["in", frappe.get_all("Employee Team", filters={"used_in_underground": 1}, pluck="name")]}  # 2026-12-31


def is_underground(reference_doctype, link_fieldname):
	"""2026-12-31: the dropdown is on an Underground form, or is a field this app added to an ERPNext form (ug_...)."""
	if (link_fieldname or "").startswith("ug_"):  # 2026-12-31: e.g. Project Manager on Stock Entry / Warehouse
		return True  # 2026-12-31: ours
	module = reference_doctype and frappe.db.get_value("DocType", reference_doctype, "module", cache=True)  # 2026-12-31: of the form
	return bool(module) and module in frappe.get_module_list("underground")  # 2026-12-31: module of this app


@frappe.whitelist()
def employee_query(doctype, txt, searchfield, start, page_len, filters=None, as_dict=False, reference_doctype=None, link_fieldname=None):
	"""2026-12-31: every Employee dropdown without a query of its own (hooks standard_queries); the login's rights apply."""
	rows = filters or []  # 2026-12-31: filters of the form
	if isinstance(rows, dict):  # 2026-12-31: {field: value} or {field: [operator, value]}
		rows = [[k, *(v if isinstance(v, (list, tuple)) else ("=", v))] for k, v in rows.items()]  # 2026-12-31: as a list
	else:  # 2026-12-31: a list already
		rows = [list(r) for r in rows]  # 2026-12-31: own copy
	if is_underground(reference_doctype, link_fieldname):  # 2026-12-31: only the UG teams
		rows += [[k, *v] for k, v in ug_team_filter().items()]  # 2026-12-31: Fiber Team
	like = f"%{txt or ''}%"  # 2026-12-31: typed text
	return frappe.get_list("Employee", filters=rows,
	                       or_filters=[["name", "like", like], ["employee_name", "like", like]],
	                       fields=["name", "employee_name"], order_by="employee_name asc", limit_start=int(start or 0),
	                       limit_page_length=int(page_len or 20), as_list=not as_dict)  # 2026-12-31: ID + name
