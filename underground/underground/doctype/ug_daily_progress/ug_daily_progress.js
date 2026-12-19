// Last edited: 2026-12-19  (red and green flags at the top of the DPR - photo distance from the KMZ route, T&D measured from the Start / End photos; 2026-12-02)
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

// 2026-12-19: user - "DPR red flags and green flags should appear on the DPR page above". Each photo's flag (set by the server
// from UG Settings -> Photo Max Distance: red = far from the KMZ route, green = on it) and whether T&D could be measured
// from the Start / End photos; red ones first
const UG_RED = "🔴", UG_GREEN = "🟢";  // 2026-12-19: the marks the server puts on a photo's Location flag (utils.distance_flag)
frappe.ui.form.on("UG Daily Progress", {
	refresh(frm) {
		if (frm.is_new()) return;
		const flags = [];  // 2026-12-19: [red?, text]
		(frm.doc.photos || []).forEach((p) => {
			if (!p.location_flag) return;
			const what = `${__("Photo")} ${p.idx}${p.caption ? " - " + p.caption : ""}`;  // 2026-12-19: which photo
			flags.push([p.location_flag.startsWith(UG_RED), `${what}: ${p.location_flag.replace(UG_RED, "").replace(UG_GREEN, "").trim()}`]);
		});
		const port = (key) => (frm.doc.photos || []).some((p) => (p.caption || "").trim().toLowerCase().startsWith(key)
			&& flt(p.latitude) && flt(p.longitude));  // 2026-12-19: same rule as the server (set_td_from_photos)
		const measured = port("start") && port("end");
		flags.push([!measured, measured ? __("T&D measured from the Start / End photos: {0} km", [flt(frm.doc.td_km, 3)])
			: __("T&D not measured - Start and End photos with location are needed")]);  // 2026-12-19
		flags.sort((a, b) => b[0] - a[0]);  // 2026-12-19: red first
		const reds = flags.filter((f) => f[0]).length;
		const html = `<div class="ug-dpr-flags">${flags.map(([red, text]) =>
			`<span class="indicator-pill ${red ? "red" : "green"}">${frappe.utils.escape_html(text)}</span>`).join("")}</div>`;
		frm.dashboard.add_section(html, reds ? __("Red Flags ({0})", [reds]) : __("All Green"));  // 2026-12-19: on top
		frm.dashboard.show();
	},
});
frappe.dom.set_style(`.ug-dpr-flags { display: flex; flex-wrap: wrap; gap: var(--margin-sm); }  /* 2026-12-19: flag pills */`);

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
