// Last edited: 2026-12-19  (Authority Type / Office dropdowns show only the site's own ROW authorities; 2026-12-16: Save keeps it; Send for Approval sends it to the COO, then it is locked; 2026-12-15: fix: new form showed no fields - lock only when not editable)
// Copyright (c) 2026, huda and contributors

frappe.ui.form.on("UG ROW Payment Request", {
	setup(frm) {
		frm.set_query("purpose", () => ({ filters: { disabled: 0 } }));  // 2026-12-15
		// 2026-12-19: user - only the authorities picked on the site (e.g. GP, NP), not all of them
		frm.set_query("authority_type", () => ({ filters: { name: ["in", ug_site_auth(frm).types] } }));
		frm.set_query("row_authority", () => ({ filters: Object.assign(
			ug_site_auth(frm).offices.length > 1 ? { name: ["in", ug_site_auth(frm).offices] } : {},  // 2026-12-19: site's offices (when named)
			{ authority_type: frm.doc.authority_type ? frm.doc.authority_type : ["in", ug_site_auth(frm).types] }) }));  // 2026-12-19: of the site's types
	},
	onload: (frm) => ug_load_site_auth(frm),  // 2026-12-19: the site's authorities for the dropdowns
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
	ug_site(frm) {
		ug_row_budget_headline(frm);
		ug_load_site_auth(frm);  // 2026-12-19: another site - its own authorities
		frm.set_value({ authority_type: null, row_authority: null });  // 2026-12-19: the old site's choice no longer fits
	},
});

// 2026-12-19: the site's ROW authorities (ROW tab rows) - only these are offered in the dropdowns
function ug_load_site_auth(frm) {
	frm._ug_site_auth = { types: [""], offices: [""] };  // 2026-12-19: nothing until loaded ("" keeps the "in" filter valid)
	if (!frm.doc.ug_site) return;
	frappe.call({ method: "underground.row_money.site_authorities", args: { site: frm.doc.ug_site } }).then((r) => {
		const rows = r.message || [];
		frm._ug_site_auth = {
			types: [...new Set(rows.map((x) => x.authority_type).filter(Boolean))].concat([""]),  // 2026-12-19: GP, NP ...
			offices: [...new Set(rows.map((x) => x.row_authority).filter(Boolean))].concat([""]),  // 2026-12-19: their offices
		};
	});
}
const ug_site_auth = (frm) => frm._ug_site_auth || { types: [""], offices: [""] };  // 2026-12-19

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
