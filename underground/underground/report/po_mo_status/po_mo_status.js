// Last edited: 2026-12-26  (PO MO Status: filters - MO Attached / Not Attached, zone, PM, work type)
// Copyright (c) 2026, huda and contributors

frappe.query_reports["PO MO Status"] = {  // 2026-12-26: user - which POs have the MO attached
	filters: [
		{ fieldname: "mo_status", label: __("MO"), fieldtype: "Select", options: ["", "Attached", "Not Attached"] },  // 2026-12-26
		{ fieldname: "zone", label: __("Zone / Area"), fieldtype: "Link", options: "UG Zone" },  // 2026-12-26
		{ fieldname: "project_manager", label: __("Project Manager"), fieldtype: "Link", options: "Employee", get_query: () => ({ query: "underground.employee.pick_employee" }) },  // 2026-12-26: active employees
		{ fieldname: "work_type", label: __("Work Type"), fieldtype: "Link", options: "UG Work Type" },  // 2026-12-26
	],
	formatter(value, row, column, data, default_formatter) {  // 2026-12-26: MO in green / red
		value = default_formatter(value, row, column, data);
		if (column.fieldname === "mo_status" && data) {
			const ok = data.mo_status === __("Attached");
			value = `<span class="indicator-pill ${ok ? "green" : "red"}">${value}</span>`;
		}
		return value;
	},
	onload(report) {
		window.ug_add_report_download && window.ug_add_report_download(report);  // 2026-12-26: same download button as the other reports
	},
};
