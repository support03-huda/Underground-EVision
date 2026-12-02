// Last edited: 2026-12-02
// Copyright (c) 2026, huda and contributors
// 2026-12-02: send a test push to the logged-in user's phones and show the push service's answer.

frappe.ui.form.on("UG Push Device", {
	refresh(frm) {
		frm.add_custom_button(__("Send Test Push to My Phones"), () => ug_test_push());
	},
});

function ug_test_push() {
	frappe.call({ method: "underground.push.test_push", freeze: true }).then(({ message: rows }) => {
		const ok = (rows || []).every((r) => r.status === "ok");
		frappe.msgprint({
			title: __("Test Push"), indicator: ok ? "green" : "red",
			message: (rows || []).map((r) => `${frappe.utils.escape_html(r.platform || r.device || "")}: <b>${frappe.utils.escape_html(r.status || "")}</b> ${
				frappe.utils.escape_html(r.message || (r.details && r.details.error) || "")}`).join("<br>") || __("No answer."),
		});
	});
}
