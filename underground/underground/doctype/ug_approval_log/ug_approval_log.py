# Last edited: 2026-12-04
# Copyright (c) 2026, huda and contributors
"""2026-12-04: one line per decision taken in the Approval Inbox (who, what, Approved / Rejected / Sent Back, remarks).
Feeds the inbox's "Approved today" / "Rejected today" counts and the timeline of each item."""

from frappe.model.document import Document


class UGApprovalLog(Document):
	pass
