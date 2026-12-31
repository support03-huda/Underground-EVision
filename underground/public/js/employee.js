// Last edited: 2026-12-31  (new: Employee Code preview; Create User without e-mail, as on the IPTECH site)

// 2026-12-31: ERPNext's own "Create User" asks for an e-mail; its refresh runs with that one button left out
((frappe.ui.form.handlers.Employee || {}).refresh || []).forEach((original, i, list) => { // 2026-12-31: handlers loaded before
	if (original.ug_wrapped) return; // 2026-12-31: only once
	list[i] = function (frm) { // 2026-12-31: same handler, one button less
		const add = frm.add_custom_button; // 2026-12-31: the real function
		frm.add_custom_button = function (label, fn, group) { // 2026-12-31: while the handler runs
			return !group && label === __("Create User") ? null : add.apply(this, arguments); // 2026-12-31: skip that one
		}; // 2026-12-31
		try { return original.apply(this, arguments); } finally { frm.add_custom_button = add; } // 2026-12-31: put back
	}; // 2026-12-31
	list[i].ug_wrapped = true; // 2026-12-31: mark
}); // 2026-12-31

frappe.ui.form.on("Employee", { // 2026-12-31: form events
	onload: (frm) => ug_code_preview(frm), // 2026-12-31: new form with the default company
	company: (frm) => ug_code_preview(frm), // 2026-12-31: another company = another prefix
	refresh(frm) { // 2026-12-31: button for an employee without a login
		if (frm.is_new() || frm.doc.user_id || !frappe.model.can_create("Employee")) return; // 2026-12-31: HR / Admin only
		frm.add_custom_button(__("Create User"), () => ug_login_dialog(frm)); // 2026-12-31: our pop-up
	}, // 2026-12-31
}); // 2026-12-31

// 2026-12-31: shows the next Employee Code (INF-0010); the server gives the final one on save
async function ug_code_preview(frm) {
	if (!frm.is_new() || !frm.doc.company || !frm.fields_dict.custom_employee_code) return; // 2026-12-31: new employees only
	if (frm.doc.custom_employee_code && frm.doc.custom_employee_code !== frm.ug_code) return; // 2026-12-31: typed by hand stays
	frm.ug_code = await frappe.xcall("underground.employee_form.next_code", { company: frm.doc.company }); // 2026-12-31: preview
	frm.set_value("custom_employee_code", frm.ug_code || ""); // 2026-12-31: shown
} // 2026-12-31

// 2026-12-31: login name + password; the roles come from the UG Designation
async function ug_login_dialog(frm) {
	const info = await frappe.xcall("underground.employee_form.login_defaults", { employee: frm.doc.name }); // 2026-12-31
	const roles = info.roles.map((r) => __(r)).join(", ") || __("Employee"); // 2026-12-31: shown, not typed
	const d = new frappe.ui.Dialog({ // 2026-12-31: pop-up
		title: __("Create User for {0}", [frm.doc.employee_name]), // 2026-12-31
		fields: [ // 2026-12-31
			{ fieldtype: "Data", fieldname: "login", label: __("Username"), reqd: 1, default: info.login }, // 2026-12-31
			{ fieldtype: "Password", fieldname: "password", label: __("Password"), reqd: 1 }, // 2026-12-31
			{ fieldtype: "Password", fieldname: "confirm", label: __("Password again"), reqd: 1 }, // 2026-12-31
			{ fieldtype: "Data", fieldname: "designation", label: __("UG Designation"), read_only: 1, default: info.designation }, // 2026-12-31
			{ fieldtype: "Small Text", fieldname: "roles", label: __("Roles"), read_only: 1, default: roles }, // 2026-12-31
		], // 2026-12-31
		primary_action_label: __("Create User"), // 2026-12-31
		async primary_action(v) { // 2026-12-31: make it
			if (v.password !== v.confirm) return frappe.msgprint(__("The two passwords are not the same.")); // 2026-12-31
			const args = { employee: frm.doc.name, login: v.login, password: v.password }; // 2026-12-31
			const login = await frappe.xcall("underground.employee_form.create_login", args); // 2026-12-31
			d.hide(); // 2026-12-31: done
			frappe.show_alert({ message: __("Login {0} created", [login]), indicator: "green" }); // 2026-12-31
			frm.reload_doc(); // 2026-12-31: shows User ID and Username
		}, // 2026-12-31
	}); // 2026-12-31
	d.show(); // 2026-12-31
} // 2026-12-31
