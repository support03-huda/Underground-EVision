# Last edited: 2026-12-31  (new: put PM Review back on Material Request Approval Status - the dropdown sync had dropped it)
"""2026-12-31: user saw 'Approval Status cannot be "PM Review"'. The dropdown master sync (dropdowns.sync, after migrate)
rewrote the field without PM Review. The options from the code go back on the field here (patches run before
after_migrate), and the fixed sync then keeps them in the UG Dropdown master."""

import frappe  # 2026-12-31: Frappe API


def execute():  # 2026-12-31: run once on migrate
	from underground.patches.material_request_pm_review import execute as set_options  # 2026-12-31: same work as the 2026-12-30 patch

	set_options()  # 2026-12-31: options from material_approval.CUSTOM_FIELDS onto the live custom field
