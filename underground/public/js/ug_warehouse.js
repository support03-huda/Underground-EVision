// Last edited: 2026-12-10  (new: stock forms list only the stores; the site's warehouse is set by the system, read-only)
// Copyright (c) 2026, huda and contributors
// 2026-12-10: client's ask - only the stores (Pune Warje, Raigad: UG Settings / ERPNext "UG Stores" group, sent in
// frappe.boot.ug_stores) are offered in any warehouse list of Stock Entry / Material Request. A site's own warehouse
// (what the site got and used, by Site ID) is set by the system from the Site ID and shown read-only.

window.ug_store_queries = function (frm, fields, table_fields) {
	const stores = frappe.boot.ug_stores || [];
	if (!stores.length) return;
	const query = () => ({ filters: { name: ["in", stores], is_group: 0 } });
	fields.forEach((f) => frm.fields_dict[f] && frm.set_query(f, query));
	table_fields.forEach((f) => frm.set_query(f, "items", query));
};

// read-only on the form and in the items grid
window.ug_lock_warehouse = function (frm, field, row_field, lock) {
	if (frm.fields_dict[field]) frm.set_df_property(field, "read_only", lock ? 1 : 0);
	const grid = frm.fields_dict.items && frm.fields_dict.items.grid;
	if (grid && row_field) {
		grid.update_docfield_property(row_field, "read_only", lock ? 1 : 0);
		grid.refresh();
	}
};
