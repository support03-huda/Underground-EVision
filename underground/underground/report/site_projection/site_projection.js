// Last edited: 2026-12-01
// Copyright (c) 2026, huda and contributors
// 2026-12-01: Site Projection - revenue for the length done, penalties / rewards, vendor and ROW cost, margin per site.

frappe.query_reports["Site Projection"] = {
	filters: [
		{ fieldname: "site", label: __("Project ID"), fieldtype: "Link", options: "UG Site" },
		{ fieldname: "zone", label: __("Area"), fieldtype: "Link", options: "UG Zone" },
		{ fieldname: "project_manager", label: __("Project Manager"), fieldtype: "Link", options: "Employee", get_query: () => ({ query: "underground.employee.pick_employee" }) /* 2026-12-14: active employees (UG roles have no Employee read) */ },
		{ fieldname: "execution_vendor", label: __("Vendor"), fieldtype: "Link", options: "UG Vendor" },
		{ fieldname: "work_type", label: __("Work Type"), fieldtype: "Link", options: "UG Work Type" },
		{ fieldname: "include_closed", label: __("Include Truncated / Cancelled"), fieldtype: "Check" },
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (!data) return value;
		const paint = (colour) => `<span style="color:var(--${colour}-600);font-weight:600">${value}</span>`;
		if (["margin", "margin_percent"].includes(column.fieldname)) return paint(data.margin < 0 ? "red" : "green");
		if (column.fieldname === "penalty" && data.penalty > 0) return paint("red");
		if (column.fieldname === "billable_length" && data.over_po) return paint("red");
		return value;
	},
};
