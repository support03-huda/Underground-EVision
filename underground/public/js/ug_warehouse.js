// Last edited: 2026-12-11  (the site's warehouse is hidden - the Site ID stands for it; 2026-12-10: new: stores only, site warehouse set by the system)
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

// 2026-12-11: user's ask - the site's place is not a warehouse to see: with a Site ID it is hidden on the form and in
// the items grid (set by the system; the Site ID shows which site the material is for)
window.ug_lock_warehouse = function (frm, field, row_field, lock) {
	if (frm.fields_dict[field]) {
		frm.set_df_property(field, "read_only", lock ? 1 : 0);
		frm.set_df_property(field, "hidden", lock ? 1 : 0);
	}
	const grid = frm.fields_dict.items && frm.fields_dict.items.grid;
	if (grid && row_field) {
		grid.update_docfield_property(row_field, "read_only", lock ? 1 : 0);
		grid.update_docfield_property(row_field, "hidden", lock ? 1 : 0);
		grid.update_docfield_property(row_field, "in_list_view", lock ? 0 : 1);
		if (grid.reset_grid) grid.reset_grid();
		else grid.refresh();
	}
};
