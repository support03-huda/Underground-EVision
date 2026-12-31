// Last edited: 2026-12-31  (new: Create Users for the ticked employees, as on the IPTECH site)
(function () { // 2026-12-31: keeps ERPNext's own list settings
	const s = (frappe.listview_settings.Employee = frappe.listview_settings.Employee || {}); // 2026-12-31
	const earlier = s.onload; // 2026-12-31: ERPNext / HR onload
	s.onload = function (list) { // 2026-12-31
		if (earlier) earlier.apply(this, arguments); // 2026-12-31: theirs first
		if (!frappe.model.can_create("Employee")) return; // 2026-12-31: HR / Admin only
		list.page.add_actions_menu_item(__("Create Users"), () => dialog(list), false); // 2026-12-31: Actions menu
	}; // 2026-12-31

	// 2026-12-31: one first password for all; username and roles of each come from the server
	function dialog(list) {
		const names = list.get_checked_items(true); // 2026-12-31: ticked employees
		const d = new frappe.ui.Dialog({ // 2026-12-31
			title: __("Create Users for {0} employees", [names.length]), // 2026-12-31
			fields: [ // 2026-12-31
				{ fieldtype: "Password", fieldname: "password", label: __("First password (same for all)"), reqd: 1 }, // 2026-12-31
				{ fieldtype: "Password", fieldname: "confirm", label: __("Password again"), reqd: 1 }, // 2026-12-31
			], // 2026-12-31
			primary_action_label: __("Create Users"), // 2026-12-31
			async primary_action(v) { // 2026-12-31
				if (v.password !== v.confirm) return frappe.msgprint(__("The two passwords are not the same.")); // 2026-12-31
				d.hide(); // 2026-12-31
				const args = { employees: names, password: v.password }; // 2026-12-31
				const r = await frappe.xcall("underground.employee_form.create_logins", args); // 2026-12-31
				const esc = frappe.utils.escape_html; // 2026-12-31: names are shown as text
				const rows = [...r.made, ...r.skipped].map((x) => // 2026-12-31: made first, then skipped
					`<tr><td>${esc(x.employee)}</td><td>${esc(x.name)}</td><td>${esc(x.login || x.reason)}</td></tr>`); // 2026-12-31
				frappe.msgprint({ // 2026-12-31: who got which login
					title: __("{0} logins created, {1} skipped", [r.made.length, r.skipped.length]), // 2026-12-31
					message: `<table class="table table-bordered">${rows.join("")}</table>`, wide: true, // 2026-12-31
				}); // 2026-12-31
				list.refresh(); // 2026-12-31
			}, // 2026-12-31
		}); // 2026-12-31
		d.show(); // 2026-12-31
	} // 2026-12-31
})(); // 2026-12-31
