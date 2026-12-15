// Last edited: 2026-12-15  (budget is made in the UG Site's ROW tab - this form is the approval record: view, Send Again, COO / CFO decision; new: ROW Budget form)
// Copyright (c) 2026, huda and contributors

frappe.ui.form.on("UG ROW Budget", {
	refresh(frm) {
		ug_row_indicator(frm);  // 2026-12-15: status colour
		frm.set_read_only(true);  // 2026-12-15: lines come from the site's ROW tab (Rate / m on each ROW row)
		frm.disable_save();  // 2026-12-15: nothing to save here
		const editable = ["Draft", "Needs Correction", "Rejected"].includes(frm.doc.status);  // 2026-12-15: before it is sent
		if (!frm.is_new() && editable && ug_can("roles_row_manager")) {  // 2026-12-15: send again from the site's ROW rows
			frm.add_custom_button(__("Send Again from ROW Tab"), () => frappe.call({
				method: "underground.row_money.send_site_budget", args: { site: frm.doc.ug_site }, freeze: true,
			}).then(() => frm.reload_doc())).addClass("btn-primary");
		}
		if (frm.doc.ug_site) {  // 2026-12-15: rates / lengths are changed in the site's ROW tab
			frm.add_custom_button(__("Open Site ROW Tab"), () => frappe.set_route("Form", "UG Site", frm.doc.ug_site));
		}
		ug_row_decide_buttons(frm);  // 2026-12-15: COO / CFO Approve / Needs Correction / Reject
		if (frm.doc.status === "Approved" && ug_can("roles_row_manager")) {  // 2026-12-15: next steps from the budget
			frm.add_custom_button(__("Payment Request"), () => frappe.new_doc("UG ROW Payment Request", { ug_site: frm.doc.ug_site }), __("Create"));
			frm.add_custom_button(__("Budget Extension"), () => frappe.new_doc("UG ROW Budget Extension", { ug_site: frm.doc.ug_site }), __("Create"));
		}
	},
});
