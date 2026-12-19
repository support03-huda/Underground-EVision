// Last edited: 2026-11-19
// Copyright (c) 2026, huda and contributors

frappe.query_reports["Vendor Material Reconciliation"] = {
	filters: [
		{ fieldname: "vendor", label: __("Vendor / Team"), fieldtype: "Link", options: "UG Vendor" },
		{ fieldname: "zone", label: __("Area"), fieldtype: "Link", options: "UG Zone" },
		{ fieldname: "ug_site", label: __("UG Site"), fieldtype: "Link", options: "UG Site" },
		{ fieldname: "item", label: __("Material"), fieldtype: "Link", options: "UG Material Item" },
		{ fieldname: "only_recoverable", label: __("Only rows to recover"), fieldtype: "Check" },
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (!data) return value;
		if (["excess", "not_returned", "recoverable", "recovery"].includes(column.fieldname) && data[column.fieldname] > 0) {
			return `<span style="color:var(--red-600);font-weight:600">${value}</span>`;
		}
		if (column.fieldname === "site_status" && data.site_status === __("Done") && data.at_site > 0) {
			return `<span style="color:var(--orange-600);font-weight:600">${value}</span>`;
		}
		return value;
	},
	onload(report) {
		window.ug_add_report_download && window.ug_add_report_download(report);
	},
};
