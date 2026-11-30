// Last edited: 2026-11-28
// Copyright (c) 2026, huda and contributors
// 2026-11-28: outward and site use split by the challan's Work Category.

frappe.query_reports["Consumption by Work Category"] = {
	filters: [
		{ fieldname: "from_date", label: __("From"), fieldtype: "Date" },
		{ fieldname: "to_date", label: __("To"), fieldtype: "Date" },
		{ fieldname: "item", label: __("Material"), fieldtype: "Link", options: "UG Material Item" },
		{ fieldname: "category", label: __("Work Category"), fieldtype: "Data" },
	],
	onload(report) {
		window.ug_add_report_download && window.ug_add_report_download(report);
	},
};
