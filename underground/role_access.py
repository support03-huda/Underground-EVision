# Last edited: 2026-12-24  (skip menu reports that no longer exist - live migrate failed on ROW Payment Dashboard; report role lists - Accounts Receivable; new: role home page after login; money mask by role; ERPNext view-only rights by role)
"""2026-12-19: user - "each role gets its own home", "hide money from field roles everywhere", "give COO / Director
view-only ERPNext". All three are driven by UG Settings lists, applied after migrate and when UG Settings is saved.
(Downloads are in access.py.)"""

import json  # 2026-12-19: the record of the ERPNext rights this file gave

import frappe  # 2026-12-19: framework
from frappe.utils import cint  # 2026-12-19: 0 / 1 flags

from underground.utils import ROLE_HOME_DEFAULTS, roles_for  # 2026-12-19: starting home rows; UG Settings role lists

ERP_VIEW_RECORD = "ug_erp_view_given"  # 2026-12-19: global default holding the rights given, so a removed role loses only those
REPORT_RECORD = "ug_report_roles_given"  # 2026-12-19: same, for the report lists below
# 2026-12-19: UG Settings role list -> the ERPNext report it opens (the roles themselves are on the UG Settings screen)
REPORT_LISTS = {"roles_receivable_report": "Accounts Receivable"}


# ------------------------------------------------------------ 1. home page by role

def seed_role_homes():
	"""2026-12-19 (after_migrate): store the starting "Home Page by Role" rows once, so UG Settings shows them."""
	if frappe.db.exists("UG Role Home", {"parent": "UG Settings", "parentfield": "role_home_pages"}):
		return  # 2026-12-19: rows already there (maybe edited by the user): leave them
	rows = [(role, route) for role, route in ROLE_HOME_DEFAULTS if frappe.db.exists("Role", role)]  # 2026-12-19: existing roles only
	for i, (role, route) in enumerate(rows, 1):  # 2026-12-19: written straight to the table, like setup_role_settings
		frappe.get_doc({"doctype": "UG Role Home", "parent": "UG Settings", "parenttype": "UG Settings",
		                "parentfield": "role_home_pages", "idx": i, "role": role, "route": route}).db_insert()


def home_for(user=None):
	"""2026-12-19: the first "Home Page by Role" row whose role the user has (None = Frappe's own home)."""
	roles = set(frappe.get_roles(user or frappe.session.user))  # 2026-12-19: the user's roles
	rows = frappe.get_all("UG Role Home", filters={"parent": "UG Settings", "parentfield": "role_home_pages"},
	                      fields=["role", "route"], order_by="idx")  # 2026-12-19: row order = priority
	for row in rows:
		if row.role in roles and (row.route or "").strip():
			route = row.route.strip()  # 2026-12-19: as typed on the screen
			return route if route.startswith("/") else "/app/" + route  # 2026-12-19: "ug-site" -> "/app/ug-site"
	return None


def login_home(login_manager):
	"""2026-12-19 (on_session_creation): Frappe's login answer takes its home page from flags.home_page first
	(frappe.website.utils.get_home_page), so the login page opens the role's home. A ?redirect-to= link still wins."""
	if frappe.session.data.user_type != "System User":
		return  # 2026-12-19: website users keep Frappe's own home
	route = home_for(login_manager.user)  # 2026-12-19: this user's home
	if route:
		frappe.local.flags.home_page = route  # 2026-12-19: read by set_user_info right after this hook


# ------------------------------------------------------------ 2. money mask by role

def money_levels():
	"""2026-12-19: {doctype: {permlevels}} holding a field marked Mask, for this app's doctypes. A child table's masked
	fields are checked on its parent's rights (Frappe: meta.get_masked_fields with parenttype), so they count for the
	parent. Read from the doctypes themselves - a field marked Mask later is covered without a code change."""
	modules = frappe.get_all("Module Def", filters={"app_name": "underground"}, pluck="name")  # 2026-12-19: this app's modules
	out = {}  # 2026-12-19: doctype -> levels
	for dt in frappe.get_all("DocType", filters={"module": ["in", modules or [""]]}, pluck="name"):
		meta = frappe.get_meta(dt)  # 2026-12-19: fields with their Mask flag and level
		levels = {cint(df.permlevel) for df in meta.fields if cint(df.get("mask"))}  # 2026-12-19: levels holding masked fields
		if not levels:
			continue
		if meta.istable:  # 2026-12-19: child table: its parents' rights decide
			for parent in frappe.get_all("DocField", filters={"fieldtype": ["in", ["Table", "Table MultiSelect"]],
			                                                 "options": dt, "parenttype": "DocType"}, pluck="parent"):
				out.setdefault(parent, set()).update(levels)
		else:
			out.setdefault(dt, set()).update(levels)
	return out


def sync_money_mask():
	"""2026-12-19: UG Settings -> See Money: those roles get "Mask" (= see real values) on the levels of the money
	fields; every other role sees XXXXXXXX. Keep a role that types amounts in the list (FF1: ROW money, penalties) - a
	level's edit right is no guide, field roles edit level 0 where the PO line rates sit. Both rule tables are set, so
	it also holds if Role Permissions Manager made custom rules."""
	allowed = roles_for("roles_see_money")  # 2026-12-19: roles that see real money (System Manager always)
	for dt, levels in money_levels().items():
		for table in ("DocPerm", "Custom DocPerm"):  # 2026-12-19: Custom DocPerm replaces DocPerm when present
			for p in frappe.get_all(table, filters={"parent": dt, "permlevel": ["in", list(levels)]},
			                        fields=["name", "role", "mask"]):
				want = 1 if p.role in allowed else 0  # 2026-12-19: the list alone decides
				if cint(p.mask) != want:
					frappe.db.set_value(table, p.name, "mask", want, update_modified=False)  # 2026-12-19: only changed rows
		frappe.clear_cache(doctype=dt)  # 2026-12-19: rules are cached per doctype
	frappe.cache.delete_keys("masked_fields::")  # 2026-12-19: per-user masked field cache (meta.get_masked_fields)


# ------------------------------------------------------------ 3. ERPNext view-only rights by role

def menu_erp_links():
	"""2026-12-19: ERPNext doctypes and reports the Underground side menu opens (read from the menu, like look.py)."""
	from underground.look import ug_doctypes, ug_reports  # 2026-12-19: same menu lists the look uses

	modules = set(frappe.get_all("Module Def", filters={"app_name": "underground"}, pluck="name"))  # 2026-12-19: ours
	doctypes = {dt for dt in ug_doctypes() if frappe.db.get_value("DocType", dt, "module") not in modules}  # 2026-12-19: not ours
	reports = {r for r in ug_reports() if frappe.db.exists("Report", r)  # 2026-12-24: a menu link to a deleted report is skipped
	           and frappe.db.get_value("Report", r, "module") not in modules}  # 2026-12-19: not ours
	return doctypes, reports


def sync_erp_view():
	"""2026-12-19: UG Settings -> See ERPNext Books and Stock: view rights (read / report / print) on the ERPNext
	doctypes of the Underground menu, the ledgers its reports read, the lookups their filters use, and the reports
	themselves. Never narrows a rule a role already has. What was given is recorded, so a role taken off the list loses
	exactly that and nothing else."""
	from underground.erp_stock import (FINANCE_LOOKUPS, FINANCE_PERMS, LOOKUPS, STOCK_LEDGERS, VIEW_FLAGS, has_perm_row,
	                                   set_role_perm)  # 2026-12-19: the app's own lists of ERPNext books / ledgers / lookups

	roles = {r for r in roles_for("roles_erp_view") if r != "System Manager" and frappe.db.exists("Role", r)}  # 2026-12-19
	given = json.loads(frappe.db.get_default(ERP_VIEW_RECORD) or "{}")  # 2026-12-19: {"perms": [[dt, role]], "reports": [[r, role]]}
	perms = [tuple(x) for x in given.get("perms", [])]  # 2026-12-19: rules this file made earlier
	reports_given = [tuple(x) for x in given.get("reports", [])]  # 2026-12-19: report roles this file added earlier

	# 2026-12-19: a role taken off the list: remove only what this file gave it
	for dt, role in [x for x in perms if x[1] not in roles]:
		frappe.db.delete("Custom DocPerm", {"parent": dt, "role": role, "permlevel": 0, "write": 0})  # 2026-12-19: view rows only
		frappe.clear_cache(doctype=dt)
	for report, role in [x for x in reports_given if x[1] not in roles]:
		name = frappe.db.get_value("Custom Role", {"report": report}, "name")  # 2026-12-19: the report's role list
		if name:
			frappe.db.delete("Has Role", {"parent": name, "parenttype": "Custom Role", "role": role})
	perms = [x for x in perms if x[1] in roles]  # 2026-12-19: still given
	reports_given = [x for x in reports_given if x[1] in roles]  # 2026-12-19: still given

	doctypes, reports = menu_erp_links()  # 2026-12-19: what the menu opens
	ledgers = {frappe.db.get_value("Report", r, "ref_doctype") for r in reports} - {None}  # 2026-12-19: GL Entry, Stock Ledger Entry ...
	# 2026-12-19: + the books the UG documents post to (FINANCE_PERMS: Journal Entry too - Accounts Receivable reads it) and
	# the stock ledgers (Bin). Employee (personal details) stays with the HR rules - it is not books or stock
	views = (doctypes | ledgers | set(FINANCE_PERMS) | set(STOCK_LEDGERS)) - {"Employee"}
	for role in sorted(roles):
		for dt in sorted(views):
			if frappe.db.exists("DocType", dt) and not has_perm_row(dt, role):  # 2026-12-19: never narrow a wider rule
				set_role_perm(dt, role, VIEW_FLAGS)
				perms.append((dt, role))
		for dt in sorted(set(LOOKUPS) | set(FINANCE_LOOKUPS)):  # 2026-12-19: report filters / form links look these up
			if frappe.db.exists("DocType", dt) and not has_perm_row(dt, role):
				set_role_perm(dt, role, ("read", "select", "report"))
				perms.append((dt, role))
		for report in sorted(reports):
			if add_report_role(report, role):
				reports_given.append((report, role))
	frappe.db.set_default(ERP_VIEW_RECORD, json.dumps({"perms": sorted(set(perms)), "reports": sorted(set(reports_given))}))


def add_report_role(report, role):
	"""2026-12-19: add a role to a standard report the way the Role Permission for Page and Report screen does
	(Custom Role). True when it was added now."""
	if not frappe.db.exists("Report", report):
		return False  # 2026-12-24: report deleted (e.g. ROW Payment Dashboard) - nothing to give
	name = frappe.db.get_value("Custom Role", {"report": report}, "name")  # 2026-12-19: the report's own list, if made
	doc = frappe.get_doc("Custom Role", name) if name else frappe.get_doc(
		{"doctype": "Custom Role", "report": report, "roles": [{"role": r.role} for r in frappe.get_doc("Report", report).roles]})
	if role in {r.role for r in doc.roles}:
		return False  # 2026-12-19: already there (given by someone else - not recorded, never removed here)
	doc.append("roles", {"role": role})
	doc.save(ignore_permissions=True) if name else doc.insert(ignore_permissions=True)
	return True


def sync_report_lists():
	"""2026-12-19: UG Settings report lists (REPORT_LISTS): add the listed roles to the report; a role taken off loses
	only what this gave (recorded). The doctypes the report reads come from erp_stock (Accounts: books + lookups)."""
	given = {tuple(x) for x in json.loads(frappe.db.get_default(REPORT_RECORD) or "[]")}  # 2026-12-19: [report, role] given
	keep = set()  # 2026-12-19: given and still wanted
	for key, report in REPORT_LISTS.items():
		if not frappe.db.exists("Report", report):
			continue  # 2026-12-19: ERPNext not installed / report renamed
		roles = {r for r in roles_for(key) if r != "System Manager" and frappe.db.exists("Role", r)}  # 2026-12-19
		for report_, role in [x for x in given if x[0] == report and x[1] not in roles]:  # 2026-12-19: taken off the list
			name = frappe.db.get_value("Custom Role", {"report": report_}, "name")
			if name:
				frappe.db.delete("Has Role", {"parent": name, "parenttype": "Custom Role", "role": role})
		for role in sorted(roles):
			if add_report_role(report, role) or (report, role) in given:
				keep.add((report, role))  # 2026-12-19: ours to remove later
	frappe.db.set_default(REPORT_RECORD, json.dumps(sorted(keep)))


# ------------------------------------------------------------ run

def sync_access():
	"""2026-12-19: apply the UG Settings role lists (money mask, ERPNext view-only, report lists)."""
	sync_money_mask()
	sync_erp_view()
	sync_report_lists()  # 2026-12-19: Accounts Receivable for UG Accounts
	frappe.clear_cache()  # 2026-12-19: boot / permission caches of every user


def after_migrate():
	"""2026-12-19 (after_migrate): starting home rows, then the role lists (migrate re-reads the doctype rules)."""
	seed_role_homes()
	sync_access()
