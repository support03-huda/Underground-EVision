// Last edited: 2026-11-19
// Copyright (c) 2026, huda and contributors

frappe.query_reports["Material Consumption"] = {
	filters: [
		{ fieldname: "zone", label: __("Area"), fieldtype: "Link", options: "UG Zone" },
		{ fieldname: "ug_site", label: __("Site ID"), fieldtype: "Link", options: "UG Site" },
		{ fieldname: "vendor", label: __("Contractor"), fieldtype: "Link", options: "UG Vendor" },
		{ fieldname: "item", label: __("Material"), fieldtype: "Link", options: "UG Material Item" },
		{ fieldname: "status", label: __("Status"), fieldtype: "Select", options: "\nPartial\nComplete\nNot Used\nExcess" },
		{ fieldname: "from_date", label: __("Challan From"), fieldtype: "Date" },
		{ fieldname: "to_date", label: __("Challan To"), fieldtype: "Date" },
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (!data) return value;
		if (column.fieldname === "status") {
			const color = { Complete: "green", Partial: "orange", "Not Used": "gray", Excess: "red" }[data.status] || "gray";
			return `<span class="indicator-pill ${color}">${frappe.utils.escape_html(__(data.status))}</span>`;
		}
		if (column.fieldname === "balance" && data.balance < 0) return `<span style="color:var(--red-600);font-weight:600">${value}</span>`;
		if (column.fieldname === "wastage" && data.wastage > 0) return `<span style="color:var(--orange-600)">${value}</span>`;
		return value;
	},
	onload(report) {
		window.ug_add_report_download && window.ug_add_report_download(report);
	},
};
