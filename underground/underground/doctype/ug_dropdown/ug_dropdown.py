# Last edited: 2026-12-16  (new: dropdown master - its options become the live dropdown; options the system acts on stay)
# Copyright (c) 2026, huda and contributors

import frappe
from frappe import _
from frappe.model.document import Document


class UGDropdown(Document):
	def validate(self):
		# 2026-12-16: trimmed, no blank or repeated option
		seen = set()
		for row in self.options:
			row.option = (row.option or "").strip()
			if row.option in seen:
				frappe.throw(_("Row {0}: {1} is already in the list.").format(row.idx, frappe.bold(row.option)))
			seen.add(row.option)
		# 2026-12-16: an option the system acts on (a status the workflow checks) cannot be removed or renamed
		from underground.dropdowns import system_options

		before = self.get_doc_before_save()
		kept = system_options(self.document_type, self.field_name, [r.option for r in (before.options if before else self.options)])
		missing = [o for o in kept if o not in seen]
		if missing:
			frappe.throw(_("These options are used by the system and must stay: {0}").format(", ".join(missing)),
			             title=_("Used by System"))
		for row in self.options:  # 2026-12-16: the flag follows the code, not the user
			row.used_by_system = int(row.option in kept)

	def on_update(self):
		from underground.dropdowns import apply

		apply(self)  # 2026-12-16: the form's dropdown now lists these options
