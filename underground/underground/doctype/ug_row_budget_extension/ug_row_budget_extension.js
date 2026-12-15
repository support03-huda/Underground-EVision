// Last edited: 2026-12-15  (new: ROW Budget Extension form - live budget, COO / CFO decision)
// Copyright (c) 2026, huda and contributors

frappe.ui.form.on("UG ROW Budget Extension", {
	refresh(frm) {
		ug_row_indicator(frm);
		ug_row_budget_headline(frm);
		const editable = frm.is_new() || frm.doc.status === "Needs Correction";  // 2026-12-15: saving sends it again
		frm.set_read_only(!editable);
		if (editable && !frm.is_new()) frm.page.set_primary_action(__("Send Again"), () => frm.save());
		ug_row_decide_buttons(frm);
	},
	ug_site: (frm) => ug_row_budget_headline(frm),
});
