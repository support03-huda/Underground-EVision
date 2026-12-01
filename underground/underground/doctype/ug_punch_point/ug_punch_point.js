// Last edited: 2026-12-01
// Copyright (c) 2026, huda and contributors

frappe.ui.form.on("UG Punch Point", {
	setup(frm) {
		frm.set_query("sub_category", () => ({
			filters: frm.doc.pp_category ? { pp_category: frm.doc.pp_category } : {},
		}));
	},

	pp_category(frm) {
		if (!frm.doc.pp_category) return;
		frappe.db.get_value("PP Category", frm.doc.pp_category, "default_responsible_party").then(({ message }) => {
			if (message && message.default_responsible_party)
				frm.set_value("responsible_party", message.default_responsible_party);
		});
		frm.set_value("sub_category", null);
	},
});

// 2026-12-01: the ROW & ATC team verifies a cleared punch point, or returns it with remarks
frappe.ui.form.on("UG Punch Point", {
	refresh(frm) {
		if (frm.doc.status !== "Closed" || frm.doc.verification_status !== "Pending Verification") return;
		if (!frappe.user.has_role(["UG FF1 ATC", "UG Admin", "System Manager"])) return;
		const method = "underground.underground.doctype.ug_punch_point.ug_punch_point.verify_punch_point";
		frm.add_custom_button(__("Verify"), () =>
			frappe.call({ method, args: { name: frm.doc.name, ok: 1 }, freeze: true }).then(() => frm.reload_doc()), __("Verification"));
		frm.add_custom_button(__("Return"), () => frappe.prompt(
			{ fieldname: "remarks", fieldtype: "Small Text", label: __("Reason"), reqd: 1 },
			({ remarks }) => frappe.call({ method, args: { name: frm.doc.name, ok: 0, remarks }, freeze: true })
				.then(() => frm.reload_doc()), __("Return Punch Point"), __("Return")), __("Verification"));
	},
});
