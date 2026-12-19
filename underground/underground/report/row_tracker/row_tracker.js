// Last edited: 2026-12-14  (Project Manager links to Employee; ROW Application removed: Stage filter on the ROW table rows)
// Copyright (c) 2026, huda and contributors

frappe.query_reports["ROW Tracker"] = {
	filters: [
		{ fieldname: "zone", label: __("Zone / Area"), fieldtype: "Link", options: "UG Zone" },
		{ fieldname: "district", label: __("District"), fieldtype: "Link", options: "UG District" },
		{ fieldname: "project_manager", label: __("Project Manager"), fieldtype: "Link", options: "Employee", get_query: () => ({ query: "underground.employee.pick_employee" }) /* 2026-12-14: active employees (UG roles have no Employee read) */ },
		{ fieldname: "work_type", label: __("Work Type"), fieldtype: "Link", options: "UG Work Type" },
		{ fieldname: "authority_type", label: __("Authority Type"), fieldtype: "Link", options: "ROW Authority Type" },
		// 2026-12-12: stage of the ROW table row (attachments / dates)
		{ fieldname: "stage", label: __("Stage"), fieldtype: "Select", options: "\nNot Applied\nApplied\nDemand Note Received\nDN Paid\nPermission Received" },
	],
	onload(report) {
		window.ug_add_report_download(report);
	},
};
