// Last edited: 2026-12-02
// Copyright (c) 2026, huda and contributors

frappe.ui.form.on("UG Daily Progress", {
	setup(frm) {
		frm.set_query("ug_site", () => ({
			filters: { execution_release_date: ["is", "set"], final_ug_status: "Active" },
		}));
	},

	onload(frm) {
		if (frm.is_new() && frm.doc.ug_site) frm.trigger("ug_site");
	},

	// 2026-11-28: Approve / Reject buttons for the roles in UG Settings -> Who Can Do What -> Approve Daily Progress
	refresh(frm) {
		const roles = (frappe.boot.ug_roles || {}).roles_dpr_approve || [];
		const allowed = frappe.session.user === "Administrator" || roles.some((r) => frappe.user.has_role(r));
		if (frm.is_new() || !allowed) return;
		const path = "underground.underground.doctype.ug_daily_progress.ug_daily_progress.";
		if (frm.doc.approval_status !== "Approved") {
			frm.add_custom_button(__("Approve"), () =>
				frappe.call(path + "approve", { name: frm.doc.name }).then(() => frm.reload_doc()));
		}
		// 2026-12-01: send back to the team with remarks; they correct it and it comes back as Pending
		if (frm.doc.approval_status === "Pending") {
			frm.add_custom_button(__("Needs Correction"), () =>
				frappe.prompt({ fieldname: "reason", fieldtype: "Small Text", label: __("Correction needed"), reqd: 1 }, (v) =>
					frappe.call(path + "needs_correction", { name: frm.doc.name, reason: v.reason }).then(() => frm.reload_doc()),
				__("Needs Correction")));
		}
		if (frm.doc.approval_status !== "Rejected") {
			frm.add_custom_button(__("Reject"), () =>
				frappe.prompt({ fieldname: "reason", fieldtype: "Small Text", label: __("Reason"), reqd: 1 }, (v) =>
					frappe.call(path + "reject", { name: frm.doc.name, reason: v.reason }).then(() => frm.reload_doc()),
				__("Reject")));
		}
	},

	ug_site(frm) {
		if (!frm.doc.ug_site) return;
		frappe.db.get_value("UG Site", frm.doc.ug_site, ["ibd_included", "work_type"]).then(({ message }) => {
			const show = message && (message.ibd_included || ["IBD", "FTTB"].includes(message.work_type));
			frm.set_value("show_ibd", show ? 1 : 0);
		});
	},
});

// 2026-12-02: review box - approved / waiting / rejected or needs correction with the PM's remarks, fix and resend
frappe.ui.form.on("UG Daily Progress", {
	refresh(frm) {
		const d = frm.doc;
		if (frm.is_new() || !d.approval_status) return;
		const back = ["Rejected", "Needs Correction"].includes(d.approval_status);
		ug_review_box(frm, [{
			title: __("PM approval"), status: __(d.approval_status),
			state: back ? "rejected" : d.approval_status === "Approved" ? "approved" : "pending",
			text: d.approval_status === "Pending" ? __("Waiting for the Project Manager") : "",
			reason: d.rejection_reason, by: d.approved_by, on: d.approved_on,
			actions: back && frm.perm[0] && frm.perm[0].write ? [
				{ label: __("Correct the DPR"), primary: 1, click: () => ug_goto_field(frm, "td_km") },
				{ label: __("Resubmit for Approval"), click: () => frappe.call({
					method: "underground.underground.doctype.ug_daily_progress.ug_daily_progress.resubmit",
					args: { name: d.name }, freeze: true }).then(() => frm.reload_doc()) },
			] : [],
		}]);
	},
});
