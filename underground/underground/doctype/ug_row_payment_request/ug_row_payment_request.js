// Last edited: 2026-12-15  (new: ROW Payment Request form - live budget, COO / CFO decision, Accounts release)
// Copyright (c) 2026, huda and contributors

frappe.ui.form.on("UG ROW Payment Request", {
	setup(frm) {
		frm.set_query("purpose", () => ({ filters: { disabled: 0 } }));  // 2026-12-15
		frm.set_query("row_authority", () => ({ filters: frm.doc.authority_type ? { authority_type: frm.doc.authority_type } : {} }));
	},
	refresh(frm) {
		ug_row_indicator(frm);
		ug_row_budget_headline(frm);
		const editable = frm.is_new() || frm.doc.status === "Needs Correction";  // 2026-12-15: saving sends it again
		frm.set_read_only(!editable);
		if (editable && !frm.is_new()) frm.page.set_primary_action(__("Send Again"), () => frm.save());
		ug_row_decide_buttons(frm);
		if (frm.doc.status === "Approved" && frm.doc.payment_status !== "Paid" && ug_can("roles_row_accounts")) {
			frm.add_custom_button(__("Release Payment"), () => release(frm)).addClass("btn-primary");  // 2026-12-15
		}
	},
	ug_site: (frm) => ug_row_budget_headline(frm),
});

// 2026-12-15: Accounts - payment date, mode (incl. Demand Draft), DD / UTR no, amount, proof
function release(frm) {
	const d = new frappe.ui.Dialog({
		title: __("Release Payment {0}", [frm.docname]),
		fields: [
			{ fieldname: "payment_date", fieldtype: "Date", label: __("Payment Date"), reqd: 1, default: frappe.datetime.get_today() },
			{ fieldname: "payment_mode", fieldtype: "Link", options: "UG Payment Mode", label: __("Payment Mode"), reqd: 1 },
			{ fieldname: "reference_no", fieldtype: "Data", label: __("DD / UTR / Reference No"), reqd: 1 },
			{ fieldname: "released_amount", fieldtype: "Currency", options: "INR", label: __("Amount Released"), default: frm.doc.amount, reqd: 1 },
			{ fieldname: "payment_proof", fieldtype: "Attach", label: __("Payment Proof") },
		],
		primary_action_label: __("Release"),
		primary_action(v) {
			frappe.call({ method: "underground.row_money.release_payment", args: Object.assign({ name: frm.docname }, v), freeze: true })
				.then(() => { d.hide(); frm.reload_doc(); });
		},
	});
	d.show();
}
