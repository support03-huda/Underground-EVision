// Last edited: 2026-11-19
// Copyright (c) 2026, huda and contributors

frappe.ui.form.on("UG Material Order", {
	setup(frm) {
		frm.set_query("ug_site", "items", () => ({
			filters: { vlc_code: ["is", "set"], is_mobilization: 0, final_ug_status: "Active" },
		}));
		frm.set_query("material_request", "items", (doc, cdt, cdn) => ({
			filters: Object.assign({ status: ["in", ["Requested", "Ordered"]] },
				locals[cdt][cdn].ug_site ? { ug_site: locals[cdt][cdn].ug_site } : {}),
		}));
	},

	refresh(frm) {
		if (frm.doc.auto_draft && !frm.is_new()) {
			frm.set_intro(__("Made by the system for the shortfall of a Material Request. Check it, mail it to Airtel, then press Sent to Airtel."), "orange");
			frm.add_custom_button(__("Sent to Airtel"), () =>
				frappe.call({ method: "underground.underground.doctype.ug_material_order.ug_material_order.sent_to_airtel",
					args: { name: frm.doc.name }, freeze: true }).then(() => frm.reload_doc())).addClass("btn-primary");
		}
		if (!frm.is_new() && ["Partly Received", "Received"].includes(frm.doc.status)) {
			frm.add_custom_button(__("Dispatch"), () => {
				frappe.model.with_doctype("UG Material Dispatch", () => {
					const dispatch = frappe.model.get_new_doc("UG Material Dispatch");
					dispatch.material_order = frm.doc.name;
					// Stock was received into the row's warehouse (else the order's).
					const received = (frm.doc.items || []).filter((i) => i.received_qty);
					dispatch.warehouse = (received.find((i) => i.warehouse) || {}).warehouse || frm.doc.warehouse;
					(frm.doc.items || []).forEach((item) => {
						if (!item.received_qty) return;
						// A line with several drums dispatches a row per drum (its qty split evenly; adjust it).
						const drums = (item.cable_id || "").split(/[\n,]+/).map((d) => d.trim()).filter(Boolean);
						(drums.length ? drums : [null]).forEach((drum) => {
							const row = frappe.model.add_child(dispatch, "items");
							Object.assign(row, {
								ug_site: item.ug_site,
								node_id: item.node_id,
								item: item.item,
								qty: flt(item.received_qty / (drums.length || 1), 3),
								uom: item.uom,
								cable_id: drum,
								material_request: item.material_request,
							});
						});
					});
					frappe.set_route("Form", "UG Material Dispatch", dispatch.name);
				});
			}, __("Create"));
		}
	},
});
