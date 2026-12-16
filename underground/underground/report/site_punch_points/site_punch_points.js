// Last edited: 2026-12-16  (dropdown filters read from the UG Dropdown master; 2026-11-19)
// Copyright (c) 2026, huda and contributors

frappe.query_reports["Site Punch Points"] = {
	filters: [
		{ fieldname: "view", label: __("View"), fieldtype: "Select", options: "Site Summary\nAll Punch Points",
			default: "Site Summary", reqd: 1 },
		{ fieldname: "zone", label: __("Area"), fieldtype: "Link", options: "UG Zone" },
		{ fieldname: "ug_site", label: __("UG Site"), fieldtype: "Link", options: "UG Site" },
		{ fieldname: "project_manager", label: __("Project Manager"), fieldtype: "Link", options: "Employee", get_query: () => ({ query: "underground.employee.pick_employee" }) /* 2026-12-14: active employees (UG roles have no Employee read) */ },
		{ fieldname: "vendor", label: __("Vendor / Team"), fieldtype: "Link", options: "UG Vendor" },
		{ fieldname: "status", label: __("Status"), fieldtype: "Select", options: "" },
		{ fieldname: "responsible_party", label: __("Responsible"), fieldtype: "Select", options: "" },
		{ fieldname: "pp_category", label: __("Category"), fieldtype: "Link", options: "PP Category" },
		{ fieldname: "from_date", label: __("Assigned From"), fieldtype: "Date" },
		{ fieldname: "to_date", label: __("Assigned To"), fieldtype: "Date" },
		{ fieldname: "only_open", label: __("Only sites with open punch points"), fieldtype: "Check", default: 1,
			depends_on: "eval:doc.view=='Site Summary'" },
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (!data) return value;
		const red = (v) => `<span style="color:var(--red-600);font-weight:600">${v}</span>`;
		if (column.fieldname === "overdue" && data.overdue > 0) return red(value);
		if (column.fieldname === "ageing" && data.overdue) return red(value);
		if (["open", "in_progress"].includes(column.fieldname) && data[column.fieldname] > 0) {
			return `<span style="color:var(--orange-600);font-weight:600">${value}</span>`;
		}
		if (column.fieldname === "status") {
			const color = { Open: "red", "In Progress": "orange", Closed: "green" }[data.status] || "gray";
			return `<span class="indicator-pill ${color}">${frappe.utils.escape_html(__(data.status || ""))}</span>`;
		}
		return value;
	},
	onload(report) {
		ug_report_master(report, "status", "UG Punch Point", "status");  // 2026-12-16: options from the UG Dropdown master
		ug_report_master(report, "responsible_party", "UG Punch Point", "responsible_party");  // 2026-12-16: options from the UG Dropdown master
		window.ug_add_report_download && window.ug_add_report_download(report);
		report.page.add_inner_button(__("Punch Point List"), () => frappe.set_route("List", "UG Punch Point"));
	},
};
