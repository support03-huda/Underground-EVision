// Last edited: 2026-12-16  (new: dropdown master - system options cannot be deleted)
// Copyright (c) 2026, huda and contributors

frappe.ui.form.on("UG Dropdown Option", {
	before_options_remove(frm, cdt, cdn) {
		// 2026-12-16: an option the workflow checks stays (the server refuses it too)
		if (locals[cdt][cdn].used_by_system) frappe.throw(__("This option is used by the system and cannot be removed."));
	},
});
