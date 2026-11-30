// Last edited: 2026-11-23
// Copyright (c) 2026, huda and contributors

const GRN_METHOD = "underground.underground.doctype.ug_grn.ug_grn";

frappe.ui.form.on("UG GRN", {
	setup(frm) {
		frm.set_query("material_order", () => ({ filters: { status: ["in", ["Ordered", "Partly Received"]] } }));
	},

	refresh(frm) {
		const posted = frm.doc.grn_status === "Posted";
		// 2026-11-23: set_read_only() takes no argument and always locks the form (no Add Row): call it only when Posted
		if (posted) frm.set_read_only();
		if (posted) frm.set_intro(__("Posted to stock on {0}.", [frappe.datetime.str_to_user(frm.doc.approved_on)]), "green");
		if (frm.is_new()) return;
		const call = (method, args) => frappe.call({ method: `${GRN_METHOD}.${method}`, args: { name: frm.doc.name, ...args }, freeze: true })
			.then(() => frm.reload_doc());
		if (frm.doc.grn_status === "Draft") {
			frm.add_custom_button(__("Verify"), () => {
				if (frm.is_dirty()) return frm.save().then(() => call("verify"));
				call("verify");
			}).addClass("btn-primary");
		}
		if (frm.doc.grn_status === "Verified" && frappe.user.has_role(["UG Material Team", "UG Admin", "System Manager"])) {
			frm.add_custom_button(__("Approve & Post Stock"), () =>
				frappe.confirm(__("Post the accepted quantities to {0}?", [frm.doc.warehouse]), () => call("post"))).addClass("btn-primary");
		}
		if (frm.doc.grn_status !== "Rejected") {
			frm.add_custom_button(__("Reject"), () =>
				frappe.prompt({ fieldname: "reason", fieldtype: "Small Text", label: __("Reason"), reqd: 1 },
					({ reason }) => call("reject", { reason }), __("Reject GRN"), __("Reject")));
		}
	},

	material_order(frm) {
		if (!frm.doc.material_order) return;
		frappe.call({ method: `${GRN_METHOD}.get_order_items`, args: { material_order: frm.doc.material_order } })
			.then(({ message }) => {
				frm.clear_table("items");
				(message.items || []).forEach((row) => frm.add_child("items", row));
				if (!frm.doc.warehouse && message.warehouse) frm.set_value("warehouse", message.warehouse);
				if (!frm.doc.invoice_no && message.challan) frm.set_value("invoice_no", message.challan);
				frm.refresh_field("items");
				if (!(message.items || []).length) frappe.msgprint(__("Everything on this order is already received."));
			});
	},
});

frappe.ui.form.on("UG GRN Item", {
	received_qty(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		frappe.model.set_value(cdt, cdn, "accepted_qty", row.received_qty);
	},
	accepted_qty(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		frappe.model.set_value(cdt, cdn, "rejected_qty", flt(flt(row.received_qty) - flt(row.accepted_qty), 3));
	},
});
