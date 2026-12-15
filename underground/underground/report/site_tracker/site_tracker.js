// Last edited: 2026-11-04
// Copyright (c) 2026, huda and contributors

frappe.query_reports["Site Tracker"] = {
	filters: [
		{ fieldname: "zone", label: __("Zone / Area"), fieldtype: "Link", options: "UG Zone" },
		{ fieldname: "district", label: __("District"), fieldtype: "Link", options: "UG District" },
		{ fieldname: "project_manager", label: __("Project Manager"), fieldtype: "Link", options: "Employee", get_query: () => ({ query: "underground.employee.pick_employee" }) /* 2026-12-14: active employees (UG roles have no Employee read) */ },
		{ fieldname: "work_type", label: __("Work Type"), fieldtype: "Link", options: "UG Work Type" },
		{ fieldname: "current_stage", label: __("Stage"), fieldtype: "Select", options: "\n1 - PO Receipt\n2 - KMZ and Team\n3 - Survey and Feasibility\n4 - SLD and Exceptions\n5 - CWIP, ROW, Job ID, VLC\n6 - Material\n7 - Execution\n8 - FF1, PP, ATC\n9 - Closure and Billing" },
		{ fieldname: "final_ug_status", label: __("Final Status"), fieldtype: "Select", options: "\nActive\nCompleted\nTruncated\nBilling Only", default: "Active" },
	],
	onload(report) {
		window.ug_add_report_download(report);
	},
};
