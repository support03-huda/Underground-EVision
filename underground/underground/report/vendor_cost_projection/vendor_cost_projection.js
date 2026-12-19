// Last edited: 2026-11-25
// Copyright (c) 2026, huda and contributors
// 2026-11-25: Vendor Cost Projection - with "Download Excel" in the client's cost projection format.

frappe.query_reports["Vendor Cost Projection"] = {
	filters: [
		{ fieldname: "project_manager", label: __("Project Manager"), fieldtype: "Link", options: "Employee", get_query: () => ({ query: "underground.employee.pick_employee" }) /* 2026-12-14: active employees (UG roles have no Employee read) */ },
		{ fieldname: "vendor", label: __("Vendor"), fieldtype: "Link", options: "UG Vendor" },
		{ fieldname: "zone", label: __("Area"), fieldtype: "Link", options: "UG Zone" },
		{ fieldname: "site", label: __("Project ID"), fieldtype: "Link", options: "UG Site" },
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (data && column.fieldname === "pnl" && data.pnl < 0) return `<span style="color:var(--red-600);font-weight:600">${value}</span>`;
		if (data && column.fieldname === "can_request_now" && data.can_request_now > 0) return `<span style="color:var(--purple-600);font-weight:600">${value}</span>`;
		// 2026-11-25: rate approval as a coloured pill
		if (data && column.fieldname === "approval_status" && data.approval_status) {
			const c = { Draft: "gray", "Pending Approval": "orange", Approved: "green", Rejected: "red" }[data.approval_status] || "gray";
			return `<span class="indicator-pill ${c}">${frappe.utils.escape_html(__(data.approval_status))}</span>`;
		}
		return value;
	},
	onload(report) {
		report.page.add_inner_button(__("Download Excel"), () => {
			const f = report.get_values() || {};
			window.open("/api/method/underground.vendor_billing.download_projection?filters=" + encodeURIComponent(JSON.stringify(f)));
		});
	},
};
