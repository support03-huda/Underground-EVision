// Last edited: 2026-11-19
// Copyright (c) 2026, huda and contributors

frappe.query_reports["Billing and Collection"] = {
	filters: [
		{ fieldname: "view", label: __("View"), fieldtype: "Select", reqd: 1, default: "Job ID-wise",
			options: "Job ID-wise\nPO-wise\nMonthly\nOutstanding Ageing\nRetention Due\nPenalty & Reward\nProject Manager-wise\nClosed but Financially Open" },
		{ fieldname: "zone", label: __("Area"), fieldtype: "Link", options: "UG Zone" },
		{ fieldname: "project_manager", label: __("Project Manager"), fieldtype: "Link", options: "Employee", get_query: () => ({ query: "underground.employee.pick_employee" }) /* 2026-12-14: active employees (UG roles have no Employee read) */ },
		{ fieldname: "ug_site", label: __("Project ID"), fieldtype: "Link", options: "UG Site" },
		{ fieldname: "from_date", label: __("Invoice From"), fieldtype: "Date" },
		{ fieldname: "to_date", label: __("Invoice To"), fieldtype: "Date" },
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (!data) return value;
		if (["outstanding", "gap"].includes(column.fieldname) && data[column.fieldname] > 0) {
			return `<span style="color:var(--orange-600);font-weight:600">${value}</span>`;
		}
		if (column.fieldname === "financial_status" && data.financial_status !== "Financially Closed" && data.operational_status === "Completed") {
			return `<span style="color:var(--red-600);font-weight:600">${value}</span>`;
		}
		if (column.fieldname === "due" && data.due === "Due") return `<span style="color:var(--red-600);font-weight:600">${value}</span>`;
		return value;
	},
	onload(report) {
		window.ug_add_report_download && window.ug_add_report_download(report);
	},
};
