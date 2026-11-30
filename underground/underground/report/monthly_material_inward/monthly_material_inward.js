// Last edited: 2026-11-28
// Copyright (c) 2026, huda and contributors
// 2026-11-28: month x material inward (entries, qty, km).

frappe.query_reports["Monthly Material Inward"] = {
	filters: [
		{ fieldname: "from_date", label: __("From"), fieldtype: "Date" },
		{ fieldname: "to_date", label: __("To"), fieldtype: "Date" },
		{ fieldname: "item", label: __("Material"), fieldtype: "Link", options: "UG Material Item" },
		{ fieldname: "warehouse", label: __("Store"), fieldtype: "Link", options: "Warehouse" },
	],
	formatter(value, row, column, data, default_formatter) {
		if (column.fieldname === "month" && data && data.month) return frappe.datetime.str_to_obj(data.month).toLocaleDateString("en-GB", { month: "short", year: "numeric" });
		return default_formatter(value, row, column, data);
	},
	onload(report) {
		window.ug_add_report_download && window.ug_add_report_download(report);
	},
};
