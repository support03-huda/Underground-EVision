// Last edited: 2026-11-19
// Copyright (c) 2026, huda and contributors

frappe.listview_settings["UG GRN"] = {
	add_fields: ["grn_status"],
	get_indicator(doc) {
		const colors = { Draft: "gray", Verified: "blue", Posted: "green", Rejected: "red" };
		return [__(doc.grn_status), colors[doc.grn_status] || "gray", `grn_status,=,${doc.grn_status}`];
	},
};
