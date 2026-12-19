// Last edited: 2026-12-16  (dropdown filters read from the UG Dropdown master; 2026-11-04)
// Copyright (c) 2026, huda and contributors

frappe.query_reports["Site Tracker"] = {
	filters: [
		{ fieldname: "zone", label: __("Zone / Area"), fieldtype: "Link", options: "UG Zone" },
		{ fieldname: "district", label: __("District"), fieldtype: "Link", options: "UG District" },
		{ fieldname: "project_manager", label: __("Project Manager"), fieldtype: "Link", options: "Employee", get_query: () => ({ query: "underground.employee.pick_employee" }) /* 2026-12-14: active employees (UG roles have no Employee read) */ },
		{ fieldname: "work_type", label: __("Work Type"), fieldtype: "Link", options: "UG Work Type" },
		{ fieldname: "current_stage", label: __("Stage"), fieldtype: "Select", options: "" },
		{ fieldname: "final_ug_status", label: __("Final Status"), fieldtype: "Select", options: "", default: "Active" },
	],
	onload(report) {
		ug_report_master(report, "current_stage", "UG Site", "current_stage");  // 2026-12-16: options from the UG Dropdown master
		ug_report_master(report, "final_ug_status", "UG Site", "final_ug_status");  // 2026-12-16: options from the UG Dropdown master
		window.ug_add_report_download(report);
	},
};
