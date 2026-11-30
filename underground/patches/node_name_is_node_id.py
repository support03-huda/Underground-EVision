# Last edited: 2026-11-27
import frappe

LINKED = ("ROW Application", "UG Daily Progress", "UG Punch Point", "UG Material Request", "UG Material Reco",
          "UG Vendor Commercial")


def execute():
	"""2026-11-27: Node ID is the site's only name: Node Name = Node ID on sites and the records that copy it."""
	frappe.db.sql("update `tabUG Site` set node_name = node_id")
	for doctype in LINKED:
		if frappe.db.exists("DocType", doctype) and frappe.get_meta(doctype).has_field("node_name") 				and frappe.get_meta(doctype).has_field("ug_site" if doctype != "UG Vendor Commercial" else "site"):
			link = "ug_site" if doctype != "UG Vendor Commercial" else "site"
			frappe.db.sql(f"""update `tab{doctype}` d join `tabUG Site` s on s.name = d.`{link}`
				set d.node_name = s.node_id""")
