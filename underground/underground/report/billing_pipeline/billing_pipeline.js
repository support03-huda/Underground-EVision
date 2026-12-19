// Last edited: 2026-12-16  (dropdown filters read from the UG Dropdown master; 2026-11-04)
// Copyright (c) 2026, huda and contributors

frappe.query_reports["Billing Pipeline"] = {
	filters: [
		{ fieldname: "zone", label: __("Zone / Area"), fieldtype: "Link", options: "UG Zone" },
		{ fieldname: "district", label: __("District"), fieldtype: "Link", options: "UG District" },
		{ fieldname: "project_manager", label: __("Project Manager"), fieldtype: "Link", options: "Employee", get_query: () => ({ query: "underground.employee.pick_employee" }) /* 2026-12-14: active employees (UG roles have no Employee read) */ },
		{ fieldname: "work_type", label: __("Work Type"), fieldtype: "Link", options: "UG Work Type" },
		{ fieldname: "billing_status", label: __("Billing Status"), fieldtype: "Select", options: "" },
	],
	onload(report) {
		ug_report_master(report, "billing_status", "UG Site", "billing_status");  // 2026-12-16: options from the UG Dropdown master
		window.ug_add_report_download(report);
	},
};
