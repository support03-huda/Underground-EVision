# Last edited: 2026-12-14  (retired - the Employee is the master now; logic moved to underground.employee; a login that is not a vendor also becomes a Frappe HR employee - punch, attendance, leave; designations from the UG Designation master: the login gets the designation's roles; was a fixed role list here; 2026-12-03)
# Copyright (c) 2026, huda and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


from underground.employee import designation_for, designation_roles  # noqa: F401 - 2026-12-14: moved to employee.py


class UGEmployee(Document):
	def validate(self):
		# 2026-12-03: no designation (or "Other") takes the one of the linked login's role
		if self.user and self.designation in (None, "", "Other"):
			self.designation = designation_for(self.user) or self.designation

	# 2026-12-14: no on_update any more - roles and HR set-up come from the Employee (underground.employee); UG Employee
	# is kept only until its data is moved (patch ug_employee_to_employee), then removed
