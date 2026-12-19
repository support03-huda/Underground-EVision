# Last edited: 2026-12-14  (roles go to the Employee's login; Mobile App access + home tiles per designation; new: designation master - each designation and the login roles it gives)
# Copyright (c) 2026, huda and contributors
"""2026-12-14: user's ask - a master for the UG designations (was a fixed list on UG Employee). Each designation lists
the login roles it gives; an Employee with this UG Designation and a login gets those roles (underground.employee)."""

from frappe.model.document import Document


class UGDesignation(Document):
	pass
