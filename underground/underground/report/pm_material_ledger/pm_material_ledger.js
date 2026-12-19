// Last edited: 2026-11-24
// Copyright (c) 2026, huda and contributors
// 2026-11-24: Project Manager-wise material: issued / used / damaged / returned / in hand.

frappe.query_reports["PM Material Ledger"] = {
	filters: [
		{ fieldname: "view", label: __("View"), fieldtype: "Select", reqd: 1, default: "By Project Manager",
			options: "By Project Manager\nBy Site" },
		{ fieldname: "project_manager", label: __("Project Manager"), fieldtype: "Link", options: "Employee", get_query: () => ({ query: "underground.employee.pick_employee" }) /* 2026-12-14: active employees (UG roles have no Employee read) */ },
		{ fieldname: "item", label: __("Item"), fieldtype: "Link", options: "UG Material Item" },
		{ fieldname: "zone", label: __("Area"), fieldtype: "Link", options: "UG Zone" },
		{ fieldname: "ug_site", label: __("Site ID"), fieldtype: "Link", options: "UG Site" },
		{ fieldname: "to_date", label: __("As On"), fieldtype: "Date" },
		{ fieldname: "show_returned", label: __("Show fully returned"), fieldtype: "Check" },
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (!data) return value;
		if (column.fieldname === "in_hand" && data.in_hand > 0) return `<span style="color:var(--orange-600);font-weight:600">${value}</span>`;
		if (column.fieldname === "damaged" && data.damaged > 0) return `<span style="color:var(--red-600)">${value}</span>`;
		if (column.fieldname === "status" && data.status) {
			const color = { Active: "blue", Completed: "green" }[data.status] || "gray";
			return `<span class="indicator-pill ${color}">${frappe.utils.escape_html(__(data.status))}</span>`;
		}
		return value;
	},
	onload(report) {
		window.ug_add_report_download && window.ug_add_report_download(report);
	},
};
