# Last edited: 2026-11-28
import frappe


def execute():
	"""2026-11-28: ATC only (no ATOC): billing stages, certificates and invoice documents follow."""
	frappe.db.sql("""update `tabUG Billing Milestone` set certificate = 'ATC',
		milestone = if(milestone = 'ATOC', 'ATC - Execution', milestone) where certificate = 'ATOC'""")
	# stages already billed keep counting as billed under the new name (no double billing of the 40%)
	frappe.db.sql("update `tabUG Invoice Milestone` set milestone = 'ATC - Execution' where milestone = 'ATOC'")
	if frappe.db.has_column("UG Invoice Milestone", "certificate"):
		frappe.db.sql("update `tabUG Invoice Milestone` set certificate = 'ATC' where certificate = 'ATOC'")
	frappe.db.sql("update `tabUG Billing Certificate` set certificate_type = 'ATC' where certificate_type = 'ATOC'")
	frappe.db.sql("update `tabUG Invoice` set certificate_type = 'ATC' where certificate_type = 'ATOC'")
	frappe.db.sql("""update `tabUG Invoice Document` set document_type = 'ATC Certificate'
		where document_type = 'ATC / ATOC Certificate'""")
