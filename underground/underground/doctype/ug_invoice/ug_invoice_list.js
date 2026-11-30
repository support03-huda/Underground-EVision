// Last edited: 2026-11-19
// Copyright (c) 2026, huda and contributors

frappe.listview_settings["UG Invoice"] = {
	add_fields: ["status", "grand_total", "outstanding_amount", "portal_status", "payment_status"],
	get_indicator(doc) {
		const colors = {
			Draft: "gray", "Pending Approval": "orange", Returned: "red", Approved: "blue", "E-Invoiced": "cyan",
			"On Portal": "purple", Accepted: "green", Rejected: "red", "Partly Paid": "orange", Paid: "green", Cancelled: "red",
		};
		return [__(doc.status), colors[doc.status] || "gray", `status,=,${doc.status}`];
	},
};
