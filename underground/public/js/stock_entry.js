// Last edited: 2026-12-28  (Outward: Received By = the site's PM, filled at once; Outward: Material Approved By filled as soon as the form opens; 2026-12-19: Outward: Save, then Submit, then the Delivery Challan - print buttons only after Submit; 2026-12-16: default store read through erp_stock.default_store - live ERPNext has no Stock Settings Default Warehouse; 2026-12-10: warehouse lists show only the stores; site warehouse set from the Site ID and read-only; Return to Store; 2026-11-28: outward source defaults to Stock Settings warehouse)
// Copyright (c) 2026, huda and contributors
// 2026-11-23: ERPNext Stock Entry used as the UG Inward / Outward / Consumption. On an Outward (Material
// Transfer) picking the Site ID sets the site's warehouse as the target and fills the rows from the site's
// Material Requests and the store warehouse stock; on a Consumption (Material Issue) it sets the source.

const UG_STOCK = "underground.erp_stock";

frappe.ui.form.on("Stock Entry", {
	setup(frm) {
		frm.set_query("ug_site", () => ({ filters: { is_mobilization: 0, final_ug_status: "Active" } }));
		// 2026-12-10: only the stores in the warehouse lists (ug_warehouse.js)
		ug_store_queries(frm, ["from_warehouse", "to_warehouse"], ["s_warehouse", "t_warehouse"]);
	},

	onload_post_render(frm) {
		ug_se_lock_site_side(frm);  // 2026-12-10
	},

	purpose(frm) {
		ug_se_lock_site_side(frm);  // 2026-12-10
		ug_fill_material_approver(frm);  // 2026-12-28
	},

	// 2026-12-10: Return to Store - the site's warehouse becomes the source
	ug_purpose(frm) {
		if (frm.doc.ug_site) frm.trigger("ug_site");
		else ug_se_lock_site_side(frm);
	},

	// 2026-11-24: Outward: card of what the site's Project Manager already holds
	refresh(frm) {
		ug_se_lock_site_side(frm);  // 2026-12-10
		ug_fill_material_approver(frm);  // 2026-12-28: Material Approved By by the system, before the save
		ug_fill_material_receiver(frm);  // 2026-12-28: Received By = the site's PM, before the save
		if (frm.doc.purpose === "Material Transfer" && frm.doc.ug_site && window.ug_show_pm_material) ug_show_pm_material(frm);
		// 2026-11-24: Inward: fill from Airtel's challan PDF (the fields can always be typed by hand too)
		if (frm.doc.purpose === "Material Receipt" && frm.doc.docstatus === 0) {
			frm.add_custom_button(__("Read Airtel Challan (PDF)"), () => ug_read_challan(frm)).addClass("btn-primary");
		}
		// 2026-11-24: Outward: our Delivery Challan For Project Work
		// 2026-11-28: opens Frappe's print page (Print + PDF buttons there); "Download PDF" saves it straight away
		// 2026-12-19: user - Save, then Submit, then Print: the challan buttons only on a submitted outward (Submit opens it too)
		if (frm.doc.purpose === "Material Transfer" && frm.doc.docstatus === 1) {
			const fmt = encodeURIComponent("RKBG Delivery Challan");
			const name = encodeURIComponent(frm.doc.name);
			frm.add_custom_button(__("Delivery Challan"), () => window.open(
				`/printview?doctype=Stock%20Entry&name=${name}&format=${fmt}&no_letterhead=1`), __("Print"));
			frm.add_custom_button(__("Delivery Challan (Download PDF)"), () => window.open(
				`/api/method/frappe.utils.print_format.download_pdf?doctype=Stock%20Entry&name=${name}&format=${fmt}&no_letterhead=1`),
				__("Print"));
		}
	},

	ug_site(frm) {
		if (frm.doc.purpose === "Material Transfer" && window.ug_show_pm_material) ug_show_pm_material(frm);  // 2026-11-24
		ug_fill_material_receiver(frm, true);  // 2026-12-28: another site - its PM
		if (!frm.doc.ug_site || !frappe.boot.ug_erp_stock) return;
		frappe.call({ method: `${UG_STOCK}.get_site_warehouse`, args: { site: frm.doc.ug_site } }).then(({ message }) => {
			if (!message) return;
			if (frm.doc.purpose === "Material Transfer" && frm.doc.ug_purpose === "Return to Store") {
				// 2026-12-10: site -> store
				frm.set_value("from_warehouse", message);
				if (frm.doc.to_warehouse === message) frm.set_value("to_warehouse", "");
				if (!frm.doc.to_warehouse) {
					frappe.xcall(`underground.erp_stock.default_store`).then((wh) => {  // 2026-12-16: Stock Settings or Company (ERPNext 16.63 moved it)
						if (wh && !frm.doc.to_warehouse) frm.set_value("to_warehouse", wh);
					});
				}
			} else if (frm.doc.purpose === "Material Transfer") {
				frm.set_value("to_warehouse", message);
				// 2026-11-28: source = ERPNext Stock Settings default warehouse (Pune Warje) when blank; can be changed to Raigad
				if (!frm.doc.from_warehouse) {
					frappe.xcall(`underground.erp_stock.default_store`).then((wh) => {  // 2026-12-16: Stock Settings or Company (ERPNext 16.63 moved it)
						if (wh && !frm.doc.from_warehouse) frm.set_value("from_warehouse", wh);  // its trigger fills the rows
					});
				}
				ug_fill_outward(frm);
			} else if (frm.doc.purpose === "Material Issue") {
				frm.set_value("from_warehouse", message);
				if (!frm.doc.ug_purpose) frm.set_value("ug_purpose", "Consumption");
			}
			ug_se_lock_site_side(frm);  // 2026-12-10
		});
	},

	from_warehouse(frm) {
		if (frm.doc.purpose === "Material Transfer" && frm.doc.ug_site && frm.doc.ug_purpose !== "Return to Store") ug_fill_outward(frm);
	},
});

// 2026-12-10: with a Site ID, the site's side of the movement (Outward: target; Return to Store / Consumption: source)
// is the site's warehouse, set by the system - read-only; the store side is picked from the stores only.
function ug_se_lock_site_side(frm) {
	const site = !!frm.doc.ug_site && !frm.doc.docstatus;
	const ret = frm.doc.ug_purpose === "Return to Store";
	const transfer = frm.doc.purpose === "Material Transfer";
	const issue = frm.doc.purpose === "Material Issue";
	ug_lock_warehouse(frm, "to_warehouse", "t_warehouse", site && transfer && !ret);
	ug_lock_warehouse(frm, "from_warehouse", "s_warehouse", site && ((transfer && ret) || issue));
}

// Rows from the site's open Material Requests only (2026-11-24: no longer the whole store stock); rows
// already filled are replaced only after asking; items the store is short of are told.
function ug_fill_outward(frm) {
	if (frm.doc.docstatus || !frm.doc.ug_site || !frm.doc.from_warehouse) return;
	frappe.call({
		method: `${UG_STOCK}.items_for_site`,
		args: { site: frm.doc.ug_site, from_warehouse: frm.doc.from_warehouse },
	}).then(({ message }) => {
		const rows = (message && message.rows) || [];
		const short = (message && message.short) || [];
		if (short.length) {
			frappe.msgprint({ title: __("Short in {0}", [frm.doc.from_warehouse]), indicator: "orange",
				message: short.map((s) => `${frappe.utils.escape_html(s.item)}: ${format_number(s.short, null, 2)}`).join("<br>") });
		}
		if (!rows.length) {
			frappe.show_alert({ message: message && message.has_request
				? __("Nothing in {0} for this site's request.", [frm.doc.from_warehouse])
				: __("No open Material Request for this site: add the items by hand."), indicator: "orange" }, 7);
			return;
		}
		const fill = () => {
			frm.clear_table("items");
			rows.forEach((r) => {
				const row = frm.add_child("items", r);
				row.conversion_factor = 1;
				row.transfer_qty = r.qty;
				row.stock_uom = r.uom;
			});
			frm.refresh_field("items");
			frappe.show_alert({ message: __("{0} items filled", [rows.length]), indicator: "green" });
		};
		const filled = (frm.doc.items || []).some((r) => r.item_code);
		if (filled) frappe.confirm(__("Replace the items with {0} rows from the site's Material Request?", [rows.length]), fill);
		else fill();
	});
}

// 2026-11-24: Airtel challan PDF -> challan fields and item rows (into the store warehouse picked as Target).
// Airtel sends in bulk to the store: the PO / CWIP / node on the challan are kept only as a reference.
function ug_read_challan(frm) {
	const read = (file_url) => frappe.call({
		method: "underground.challan.read_airtel_challan", args: { file_url }, freeze: true,
		freeze_message: __("Reading the challan..."),
	}).then(({ message: c }) => {
		const set = {
			ug_challan_copy: file_url, ug_challan_no: c.challan_no, ug_challan_date: c.challan_date, ug_source_party: "Airtel Warehouse",
			ug_vehicle_no: c.vehicle_no, ug_lr_no: c.lr_no, ug_transporter: c.transporter, ug_airtel_po: c.po_no,
			ug_cwip_id: c.cwip_id, ug_airtel_node: c.node_id, ug_challan_value: c.value, ug_airtel_site: c.site,
			ug_locator: c.locator, ug_inward_status: "Received",
			// 2026-11-28: e-way bill, IRN, shipped-from when the challan PDF has them
			ug_eway_bill_no: c.eway_bill_no, ug_irn: c.irn, ug_shipped_from: c.shipped_from,
		};
		Object.entries(set).forEach(([k, v]) => { if (v && frm.fields_dict[k]) frm.doc[k] = v; });
		if (c.challan_date) frm.doc.posting_date = c.challan_date;
		const target = frm.doc.to_warehouse;
		const rows = (c.items || []).filter((r) => r.item_code);
		if (rows.length) {
			frm.clear_table("items");
			rows.forEach((r) => {
				const row = frm.add_child("items", {
					item_code: r.item_code, qty: r.qty, transfer_qty: r.qty, uom: r.uom, stock_uom: r.uom, conversion_factor: 1,
					t_warehouse: target, ug_airtel_item_code: r.airtel_code, ug_hsn_code: r.hsn, ug_lot_no: r.lot,
					ug_airtel_qty: r.airtel_qty, ug_airtel_uom: r.airtel_uom, ug_challan_rate: r.rate,
					ug_accepted_qty: r.qty,  // 2026-11-28: GRN - all accepted until a shortage / rejection is typed
				});
				row.description = r.description;
			});
		}
		frm.refresh_fields();
		frm.dirty();
		const msg = [__("Challan {0}: {1} rows filled.", [c.challan_no || "?", rows.length])];
		if (c.unknown.length) msg.push(__("Item code not on any material: {0}. Set it as the Material Code on the UG Material Item.", [c.unknown.join(", ")]));
		if (!target) msg.push(__("Pick the Default Target Warehouse (store) before saving."));
		frappe.msgprint({ title: __("Airtel Challan"), indicator: c.unknown.length || !target ? "orange" : "green", message: msg.join("<br>") });
	});
	if (frm.doc.ug_challan_copy && frm.doc.ug_challan_copy.toLowerCase().endsWith(".pdf")) return read(frm.doc.ug_challan_copy);
	new frappe.ui.FileUploader({
		allow_multiple: false, restrictions: { allowed_file_types: [".pdf"] },
		on_success: (file) => read(file.file_url),
	});
}

// 2026-12-28: user - "material approved by should be auto filled from the system": an Outward draft shows who approved its
// material at once (server: erp_stock.material_approver - the linked request's approver, else the site's latest approved
// request, else the material person making it); the save fills it the same way
function ug_fill_material_approver(frm) {
	if (frm.doc.docstatus !== 0 || frm.doc.purpose !== "Material Transfer" || frm.doc.ug_approved_by) return;  // 2026-12-28
	const requests = (frm.doc.items || []).map((r) => r.material_request).filter(Boolean);  // 2026-12-28: linked requests
	frappe.call({ method: "underground.erp_stock.material_approver", args: { ug_site: frm.doc.ug_site || null, requests } })
		.then(({ message }) => { if (message && !frm.doc.ug_approved_by) frm.set_value("ug_approved_by", message); });  // 2026-12-28
}

// 2026-12-28: user - "the PM requests the material and receives it, so his name should fill automatically": an Outward draft
// to a site shows the site's Project Manager in Received By (server: erp_stock.material_receiver); not on a Return to Store
function ug_fill_material_receiver(frm, site_changed) {
	if (frm.doc.docstatus !== 0 || frm.doc.purpose !== "Material Transfer" || frm.doc.ug_purpose === "Return to Store") return;  // 2026-12-28
	if (frm.doc.ug_received_by && !site_changed) return;  // 2026-12-28: kept once filled, unless the site changes
	const requests = (frm.doc.items || []).map((r) => r.material_request).filter(Boolean);  // 2026-12-28: linked requests
	frappe.call({ method: "underground.erp_stock.material_receiver", args: { ug_site: frm.doc.ug_site || null, requests } })
		.then(({ message }) => { if (message && message !== frm.doc.ug_received_by) frm.set_value("ug_received_by", message); });  // 2026-12-28
}
