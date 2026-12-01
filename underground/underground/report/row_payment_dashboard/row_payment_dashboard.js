// Last edited: 2026-12-01
// Copyright (c) 2026, huda and contributors
// 2026-12-01: ROW Payment Dashboard - the Airtel ROW payment sheet from the ROW Applications (Export = same layout).

frappe.query_reports["ROW Payment Dashboard"] = {
	filters: [
		{ fieldname: "from_date", label: __("DN Accepted From"), fieldtype: "Date" },
		{ fieldname: "to_date", label: __("To"), fieldtype: "Date" },
		{ fieldname: "airtel_payment_status", label: __("Final Status"), fieldtype: "Select",
			options: "\nNFA Pending\nWIP\nNTBIP\nOn Hold\nPayment Done\nCancelled" },
		{ fieldname: "ageing_slab", label: __("Ageing"), fieldtype: "Select", options: "\n0 to 7 Days\n8 to 10 Days\n11 to 15 Days\n>15 Days" },
		{ fieldname: "row_spoc", label: __("ROW SPOC"), fieldtype: "Data" },
		{ fieldname: "authority_type", label: __("Authority"), fieldtype: "Link", options: "ROW Authority Type" },
		{ fieldname: "ug_site", label: __("UG Site"), fieldtype: "Link", options: "UG Site" },
		{ fieldname: "include_without_payment", label: __("Include applications not in the payment process"), fieldtype: "Check" },
	],
};
