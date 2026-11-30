// Last edited: 2026-11-19
// Copyright (c) 2026, huda and contributors

const MR_METHOD = "underground.underground.doctype.ug_material_request.ug_material_request";
// Sites still at these stages cannot ask for material (KMZ / survey not done).
const MR_EARLY_STAGES = ["1 - PO Receipt", "2 - KMZ and Team", "3 - Survey and Feasibility"];

frappe.ui.form.on("UG Material Request", {
	setup(frm) {
		frm.set_query("ug_site", () => ({
			filters: { is_mobilization: 0, final_ug_status: "Active", pm_approval_status: ["in", ["In Progress", "Closed"]],
				current_stage: ["not in", MR_EARLY_STAGES] },
		}));
	},

	onload(frm) {
		if (frm.is_new() && frm.doc.ug_site && !(frm.doc.items || []).some((row) => row.item)) fill_items(frm);
	},

	ug_site(frm) {
		if (frm.doc.ug_site) fill_items(frm);
	},

	site_stage(frm) {
		if (MR_EARLY_STAGES.includes(frm.doc.site_stage)) {
			frappe.msgprint({ title: __("Too Early for Material"), indicator: "orange",
				message: __("Site {0} is still at stage {1}. Material can be requested once the survey is done.", [frm.doc.ug_site, frm.doc.site_stage]) });
		}
	},

	refresh(frm) {
		const editable = ["Draft", "Rejected"].includes(frm.doc.status);
		// Once sent, the Material Team works from it: the items stay as requested.
		["items", "ug_site", "required_by"].forEach((f) => frm.set_df_property(f, "read_only", !editable && !frm.is_new()));
		if (editable) load_balance(frm);
		if (frm.is_new()) return;
		if (frm.doc.auto_created && frm.doc.status === "Draft") {
			frm.set_intro(__("Made by the system from the PO lengths. Check the quantities and send it to the Material Team."), "blue");
		}
		if (frm.doc.stock_check) {
			frm.set_intro(frappe.utils.escape_html(frm.doc.stock_check).split("\n").join("<br>"), "green");
		}
		const team = frappe.user.has_role(["UG Material Team", "UG Warehouse", "UG Admin", "System Manager"]);
		if (team && ["Requested", "Ordered"].includes(frm.doc.status)) {
			frm.add_custom_button(__("Outward (Challan)"), () =>
				frappe.call({ method: `${MR_METHOD}.make_outward`, args: { name: frm.doc.name } }).then(({ message }) => {
					if (!message.items.length) {
						frappe.msgprint(__("Everything on this request is already dispatched."));
						return;
					}
					frappe.model.with_doctype("UG Material Dispatch", () => {
						const challan = frappe.model.get_new_doc("UG Material Dispatch");
						challan.ug_site = message.ug_site;
						challan.dispatch_to_type = "Site";
						message.items.forEach((r) => Object.assign(frappe.model.add_child(challan, "items"), r));
						frappe.set_route("Form", "UG Material Dispatch", challan.name);
					});
				}), __("Create"));
		}
		if (editable && frm.perm[0] && frm.perm[0].write) {
			frm.add_custom_button(__("Send to Material Team"), () =>
				frappe.call({ method: `${MR_METHOD}.send_request`, args: { name: frm.doc.name }, freeze: true })
					.then(() => frm.reload_doc())
			).addClass("btn-primary");
		}
		const material_team = frappe.user.has_role(["UG Material Team", "UG Admin", "System Manager"]);
		if (frm.doc.status === "Requested" && material_team) {
			frm.add_custom_button(__("Material Order"), () => make_order(frm), __("Create"));
			frm.add_custom_button(__("Reject"), () =>
				frappe.prompt(
					{ fieldname: "reason", fieldtype: "Small Text", label: __("Reason for rejecting"), reqd: 1 },
					({ reason }) => frappe.call({ method: `${MR_METHOD}.reject_request`, args: { name: frm.doc.name, reason } })
						.then(() => frm.reload_doc()),
					__("Reject Material Request"),
					__("Reject")
				));
		}
	},
});

frappe.ui.form.on("UG Material Request Item", {
	item(frm, cdt, cdn) {
		set_row_balance(frm, locals[cdt][cdn]);
	},
	qty(frm, cdt, cdn) {
		set_row_balance(frm, locals[cdt][cdn]);
	},
});

// What the site already has (sent − used) and has asked for on other open requests, per item.
function load_balance(frm) {
	if (!frm.doc.ug_site) return Promise.resolve();
	return frappe.call({ method: `${MR_METHOD}.site_balance`, args: { site: frm.doc.ug_site, exclude: frm.is_new() ? null : frm.doc.name } })
		.then(({ message }) => {
			frm._site_balance = message || {};
			(frm.doc.items || []).forEach((row) => set_row_balance(frm, row, true));
			frm.refresh_field("items");
		});
}

function set_row_balance(frm, row, quiet) {
	const b = (frm._site_balance || {})[row.item] || {};
	const at_site = flt(b.at_site, 3);
	const pending = flt(b.pending, 3);
	Object.assign(row, {
		sent_qty: flt(b.sent, 3),
		used_qty: flt(b.used, 3),
		at_site_qty: at_site,
		pending_qty: pending,
		net_qty: flt(Math.max(flt(row.qty) - Math.max(at_site, 0) - pending, 0), 3),
	});
	if (!quiet) frm.refresh_field("items");
}

function fill_items(frm) {
	frappe.call({ method: `${MR_METHOD}.get_default_items`, args: { site: frm.doc.ug_site } }).then(({ message }) => {
		if (!(message || []).length) return;
		frm.clear_table("items");
		message.forEach((row) => frm.add_child("items", row));
		load_balance(frm);
	});
}

function make_order(frm) {
	frappe.model.with_doctype("UG Material Order", () => {
		const order = frappe.model.get_new_doc("UG Material Order");
		(frm.doc.items || []).forEach((item) => {
			// Only what is still to be sent (To Send less what is already ordered).
			const qty = Math.max(flt(item.net_qty) - flt(item.ordered_qty), 0);
			if (!qty) return;
			const row = frappe.model.add_child(order, "items");
			Object.assign(row, {
				ug_site: frm.doc.ug_site,
				node_id: frm.doc.node_id,
				item: item.item,
				cable_type: item.cable_type,
				duct_colour: item.duct_colour,
				ordered_qty: qty,
				uom: item.uom,
				material_request: frm.doc.name,
			});
		});
		frappe.set_route("Form", "UG Material Order", order.name);
	});
}
