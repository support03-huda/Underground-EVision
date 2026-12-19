# Last edited: 2026-12-01
import frappe


def execute():
	"""2026-12-01: a survey marked Done now needs PM approval. Surveys Done before this change are taken as approved."""
	frappe.db.sql("""update `tabUG Site` set survey_approval_status = 'Approved'
		where survey_status = 'Done' and ifnull(survey_approval_status, '') = ''""")
