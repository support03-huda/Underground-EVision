// Last edited: 2026-11-16
// Copyright (c) 2026, huda and contributors

frappe.ui.form.on("UG Stock Entry", {
	setup(frm) {
		frm.set_query("ug_site", "items", () => ({ filters: { is_mobilization: 0 } }));
	},
	refresh(frm) {
		frm.add_custom_button(__("Material Inventory"), () => frappe.set_route("query-report", "Material Inventory"));
	},
});

// Show what the source warehouse holds when an item is picked.
frappe.ui.form.on("UG Stock Entry Item", {
	item(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		const warehouse = frm.doc.from_warehouse || frm.doc.to_warehouse;
		if (!row.item || !warehouse) return;
		frappe.call({ method: "underground.inventory.get_stock", args: { warehouse, item: row.item } }).then(({ message }) => {
			frappe.model.set_value(cdt, cdn, "available_qty", message || 0);
			frappe.show_alert({ message: __("{0} in {1}: {2}", [row.item, warehouse, message || 0]), indicator: "blue" }, 4);
		});
	},
});
