// Last edited: 2026-12-16  (verified by the PM / FF1 team - roles from UG Settings -> Verify Punch Point; 2026-12-11: Save -> Verify -> Submit: Verify / Return on the form, Submit only once Verified; 2026-12-02)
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

// 2026-12-01: a cleared punch point is verified, or returned with remarks (2026-12-16: by the PM / FF1 team)
frappe.ui.form.on("UG Punch Point", {
	refresh(frm) {
		// 2026-12-11: user's ask - Save -> Verify -> Submit. Frappe's Submit shows only once Verified (the server checks too)
		if (frm.doc.docstatus === 0 && !frm.is_new() && !frm.is_dirty() && frm.doc.verification_status !== "Verified") {
			frm.page.clear_primary_action();
		}
		if (frm.doc.docstatus !== 0 || frm.doc.status !== "Closed" || frm.doc.verification_status !== "Pending Verification") return;
		if (!frappe.user.has_role((frappe.boot.ug_roles || {}).roles_punch_point_verify || [])) return;  // 2026-12-16: UG Settings -> Verify Punch Point
		if (frm.is_dirty()) return;  // saved first
		const method = "underground.underground.doctype.ug_punch_point.ug_punch_point.verify_punch_point";
		frm.add_custom_button(__("Return"), () => frappe.prompt(
			{ fieldname: "remarks", fieldtype: "Small Text", label: __("Reason"), reqd: 1 },
			({ remarks }) => frappe.call({ method, args: { name: frm.doc.name, ok: 0, remarks }, freeze: true })
				.then(() => frm.reload_doc()), __("Return Punch Point"), __("Return")));
		frm.add_custom_button(__("Verify"), () =>
			frappe.call({ method, args: { name: frm.doc.name, ok: 1 }, freeze: true }).then(() => frm.reload_doc())).addClass("btn-primary");
	},
});

// 2026-12-02: review box - verification by the PM / FF1 team (2026-12-16); a returned punch point shows why, fix and close again
frappe.ui.form.on("UG Punch Point", {
	refresh(frm) {
		const d = frm.doc;
		if (frm.is_new() || !d.verification_status) return ug_review_box(frm, []);
		const returned = d.verification_status === "Returned";
		ug_review_box(frm, [{
			title: __("Verification (PM / FF1)")  /* 2026-12-16 */, status: __(d.verification_status),
			state: returned ? "rejected" : d.verification_status === "Verified" ? "approved" : "pending",
			text: d.verification_status === "Pending Verification" ? __("Waiting for the PM / FF1 team")  /* 2026-12-16 */ : "",
			reason: d.verification_remarks, by: d.verified_by, on: d.verified_on,
			actions: returned && frm.perm[0] && frm.perm[0].write ? [
				{ label: __("Fix and Close Again"), primary: 1, click: () => ug_goto_field(frm, "action_taken") },
			] : [],
		}]);
	},
});
