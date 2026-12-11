// Last edited: 2026-12-10  (warehouse lists show only the stores; target = the site's warehouse, read-only; rows green / red by the source store's stock)
// Copyright (c) 2026, huda and contributors
// 2026-11-24: ERPNext Material Request of a UG site: shows what the site's Project Manager already holds
// (issued / used / returned / in hand on all his sites) before more material is given.

const UG_MR_STOCK = "underground.erp_stock";

frappe.ui.form.on("Material Request", {
	// 2026-12-10: only the stores in the warehouse lists (ug_warehouse.js)
	setup(frm) {
		ug_store_queries(frm, ["set_warehouse", "set_from_warehouse"], ["warehouse", "from_warehouse"]);
	},

	refresh(frm) {
		if (frm.doc.ug_site && window.ug_show_pm_material) ug_show_pm_material(frm);
		ug_mr_site_side(frm);  // 2026-12-10
		ug_mr_store_stock(frm);  // 2026-12-10
	},

	ug_site(frm) {
		if (window.ug_show_pm_material) ug_show_pm_material(frm);
		// 2026-12-10: target = the site's warehouse (set by the system); source = the default store when blank
		if (frm.doc.ug_site && frappe.boot.ug_erp_stock) {
			frappe.call({ method: `${UG_MR_STOCK}.get_site_warehouse`, args: { site: frm.doc.ug_site } }).then(({ message }) => {
				if (message) frm.set_value("set_warehouse", message);
				if (!frm.doc.set_from_warehouse) {
					frappe.db.get_single_value("Stock Settings", "default_warehouse").then((wh) => {
						if (wh && !frm.doc.set_from_warehouse) frm.set_value("set_from_warehouse", wh);
					});
				}
			});
		}
		ug_mr_site_side(frm);
	},

	set_from_warehouse: (frm) => ug_mr_store_stock(frm),
});

frappe.ui.form.on("Material Request Item", {
	item_code: (frm) => ug_mr_store_stock(frm),
	qty: (frm) => ug_mr_store_stock(frm),
	from_warehouse: (frm) => ug_mr_store_stock(frm),
});

function ug_mr_site_side(frm) {
	ug_lock_warehouse(frm, "set_warehouse", "warehouse", !!frm.doc.ug_site && !frm.doc.docstatus);
}

// 2026-12-10: client's report - Duct Orange / 96F showed red though Pune Warje had them: ERPNext read the stock of the
// site's warehouse (empty until material is sent). The dot now follows the source store: green = the store has the
// quantity (or it is already transferred), red = the store is short.
function ug_mr_store_stock(frm) {
	if (!frm.doc.ug_site || frm.doc.material_request_type !== "Material Transfer") return;
	const by_store = {};
	(frm.doc.items || []).forEach((r) => {
		const wh = r.from_warehouse || frm.doc.set_from_warehouse;
		if (r.item_code && wh) (by_store[wh] = by_store[wh] || []).push(r.item_code);
	});
	const stock = {};
	Promise.all(Object.entries(by_store).map(([wh, items]) =>
		frappe.xcall(`${UG_MR_STOCK}.store_qty`, { items, warehouse: wh }).then((qty) => { stock[wh] = qty || {}; }),
	)).then(() => {
		frm._ug_store_stock = stock;
		frm.set_indicator_formatter("item_code", (row) => {
			if (flt(row.ordered_qty) >= flt(row.stock_qty)) return "green";
			const have = flt(((frm._ug_store_stock || {})[row.from_warehouse || frm.doc.set_from_warehouse] || {})[row.item_code]);
			return have >= flt(row.stock_qty || row.qty) ? "green" : "red";
		});
		frm.refresh_field("items");
	});
}
