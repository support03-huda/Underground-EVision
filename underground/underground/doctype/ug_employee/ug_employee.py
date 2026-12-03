# Last edited: 2026-12-03
# Copyright (c) 2026, huda and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document

# 2026-12-03: the designation an employee gets from the UG role of the linked login (role sheet), when none is picked
ROLE_DESIGNATION = {
	"UG COO": "COO",
	"UG Management Representative": "Management Coordinator",
	"UG MIS": "MIS",
	"UG Project Manager": "Project Manager",
	"UG Execution Team": "Supervisor",
	"UG Survey Team": "Survey",
	"UG FF1 ATC": "ROW / ATC",
	"UG Material": "Material",
	"UG Billing Invoicing": "Billing & Invoicing",
	"UG CFO": "CFO",
	"UG Accounts": "Accounts",
	"UG Group Director": "Group Director",
	"UG Group Advisor": "Group Advisor",
}


def designation_for(user):
	"""2026-12-03: designation matching the login's UG role (first match in the role-sheet order), else None."""
	if not user:
		return None
	roles = set(frappe.get_roles(user))
	return next((d for role, d in ROLE_DESIGNATION.items() if role in roles), None)


class UGEmployee(Document):
	def validate(self):
		# 2026-12-03: no designation (or "Other") takes the one of the linked login's role
		if self.user and self.designation in (None, "", "Other"):
			self.designation = designation_for(self.user) or self.designation
