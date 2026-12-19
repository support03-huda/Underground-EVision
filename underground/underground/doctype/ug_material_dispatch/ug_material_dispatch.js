// Last edited: 2026-11-23
// Copyright (c) 2026, huda and contributors

frappe.ui.form.on("UG Material Dispatch", {
	ug_site(frm) {
		// one site for the whole challan: every row goes to it
		if (!frm.doc.ug_site) return;
		(frm.doc.items || []).forEach((row) => (row.ug_site = frm.doc.ug_site));
		frm.refresh_field("items");
		fill_site_items(frm);
	},

	// 2026-11-23: picking the warehouse after the site also fills the rows from its stock
	warehouse(frm) {
		if (frm.doc.ug_site) fill_site_items(frm);
	},

	setup(frm) {
		frm.set_query("ug_site", () => ({ filters: { vlc_code: ["is", "set"], is_mobilization: 0, final_ug_status: "Active" } }));
		frm.set_query("ug_site", "items", () => ({
			filters: { vlc_code: ["is", "set"], is_mobilization: 0, final_ug_status: "Active" },
		}));
	},
});

// 2026-11-23: rows from the site's open requests and the warehouse stock; rows already filled are replaced only after asking
function fill_site_items(frm) {
	// 2026-11-23: "Stock Out" is ticked by default on a new challan, so only a saved, stocked-out challan is left alone
	if (frm.doc.docstatus || (!frm.is_new() && frm.doc.dispatched)) return;
	frappe.call({
		method: "underground.underground.doctype.ug_material_dispatch.ug_material_dispatch.items_for_site",
		args: { site: frm.doc.ug_site, warehouse: frm.doc.warehouse || null },
	}).then(({ message }) => {
		const rows = message || [];
		if (!rows.length) {
			if (!frm.doc.warehouse) frappe.show_alert({ message: __("Select the warehouse to fill the items from its stock."), indicator: "blue" });
			return;
		}
		const fill = () => {
			frm.clear_table("items");
			rows.forEach((row) => frm.add_child("items", row));
			frm.refresh_field("items");
			frappe.show_alert({ message: __("{0} items filled", [rows.length]), indicator: "green" });
		};
		const filled = (frm.doc.items || []).some((row) => row.item);
		if (filled) frappe.confirm(__("Replace the items with {0} rows from the site's requests and the warehouse stock?", [rows.length]), fill);
		else fill();
	});
}

// A cable drum's quantity is the difference between its start and end meter readings (metres;
// a cable kept in km gets km).
const UG_KM_UOMS = ["km", "kms", "kilometer", "kilometre", "kilometers", "kilometres"];

function set_cable_qty(frm, cdt, cdn) {
	const row = locals[cdt][cdn];
	if (!row.end_reading) return;
	const metres = Math.abs(row.end_reading - (row.start_reading || 0));
	const km = UG_KM_UOMS.includes((row.uom || "").trim().toLowerCase());
	frappe.model.set_value(cdt, cdn, "qty", km ? flt(metres / 1000, 3) : metres);
}

frappe.ui.form.on("UG Material Dispatch Item", {
	items_add(frm, cdt, cdn) {
		if (frm.doc.ug_site) frappe.model.set_value(cdt, cdn, "ug_site", frm.doc.ug_site);
	},
	start_reading: set_cable_qty,
	end_reading: set_cable_qty,
});
