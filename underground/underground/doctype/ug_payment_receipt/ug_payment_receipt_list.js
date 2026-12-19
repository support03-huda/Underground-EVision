// Last edited: 2026-12-10  (new: status pill - Draft / Allocated / Part Allocated / Cancelled)
// Copyright (c) 2026, huda and contributors

frappe.listview_settings["UG Payment Receipt"] = {
	add_fields: ["docstatus", "unallocated", "allocated_total"],
	get_indicator(doc) {
		if (doc.docstatus === 2) return [__("Cancelled"), "red", "docstatus,=,2"];
		if (doc.docstatus === 0) return [__("Draft"), "gray", "docstatus,=,0"];
		return flt(doc.unallocated) > 0.5 ? [__("Part Allocated"), "orange", "unallocated,>,0"] : [__("Allocated"), "green", "docstatus,=,1"];
	},
};
