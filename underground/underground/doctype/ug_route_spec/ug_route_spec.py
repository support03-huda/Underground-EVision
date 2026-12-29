# Last edited: 2026-12-29  (new: one row of UG Settings -> Route Specs - ducts / cable / chamber spacing by PO item code; range in km for the range warning)
# Copyright (c) 2026, huda and contributors
# For license information, please see license.txt

from frappe.model.document import Document  # 2026-12-29: plain child row, read by UGSite.set_route_spec


class UGRouteSpec(Document):  # 2026-12-29: one Town Category / Type row of the Airtel route connectivity table
	pass
