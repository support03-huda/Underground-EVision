// Last edited: 2026-12-15  (fix: new form showed no fields - lock only when not editable)
// Copyright (c) 2026, huda and contributors

frappe.ui.form.on("UG ROW Budget Extension", {
	refresh(frm) {
		ug_row_indicator(frm);
		ug_row_budget_headline(frm);
		const editable = frm.is_new() || frm.doc.status === "Needs Correction";  // 2026-12-15: saving sends it again
		// 2026-12-15: lock only when not editable - set_read_only() ignores its argument and always locks (hid every field on a new request)
		if (!editable) frm.set_read_only();
		if (editable && !frm.is_new()) frm.page.set_primary_action(__("Send Again"), () => frm.save());
		ug_row_decide_buttons(frm);
	},
	ug_site: (frm) => ug_row_budget_headline(frm),
});
