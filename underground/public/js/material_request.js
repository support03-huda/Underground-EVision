// Last edited: 2026-12-30  (PM Review: the site's PM changes the survey person's request, then Send to Material Team / Send Back; 2026-12-16: what this site asked / took / used / must recover before, shown on the request; default store read through erp_stock.default_store - live ERPNext has no Stock Settings Default Warehouse; green / red as soon as the store or a row changes, before saving; Send for Approval -> the material team Approves / Rejects; 2026-12-10: warehouse lists show only the stores; target = the site's warehouse, read-only; rows green / red by the source store's stock)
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
		ug_mr_approval(frm);  // 2026-12-16
		ug_mr_site_history(frm);  // 2026-12-16: this site's material so far
	},

	ug_site(frm) {
		if (window.ug_show_pm_material) ug_show_pm_material(frm);
		// 2026-12-10: target = the site's warehouse (set by the system); source = the default store when blank
		if (frm.doc.ug_site && frappe.boot.ug_erp_stock) {
			frappe.call({ method: `${UG_MR_STOCK}.get_site_warehouse`, args: { site: frm.doc.ug_site } }).then(({ message }) => {
				if (message) frm.set_value("set_warehouse", message);
				if (!frm.doc.set_from_warehouse) {
					frappe.xcall(`underground.erp_stock.default_store`).then((wh) => {  // 2026-12-16: Stock Settings or Company (ERPNext 16.63 moved it)
						if (wh && !frm.doc.set_from_warehouse) frm.set_value("set_from_warehouse", wh);
					});
				}
			});
		}
		ug_mr_site_side(frm);
		ug_mr_site_history(frm);  // 2026-12-16
	},

	// 2026-12-16: user - green / red at once when the source store is picked (ERPNext copies it into the rows first)
	set_from_warehouse: (frm) => setTimeout(() => ug_mr_store_stock(frm)),
});

// 2026-12-16: + uom / conversion factor / new row - every change of what is asked re-checks the store at once
// 2026-12-16: user - when material is asked again, show what this site asked, took, consumed, wasted and must recover
// before, with its value (underground.site_money.material_history)
function ug_mr_site_history(frm) {
	if (frm._ug_hist) frm._ug_hist.closest(".form-dashboard-section").remove();  // 2026-12-16: one box only
	frm._ug_hist = null;
	const site = frm.doc.ug_site;
	if (!site) return;
	frappe.xcall("underground.site_money.material_history", { site }).then((rows) => {
		if (!rows || !rows.length || frm.doc.ug_site !== site) return;  // 2026-12-16: nothing before / site changed
		const esc = (v) => frappe.utils.escape_html(v == null ? "" : String(v));
		const num = (v) => format_number(flt(v), null, 3);
		const money = (v) => format_currency(flt(v), frappe.boot.sysdefaults.currency, 0);
		const cols = [["asked", __("Asked (approved)")], ["taken", __("Taken to Site")], ["consumed", __("Consumed")],
			["wastage", __("Wastage")], ["recover", __("Recover from Contractor")], ["balance", __("Balance at Site")]];
		const html = `<div style="overflow-x:auto"><table class="table table-bordered table-sm" style="margin:0;font-size:13px">
			<thead><tr style="background:var(--subtle-fg)"><th>${__("Item")}</th>${cols.map(([, l]) => `<th class="text-right">${l}</th>`).join("")}
				<th class="text-right">${__("Value Used")}</th></tr></thead>
			<tbody>${rows.map((r) => `<tr><td><b>${esc(r.item)}</b> <span class="text-muted">${esc(r.uom || "")}</span></td>
				${cols.map(([f]) => `<td class="text-right">${num(r[f])}</td>`).join("")}
				<td class="text-right">${money(r.used_value)}</td></tr>`).join("")}</tbody></table></div>`;
		frm._ug_hist = frm.dashboard.add_section(html, __("Material of {0} so far", [site]));
		frm.dashboard.show();
	});
}

frappe.ui.form.on("Material Request Item", {
	item_code: (frm) => ug_mr_store_stock(frm),
	qty: (frm) => ug_mr_store_stock(frm),
	uom: (frm) => ug_mr_store_stock(frm),
	conversion_factor: (frm) => ug_mr_store_stock(frm),
	from_warehouse: (frm) => ug_mr_store_stock(frm),
	items_add: (frm) => ug_mr_store_stock(frm),
	items_remove: (frm) => ug_mr_store_stock(frm),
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
			// 2026-12-16: the quantity asked in stock units - an unsaved row has no stock_qty yet (0), which made every new
			// row green until saved
			const need = flt(row.stock_qty) || flt(row.qty) * flt(row.conversion_factor || 1);
			if (flt(row.ordered_qty) && flt(row.ordered_qty) >= need) return "green";  // already transferred
			const have = flt(((frm._ug_store_stock || {})[row.from_warehouse || frm.doc.set_from_warehouse] || {})[row.item_code]);
			return have >= need ? "green" : "red";
		});
		frm.refresh_field("items");
	});
}

// 2026-12-16: user's rule - a site's Material Request is approved by the material team (UG Settings -> Who Can Do What ->
// Approve Material Request), not the COO. Save keeps it; "Send for Approval" locks it and tells the material team;
// they Approve (submitted - the Outward follows) or Reject with a reason (corrected and sent again).
const UG_MR_APPROVAL = "underground.material_approval";
function ug_mr_approval(frm) {
	const d = frm.doc;
	if (!d.ug_site || !frappe.boot.ug_erp_stock || d.docstatus !== 0 || frm.is_new() || !frappe.meta.has_field("Material Request", "ug_approval_status")) return;
	const status = d.ug_approval_status || "Draft";
	const colour = { Draft: "gray", "PM Review": "blue", "Pending Approval": "orange", Rejected: "red" }[status] || "gray";  // 2026-12-30: + PM Review
	frm.page.set_indicator(__(status), colour);
	const step = (method, args) => frappe.call({ method: `${UG_MR_APPROVAL}.${method}`, args: Object.assign({ name: d.name }, args), freeze: true })
		.then(() => frm.reload_doc());
	if (status === "PM Review") {  // 2026-12-30: with the site's PM - the PM may change it, then send it on or back
		frm.page.clear_primary_action();
		frappe.db.get_value("UG Site", d.ug_site, "pm_user").then(({ message }) => {
			const pm = (message || {}).pm_user;
			if (pm === frappe.session.user || ug_can("roles_approve_everything")) {
				frm.dashboard.set_headline(__("Sent by {0} - change it if needed, then send it to the material team.",
					[frappe.utils.escape_html(frappe.user.full_name(d.ug_sent_by || d.owner))]), "blue");
				frm.page.set_primary_action(__("Send to Material Team"), () => {
					const go = () => step("forward");
					frm.is_dirty() ? frm.save().then(go) : go();  // 2026-12-30: the PM's changes are saved first
				});
				frm.add_custom_button(__("Send Back"), () => frappe.prompt(
					{ fieldname: "reason", fieldtype: "Small Text", label: __("Reason"), reqd: 1 },
					(v) => step("send_back", { reason: v.reason }), __("Send Back")));
			} else {
				frm.set_read_only();
				frm.dashboard.set_headline(__("With the site's PM to check."), "blue");
			}
		});
		return;
	}
	if (status === "Pending Approval") {
		frm.set_read_only();  // 2026-12-16: nothing changes while it waits
		frm.page.clear_primary_action();
		if (ug_can("roles_material_request_approve")) {
			frm.page.set_primary_action(__("Approve"), () => step("approve"));
			frm.add_custom_button(__("Reject"), () => frappe.prompt(
				{ fieldname: "reason", fieldtype: "Small Text", label: __("Reason"), reqd: 1 },
				(v) => step("reject", { reason: v.reason }), __("Reject")));
		}
		frm.dashboard.set_headline(__("Waiting for the material team to approve."), "orange");
		return;
	}
	if (status === "Rejected" && d.ug_approval_remarks) {
		frm.dashboard.set_headline(__("Rejected: {0} - correct it and send again.", [frappe.utils.escape_html(d.ug_approval_remarks)]), "red");
	}
	frm.page.clear_primary_action();  // 2026-12-16: no direct Submit - it goes through the approval
	if (frm.perm[0] && frm.perm[0].write) {
		frm.page.set_primary_action(__("Send for Approval"), () => {
			const send = () => step("send");
			frm.is_dirty() ? frm.save().then(send) : send();  // 2026-12-16: unsaved changes are saved first
		});
	}
}
