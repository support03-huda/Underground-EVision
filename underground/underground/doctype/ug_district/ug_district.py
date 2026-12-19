# Last edited: 2026-12-01
# Copyright (c) 2026, huda and contributors
# For license information, please see license.txt

import re

import frappe
from frappe import _
from frappe.model.document import Document


class UGDistrict(Document):
	def validate(self):
		# 2026-12-01: the Area Code (RTO style, e.g. MH12 for Pune) starts the Project ID of the district's new sites
		self.area_code = re.sub(r"[^A-Z0-9]", "", (self.area_code or "").upper()) or None
		if self.area_code and not re.fullmatch(r"[A-Z]{2}\d{1,3}", self.area_code):
			frappe.throw(_("Area Code is the state letters and the area number, e.g. MH12."))
