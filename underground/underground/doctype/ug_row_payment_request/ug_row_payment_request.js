// Last edited: 2026-12-16  (Save keeps it; Send for Approval sends it to the COO, then it is locked; 2026-12-15: fix: new form showed no fields - lock only when not editable)
// Copyright (c) 2026, huda and contributors

frappe.ui.form.on("UG ROW Payment Request", {
	setup(frm) {
		frm.set_query("purpose", () => ({ filters: { disabled: 0 } }));  // 2026-12-15
		frm.set_query("row_authority", () => ({ filters: frm.doc.authority_type ? { authority_type: frm.doc.authority_type } : {} }));
	},
	refresh(frm) {
		ug_row_indicator(frm);
		ug_row_budget_headline(frm);
		const editable = frm.is_new() || ["Draft", "Needs Correction"].includes(frm.doc.status);  // 2026-12-16: + Draft (saved, not sent yet)
		// 2026-12-15: lock only when not editable - set_read_only() ignores its argument and always locks (hid every field on a new request)
		if (!editable) frm.set_read_only();
		// 2026-12-16: user's rule - Save keeps it; "Send for Approval" sends it to the COO (then locked until sent back)
		if (editable && !frm.is_new() && ug_can("roles_row_manager")) {
			frm.page.set_primary_action(__("Send for Approval"), () => {
				const send = () => frappe.call({ method: "underground.row_money.send_for_approval", freeze: true,
					args: { doctype: frm.doctype, name: frm.docname } }).then(() => frm.reload_doc());
				frm.is_dirty() ? frm.save().then(send) : send();  // 2026-12-16: unsaved changes are saved first
			});
		}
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
