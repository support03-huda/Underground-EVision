// Last edited: 2026-12-16  (dropdown filters read from the UG Dropdown master; 2026-11-19)
// Copyright (c) 2026, huda and contributors

frappe.query_reports["Material Inventory"] = {
	filters: [
		{ fieldname: "view", label: __("View"), fieldtype: "Select", options: "Warehouse Stock\nSite Stock\nStock Ledger\nDrum Balance",
			default: "Warehouse Stock", reqd: 1 },
		{ fieldname: "from_date", label: __("From Date"), fieldtype: "Date" },
		{ fieldname: "to_date", label: __("To Date"), fieldtype: "Date", default: frappe.datetime.get_today() },
		{ fieldname: "warehouse", label: __("Warehouse"), fieldtype: "Link", options: "UG Warehouse" },
		{ fieldname: "item", label: __("Item"), fieldtype: "Link", options: "UG Material Item" },
		{ fieldname: "item_group", label: __("Item Group"), fieldtype: "Select",
			options: "" },
		{ fieldname: "ug_site", label: __("UG Site"), fieldtype: "Link", options: "UG Site" },
		{ fieldname: "zone", label: __("Area"), fieldtype: "Link", options: "UG Zone" },
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (data && column.fieldname === "location_type" && data.balance > 0 && (data.location_type || "").includes(__("Site"))) {
			return `<span style="color:var(--orange-600);font-weight:600">${value}</span>`;
		}
		if (data && ["balance"].includes(column.fieldname)) {
			const v = data[column.fieldname];
			if (v < 0) return `<span style="color:var(--red-600);font-weight:600">${value}</span>`;
			return `<b>${value}</b>`;
		}
		if (data && column.fieldname === "qty_in" && data.qty_in) return `<span style="color:var(--green-600)">${value}</span>`;
		if (data && column.fieldname === "qty_out" && data.qty_out) return `<span style="color:var(--red-600)">${value}</span>`;
		return value;
	},
	onload(report) {
		ug_report_master(report, "item_group", "UG Material Item", "item_group");  // 2026-12-16: options from the UG Dropdown master
		window.ug_add_report_download && window.ug_add_report_download(report);
		report.page.add_inner_button(__("New Stock Entry"), () => frappe.new_doc("UG Stock Entry"));
	},
};
