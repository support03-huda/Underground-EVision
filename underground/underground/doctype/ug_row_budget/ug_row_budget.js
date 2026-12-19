// Last edited: 2026-12-19  (Open Site ROW Tab opens the site on its ROW tab; Resend for Approval button when Rejected / Needs Correction, with the reason shown; 2026-12-15: budget is made in the UG Site's ROW tab - this form is the approval record: view, Send Again, COO / CFO decision; new: ROW Budget form)
// Copyright (c) 2026, huda and contributors

frappe.ui.form.on("UG ROW Budget", {
	refresh(frm) {
		ug_row_indicator(frm);  // 2026-12-15: status colour
		frm.set_read_only(true);  // 2026-12-15: lines come from the site's ROW tab (Rate / m on each ROW row)
		frm.disable_save();  // 2026-12-15: nothing to save here
		const editable = ["Draft", "Needs Correction", "Rejected"].includes(frm.doc.status);  // 2026-12-15: before it is sent
		if (!frm.is_new() && editable && ug_can("roles_row_manager")) {  // 2026-12-15: send again from the site's ROW rows
			const resend = frm.doc.status !== "Draft";  // 2026-12-19: rejected / sent back -> "Resend"
			frm.add_custom_button(resend ? __("Resend for Approval") : __("Send for Approval"), () =>  // 2026-12-19: clear label
				frappe.confirm(__("Send ROW Budget {0} to the COO? Length and Rate / m are taken from the site's ROW tab.", [frm.doc.name]),  // 2026-12-19
					() => frappe.call({ method: "underground.row_money.send_site_budget", args: { site: frm.doc.ug_site }, freeze: true })
						.then(() => frm.reload_doc()))).addClass("btn-primary");  // 2026-12-15: rebuilt from the site and sent
			const reason = frm.doc.cfo_remarks || frm.doc.coo_remarks;  // 2026-12-19: CFO's reason, else the COO's
			if (resend && reason) {  // 2026-12-19: why it came back, above the form
				frm.dashboard.set_headline(`${__("{0} - reason", [__(frm.doc.status)])}: ${frappe.utils.escape_html(reason)}`);  // 2026-12-19
			}
		}
		if (frm.doc.ug_site) {  // 2026-12-15: rates / lengths are changed in the site's ROW tab
			frm.add_custom_button(__("Open Site ROW Tab"), () => ug_open_site_tab(frm.doc.ug_site, "tab_row"));  // 2026-12-19: on the ROW tab
		}
		ug_row_decide_buttons(frm);  // 2026-12-15: COO / CFO Approve / Needs Correction / Reject
		if (frm.doc.status === "Approved" && ug_can("roles_row_manager")) {  // 2026-12-15: next steps from the budget
			frm.add_custom_button(__("Payment Request"), () => frappe.new_doc("UG ROW Payment Request", { ug_site: frm.doc.ug_site }), __("Create"));
			frm.add_custom_button(__("Budget Extension"), () => frappe.new_doc("UG ROW Budget Extension", { ug_site: frm.doc.ug_site }), __("Create"));
		}
	},
});
