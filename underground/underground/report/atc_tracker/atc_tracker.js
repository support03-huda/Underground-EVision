// Last edited: 2026-12-16  (dropdown filters read from the UG Dropdown master; 2026-11-04)
// Copyright (c) 2026, huda and contributors

frappe.query_reports["ATC Tracker"] = {
	filters: [
		{ fieldname: "zone", label: __("Zone / Area"), fieldtype: "Link", options: "UG Zone" },
		{ fieldname: "district", label: __("District"), fieldtype: "Link", options: "UG District" },
		{ fieldname: "project_manager", label: __("Project Manager"), fieldtype: "Link", options: "Employee", get_query: () => ({ query: "underground.employee.pick_employee" }) /* 2026-12-14: active employees (UG roles have no Employee read) */ },
		{ fieldname: "work_type", label: __("Work Type"), fieldtype: "Link", options: "UG Work Type" },
		{ fieldname: "ug_site", label: __("UG Site"), fieldtype: "Link", options: "UG Site" },
		{ fieldname: "status", label: __("Status"), fieldtype: "Select", options: "", default: "Not Closed" },
		{ fieldname: "responsible_party", label: __("Responsible Party"), fieldtype: "Select", options: "" },
		{ fieldname: "pp_category", label: __("PP Category"), fieldtype: "Link", options: "PP Category" },
	],
	onload(report) {
		ug_report_master(report, "status", "UG Punch Point", "status", ["Not Closed"]);  // 2026-12-16: options from the UG Dropdown master
		ug_report_master(report, "responsible_party", "UG Punch Point", "responsible_party");  // 2026-12-16: options from the UG Dropdown master
		window.ug_add_report_download(report);
	},
};
