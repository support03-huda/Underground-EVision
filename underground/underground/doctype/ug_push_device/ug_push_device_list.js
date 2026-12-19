// Last edited: 2026-12-02
// 2026-12-02: test push button on the list

frappe.listview_settings["UG Push Device"] = {
	onload(list) {
		list.page.add_inner_button(__("Send Test Push to My Phones"), () => frappe.call({ method: "underground.push.test_push", freeze: true }).then(({ message: rows }) => frappe.msgprint({ title: __("Test Push"), message: (rows || []).map((r) => `${frappe.utils.escape_html(r.platform || "")}: <b>${frappe.utils.escape_html(r.status || "")}</b> ${frappe.utils.escape_html(r.message || (r.details && r.details.error) || "")}`).join("<br>") || __("No answer.") })));
	},
};

