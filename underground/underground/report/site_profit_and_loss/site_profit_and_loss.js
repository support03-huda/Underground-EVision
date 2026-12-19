// Last edited: 2026-12-18  (new: Site Profit & Loss - billed / received against material, vendor and ROW cost, per site)
// 2026-12-18: user - "how much came from the site's billing, how much profit or loss we made from that site"

frappe.query_reports["Site Profit and Loss"] = {
	filters: [  // 2026-12-18: same filters as Site Projection
		{ fieldname: "site", label: __("Project ID"), fieldtype: "Link", options: "UG Site" },
		{ fieldname: "zone", label: __("Area"), fieldtype: "Link", options: "UG Zone" },
		{ fieldname: "project_manager", label: __("Project Manager"), fieldtype: "Link", options: "Employee", get_query: () => ({ query: "underground.employee.pick_employee" }) /* 2026-12-18: active employees */ },
		{ fieldname: "execution_vendor", label: __("Vendor"), fieldtype: "Link", options: "UG Vendor" },
		{ fieldname: "work_type", label: __("Work Type"), fieldtype: "Link", options: "UG Work Type" },
		{ fieldname: "include_closed", label: __("Include Truncated / Cancelled"), fieldtype: "Check" },
	],
	onload(report) {
		window.ug_add_report_download && window.ug_add_report_download(report);  // 2026-12-18: Download / Report Maker buttons
	},
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (!data) return value;
		// 2026-12-18: profit green, loss red, not billed grey - dashboard colours (UG Settings), Frappe's as fallback
		const paint = (tone) => `<span style="color:var(--ug-${tone}, var(--${tone}-600));font-weight:600">${value}</span>`;
		const tone = (n) => (n < 0 ? "red" : "green");
		if (["profit", "margin_percent"].includes(column.fieldname)) return data.invoiced ? paint(tone(data.profit)) : value;
		if (column.fieldname === "result") return paint(data.invoiced ? tone(data.profit) : "gray");
		if (column.fieldname === "expected_profit") return paint(tone(data.expected_profit));
		if (column.fieldname === "cash") return paint(tone(data.cash));
		if (column.fieldname === "outstanding" && data.outstanding > 0) return paint("orange");
		return value;
	},
};
