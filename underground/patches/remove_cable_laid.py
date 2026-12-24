# Last edited: 2026-12-24  (new: Cable Laid section removed from the site's Material tab)
import frappe  # 2026-12-24: database access


def execute():
	"""2026-12-24: user - "remove cable laid section from the material tab": its old rows are deleted (no ERPNext entry
	was ever posted from them on dev or live - checked) and the Material tab of those sites is worked out again, so the
	drum-reading Consumed (e.g. SAM2046's 1000 m) goes away."""
	if not frappe.db.table_exists("UG Site Cable"):
		return  # 2026-12-24: nothing to clean
	sites = frappe.db.sql_list("""select distinct parent from `tabUG Site Cable`
		where parenttype = 'UG Site' and parentfield = 'cable_logs'""")  # 2026-12-24: sites that had Cable Laid rows
	frappe.db.delete("UG Site Cable", {"parenttype": "UG Site", "parentfield": "cable_logs"})  # 2026-12-24: the old rows
	from underground.erp_stock import refresh_site  # 2026-12-24: Material tab rollup written to the database

	for site in sites:
		refresh_site(site)  # 2026-12-24: Consumed / Balance again without the drum readings
