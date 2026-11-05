// Copyright (c) 2026, huda and contributors

frappe.ui.form.on("UG Site", {
	setup(frm) {
		frm.set_query("district", () => ({ filters: frm.doc.zone ? { zone: frm.doc.zone } : {} }));
		frm.set_query("route", () => ({ filters: frm.doc.district ? { district: frm.doc.district } : {} }));
		frm.set_query("project_manager", () => ({ filters: { is_active: 1, designation: "Project Manager" } }));
		frm.set_query("supervisor", () => ({ filters: { is_active: 1, designation: "Supervisor" } }));
		frm.set_query("execution_spoc", () => ({ filters: { is_active: 1 } }));
		frm.set_query("team_vendor", () => ({ filters: { is_active: 1 } }));
		frm.set_query("execution_vendor", () => ({ filters: { is_active: 1 } }));
		frm.set_query("item", "cable_logs", () => ({ filters: { item_group: "Cable" } }));
		// The office list follows the row's authority type.
		frm.set_query("row_authority", "row_authorities", (doc, cdt, cdn) => {
			const row = locals[cdt][cdn];
			return { filters: row.authority_type ? { authority_type: row.authority_type } : {} };
		});
	},

	refresh(frm) {
		render_stage_journey(frm);
		show_indicators(frm);
		color_final_length(frm);
		render_kmz_map(frm);
		add_approval_buttons(frm);
		if (frm.is_new() || frm.doc.is_mobilization) return;

		if (frm.doc.row_required === "Yes" && (frm.doc.row_authorities || []).some((r) => !r.row_application)) {
			frm.add_custom_button(__("Create ROW Applications"), () => {
				frappe.call({
					method: "underground.underground.doctype.ug_site.ug_site.create_row_applications",
					args: { site: frm.doc.name },
					freeze: true,
				}).then((r) => {
					frappe.show_alert({
						message: __("{0} ROW Application(s) created", [(r.message || []).length]),
						indicator: "green",
					});
					frm.reload_doc();
				});
			}, __("Create"));
		}
		if (frm.doc.execution_release_date) {
			frm.add_custom_button(__("Daily Progress"), () => {
				frappe.new_doc("UG Daily Progress", { ug_site: frm.doc.name });
			}, __("Create"));
		}
		if (["In Progress", "Closed"].includes(frm.doc.pm_approval_status)) {
			frm.add_custom_button(__("Material Request"), () =>
				frappe.new_doc("UG Material Request", { ug_site: frm.doc.name }), __("Create"));
		}
		if (frm.doc.vlc_code) {
			frm.add_custom_button(__("Material Order"), () => {
				frappe.model.with_doctype("UG Material Order", () => {
					const order = frappe.model.get_new_doc("UG Material Order");
					const row = frappe.model.add_child(order, "items");
					row.ug_site = frm.doc.name;
					row.node_id = frm.doc.node_id;
					frappe.set_route("Form", "UG Material Order", order.name);
				});
			}, __("Create"));
		}
		frm.add_custom_button(__("Punch Points from List"), () => add_punch_points(frm), __("Create"));
	},

	final_optical_length: color_final_length,

	work_type(frm) {
		if (frm.doc.work_type !== "LM") frm.set_value("ibd_included", 0);
	},

	po_copy(frm) {
		if (!(frm.doc.po_copy || "").toLowerCase().endsWith(".pdf")) return;
		frm._bulk_declined = false;
		// The Attach field saves the form right after upload: skip that save and fill the form first,
		// so the next save files the PO and logs it in PO History.
		frm._skip_upload_save = true;
		fill_from_po(frm);
	},

	mo_po_copy(frm) {
		if (!(frm.doc.mo_po_copy || "").toLowerCase().endsWith(".pdf")) return;
		// Like the PO: skip the Attach field's own save and fill the form; the next save logs it.
		frm._skip_upload_save = true;
		fill_from_mo_po(frm);
	},

	attach_revised_po(frm) {
		if (frm.is_dirty()) {
			frappe.msgprint(__("Save the site first, then attach the revised PO."));
			return;
		}
		const dialog = new frappe.ui.Dialog({
			title: __("Attach Revised PO"),
			fields: [
				{ fieldname: "file_url", fieldtype: "Attach", label: __("Revised PO (PDF)"), reqd: 1 },
				{ fieldname: "received_on", fieldtype: "Date", label: __("Received On"), reqd: 1,
				  default: frappe.datetime.get_today() },
				{ fieldname: "po_type", fieldtype: "Select", label: __("PO Type"), default: "Auto detect",
				  options: ["Auto detect", "Revised PO", "Rate Revision", "Length Amendment", "Other"].join("\n"),
				  description: __("Auto detect reads it from the PDF: the same PO number with a higher Rev No is a Revised PO; a new number is a Rate Revision or Length Amendment.") },
			],
			primary_action_label: __("Attach"),
			primary_action(values) {
				frappe.call({
					method: "underground.underground.doctype.ug_site.ug_site.attach_revised_po",
					args: { site: frm.doc.name, ...values },
					freeze: true,
					freeze_message: __("Reading revised PO..."),
				}).then(({ message: r }) => {
					dialog.hide();
					frm.reload_doc();
					frappe.show_alert({
						message: __("{0} {1} Rev {2} attached: {3} line(s). It is the main PO now; the earlier PO and its lines are kept in PO History, ticked Superseded.", [
							__(r.po_type), r.po_number, r.rev_no, r.lines]),
						indicator: "green",
					}, 10);
					if (r.other_sites.length) apply_revised_po_to_others(r, values);
					else if (no_site_note(r)) frappe.msgprint(no_site_note(r));
				});
			},
		});
		dialog.show();
	},

	validate(frm) {
		if (frm._skip_upload_save) {
			frm._skip_upload_save = false;
			frappe.validated = false;
		}
	},

	kmz_file(frm) {
		// A saved site reads the KMZ on the server, in the save the Attach field triggers.
		if (frm.is_new() && /\.km[lz]$/i.test(frm.doc.kmz_file || "")) {
			frm._skip_upload_save = true;
			fill_from_kmz(frm);
		}
	},

	zone(frm) {
		frm.set_value("district", null);
	},

	survey_length(frm) {
		if (frm.doc.survey_length > (frm.doc.po_civil_length || 0) && frm.doc.po_civil_length) {
			frappe.show_alert({
				message: __("Survey length {0} m is more than the PO civil length {1} m: choose Length Extension Recommended (with the reason) or Not Required.", [
					frm.doc.survey_length, frm.doc.po_civil_length]),
				indicator: "orange",
			});
		}
	},

	survey_status(frm) {
		if (frm.doc.survey_status === "Done" && !frm.doc.survey_actual_date)
			frm.set_value("survey_actual_date", frappe.datetime.get_today());
	},
});

frappe.ui.form.on("UG PO Line", {
	qty: set_line_amount,
	rate: set_line_amount,
});

function set_line_amount(frm, cdt, cdn) {
	const row = locals[cdt][cdn];
	frappe.model.set_value(cdt, cdn, "amount", flt(row.qty) * flt(row.rate));
}

function color_final_length(frm) {
	// Final optical length against the PO civil length: red when more, green when not.
	const field = frm.fields_dict.final_optical_length;
	if (!field) return;
	const optical = flt(frm.doc.final_optical_length);
	const civil = flt(frm.doc.po_civil_length);
	const color = optical && civil ? (optical > civil ? "var(--red-600)" : "var(--green-600)") : "";
	field.$wrapper.find("input, .control-value, .like-disabled-input").css({ color, "font-weight": color ? "600" : "" });
}

function show_indicators(frm) {
	const d = frm.doc;
	if (frm.is_new()) return;
	const flags = [];
	if (d.stage_overdue) flags.push([__("Stage overdue"), "red"]);
	if (d.kmz_overdue) flags.push([__("KMZ overdue"), "red"]);
	if (d.length_extension_required && d.length_extension_status === "Not Required")
		flags.push([__("Length extension needed"), "orange"]);
	if (d.billing_ready && d.billing_status === "Pending") flags.push([__("Billing ready"), "green"]);
	if (d.billing_40_ready && d.billing_40_status === "Pending") flags.push([__("40% billing ready"), "green"]);
	if (d.pp_round > 1) flags.push([__("PP round {0}", [d.pp_round]), d.open_pp ? "orange" : "green"]);
	if (d.open_pp) flags.push([__("{0} open punch points", [d.open_pp]), "orange"]);
	if (d.final_length_status === "Over PO")
		flags.push([__("Optical length {0} m over PO civil length", [format_number(d.final_optical_vs_po, null, 0)]), "red"]);
	if (d.final_length_status === "Within PO") flags.push([__("Optical length within PO civil length"), "green"]);
	APPROVALS.forEach(({ kind, prefix }) => {
		const status = d[`${prefix}_approval_status`];
		if (status === "Pending") flags.push([__("{0} approval pending", [__(kind)]), "orange"]);
		if (status === "In Progress") flags.push([__("{0}: in progress", [__(kind)]), "blue"]);
		if (status === "Rejected") flags.push([__("Rejected by {0}", [__(kind)]), "red"]);
	});
	flags.forEach(([label, color]) => frm.dashboard.add_indicator(label, color));
	if (d.current_stage) {
		frm.page.set_indicator(
			`${d.current_stage} · ${__("Day {0}", [d.site_ageing || 0])}`,
			d.final_ug_status === "Completed" ? "green" : d.stage_overdue ? "red" : "blue"
		);
	}
}

function no_site_note(r) {
	const notes = [];
	if (r.no_site.length) {
		notes.push(__("PO {0} also covers nodes with no UG Site yet: {1}. Make their sites from it with UG Site > New.", [
			r.po_number, r.no_site.join(", "),
		]));
	}
	if (r.dropped.length) {
		notes.push(__("Rev {0} of PO {1} leaves out {2}: those sites keep the earlier Rev. Check whether the node was dropped or truncated.", [
			r.rev_no, r.po_number, r.dropped.map((s) => `<a href="/app/ug-site/${s.name}">${s.node_id} (${s.name})</a>`).join(", "),
		]));
	}
	return notes.join("<br><br>");
}

function apply_revised_po_to_others(r, values) {
	// A bulk revised PO: the other nodes' sites take it too, each with its own node's lines.
	frappe.confirm(
		__("Revised PO {0} also covers {1}. Attach it to their UG Sites too?", [
			r.po_number, r.other_sites.map((s) => `${s.node_id} (${s.name})`).join(", "),
		]) + (no_site_note(r) ? "<br><br>" + no_site_note(r) : ""),
		() => frappe.call({
			method: "underground.underground.doctype.ug_site.ug_site.apply_revised_po",
			args: { ...values, sites: r.other_sites.map((s) => s.name) },
			freeze: true,
			freeze_message: __("Attaching revised PO..."),
		}).then(({ message: done }) => frappe.show_alert({
			message: __("Revised PO {0} attached to {1} more site(s).", [r.po_number, done.length]),
			indicator: "green",
		}, 8))
	);
}

function create_sites_from_po(frm) {
	frappe.call({
		method: "underground.underground.doctype.ug_site.ug_site.create_sites_from_po",
		args: {
			file_url: frm.doc.po_copy,
			po_receipt_date: frm.doc.po_receipt_date || frappe.datetime.get_today(),
			work_type: frm.doc.work_type,
		},
		freeze: true,
		freeze_message: __("Making UG Sites..."),
	}).then(({ message: r }) => {
		const links = r.created.map((s) => `<a href="/app/ug-site/${s.name}">${s.name}</a> · ${s.node_id}`).join("<br>");
		frappe.msgprint({
			title: __("{0} UG Site(s) made from PO {1}", [r.created.length, r.po_number]),
			indicator: "green",
			message: links + (r.existing.length ? "<br><br>" + __("Already had a site: {0}", [r.existing.join(", ")]) : ""),
		});
		frappe.set_route("List", "UG Site", { po_number: r.po_number });
	});
}

function fill_from_mo_po(frm) {
	frappe.call({
		method: "underground.underground.doctype.ug_site.ug_site.read_mobilization_po",
		args: { file_url: frm.doc.mo_po_copy, site: frm.is_new() ? null : frm.doc.name, node_id: frm.doc.node_id },
		freeze: true,
		freeze_message: __("Reading Mobilization PO..."),
	}).then(({ message: mo }) => {
		if (!mo) return;
		const { other_sites, ...values } = mo;
		frm.set_value(values).then(() => {
			frappe.show_alert({
				message: __("Read Mobilization PO {0}: {1} with GST ({2} without). Save the site.", [
					mo.mo_po_number, format_currency(mo.mo_amount_with_gst), format_currency(mo.mo_po_amount),
				]),
				indicator: "green",
			}, 8);
			if (!other_sites.length) return;
			frappe.confirm(
				__("This Mobilization PO also covers {0}. Attach it to their UG Sites too?", [
					other_sites.map((s) => `${s.node_id} (${s.name})`).join(", "),
				]),
				() => frappe.call({
					method: "underground.underground.doctype.ug_site.ug_site.apply_mobilization_po",
					args: { file_url: frm.doc.mo_po_copy, sites: other_sites.map((s) => s.name) },
					freeze: true,
				}).then(({ message: done }) => frappe.show_alert({
					message: __("Mobilization PO attached to {0} more site(s).", [done.length]),
					indicator: "green",
				}))
			);
		});
	});
}

function fill_from_po(frm) {
	frappe.call({
		method: "underground.underground.doctype.ug_site.ug_site.read_po_copy",
		args: { file_url: frm.doc.po_copy, site: frm.is_new() ? null : frm.doc.name, node_id: frm.doc.node_id },
		freeze: true,
		freeze_message: __("Reading PO..."),
	}).then(({ message: po }) => {
		if (!po) return;
		if (frm.is_new() && po.nodes.length > 1 && po.free_nodes.length && !frm._bulk_declined) {
			frappe.confirm(
				__("This PO covers {0} nodes: {1}. {2} of them have no UG Site yet: {3}. Make a UG Site for each of them now?", [
					po.nodes.length, po.nodes.join(", "), po.free_nodes.length, po.free_nodes.join(", "),
				]),
				() => create_sites_from_po(frm),
				() => {
					// No: this form takes one node, as for any PO.
					frm._bulk_declined = true;
					fill_from_po(frm);
				}
			);
			return;
		}
		if (!frm.is_new() && po.po_type === "Mobilization") {
			frappe.msgprint(__("This is a Mobilization PO: attach it in Attach Mobilization PO below. The PO above stays."));
			frm.reload_doc();
			return;
		}
		if (po.existing_site) {
			frappe.msgprint({
				title: __("Node already has a site"),
				indicator: "orange",
				message: __("Node {0} is already on site {1}. Add this PO there instead of a new site.", [
					po.node_id, `<a href="/app/ug-site/${po.existing_site}">${po.existing_site}</a>`,
				]),
			});
			return;
		}
		const set = {};
		const fill = (field, value) => {
			if (value !== null && value !== undefined && value !== "" && !frm.doc[field]) set[field] = value;
		};
		// A Mobilization PO on a running site only adds its MO line; the site keeps its PO Number.
		if (frm.is_new() || po.po_type !== "Mobilization") set.po_number = po.po_number;
		fill("po_receipt_date", frappe.datetime.get_today());
		fill("po_start_date", po.po_start_date);
		fill("po_end_date", po.po_end_date);
		fill("po_rev_no", po.rev_no);
		fill("po_rev_date", po.rev_date);
		fill("node_id", po.node_id);
		fill("cwip_id", po.cwip_id);
		fill("nfa_no", po.nfa_no);
		fill("work_type", po.work_type);
		frm.set_value(set).then(() => {
			if (po.ibd_included && frm.doc.work_type === "LM") frm.set_value("ibd_included", 1);
			// The first PO (or a corrected one, before any revised PO) sets the lines; revised POs
			// come in through Attach Revised PO and keep the earlier lines.
			frm.clear_table("po_lines");
			po.po_lines.forEach((line) =>
				Object.assign(frm.add_child("po_lines"), line, { amount: flt(line.qty) * flt(line.rate) })
			);
			frm.refresh_field("po_lines");
			const missing = ["work_type", "zone"].filter((f) => !frm.doc[f]).map((f) => __(frappe.meta.get_label(frm.doctype, f)));
			frappe.show_alert({
				message: __("Filled from PO {0} ({1}): {2} line(s), node {3}.", [
					po.po_number, po.po_type, po.po_lines.length, po.node_id || "?",
				]) + (po.nodes.length > 1 ? " " + __("This PO covers nodes {0}: make a site for each.", [po.nodes.join(", ")]) : "")
					+ (missing.length ? " " + __("Still to fill: {0}", [missing.join(", ")]) : "")
					+ (po.work_type ? " " + __("Check the Work Type ({0}) and Receipt Date.", [po.work_type]) : "")
					+ (frm.is_new() ? "" : " " + __("Save the site: the earlier PO stays in PO History.")),
				indicator: missing.length ? "orange" : "green",
			}, 10);
		});
	});
}

function fill_from_kmz(frm) {
	frappe.call({
		method: "underground.underground.doctype.ug_site.ug_site.read_kmz",
		args: { file_url: frm.doc.kmz_file, site: frm.is_new() ? null : frm.doc.name, node_id: frm.doc.node_id },
		freeze: true,
		freeze_message: __("Reading KMZ..."),
	}).then(({ message: kmz }) => {
		if (!kmz) return;
		const notes = [...(kmz.warnings || [])];
		if (kmz.node_id && frm.doc.node_id && kmz.node_id !== frm.doc.node_id) {
			notes.push(__("This KMZ is for node {0}, but the site is node {1}. Check the file.", [kmz.node_id, frm.doc.node_id]));
		}
		const set = {
			kmz_type: kmz.kmz_type,
			kmz_start_latitude: kmz.start_latitude,
			kmz_start_longitude: kmz.start_longitude,
			kmz_latitude: kmz.latitude,
			kmz_longitude: kmz.longitude,
			kmz_tapping_point: kmz.tapping_point,
			kmz_tapping_distance: kmz.tapping_distance,
			kmz_route_length: kmz.proposed_length,
			kmz_existing_route_length: kmz.existing_length,
			kmz_map: kmz.map,
			kmz_received: 1,
		};
		if (!frm.doc.node_id && kmz.node_id) set.node_id = kmz.node_id;
		if (!frm.doc.kmz_received_date) set.kmz_received_date = frappe.datetime.get_today();
		frm.set_value(set).then(() => {
			render_kmz_map(frm);
			const po_length = flt(frm.doc.po_civil_length);
			if (po_length && kmz.proposed_length > po_length) {
				notes.push(__("KMZ route {0} m is more than the PO civil length {1} m: a length extension of about {2} m is needed.", [
					kmz.proposed_length, po_length, Math.round(kmz.proposed_length - po_length),
				]));
			}
			frappe.show_alert({
				message: __("Read KMZ: proposed route {0} m, tapping point {1} m from site.", [
					kmz.proposed_length, kmz.tapping_distance || "?",
				]) + (notes.length ? " " + notes.join(" ") : ""),
				indicator: notes.length ? "orange" : "green",
			}, 12);
		});
	});
}

// Same as ASSIGNMENTS in ug_site.py.
const APPROVALS = [
	{ kind: "Project Manager", prefix: "pm", user_field: "pm_user" },
	{ kind: "Supervisor", prefix: "sup", user_field: "supervisor_user" },
	{ kind: "Vendor", prefix: "vendor", user_field: "vendor_user" },
];

function add_approval_buttons(frm) {
	if (frm.is_new()) return;
	APPROVALS.forEach(({ kind, prefix, user_field }) => {
		const status = frm.doc[`${prefix}_approval_status`];
		const group = __(kind);
		// Only the assigned person approves, rejects or closes; Admin / Back Office follow the board.
		const assignee = frm.doc[user_field] === frappe.session.user;
		const act = (action) => () => window.ug_assignment_action(frm.doc.name, kind, action, () => frm.reload_doc());
		if (status === "In Progress" && assignee) frm.add_custom_button(__("Close"), act("close"), group);
		if (status !== "Pending") return;
		if (assignee) {
			frm.add_custom_button(__("Approve"), act("approve"), group);
			frm.add_custom_button(__("Reject"), act("reject"), group);
		}
		if (frm.doc[user_field] !== frappe.session.user && frm.perm[0] && frm.perm[0].write) {
			frm.add_custom_button(__("Resend Approval Request"), () =>
				frappe.call({
					method: "underground.underground.doctype.ug_site.ug_site.resend_assignment_request",
					args: { site: frm.doc.name, kind },
				}), group);
		}
	});
}

const KMZ_COLORS = {
	proposed: "#dc2626", existing: "#2563eb", site: "#16a34a", tapping: "#f59e0b", point: "#6b7280", post: "#7c3aed",
};

function render_kmz_map(frm) {
	const field = frm.get_field("kmz_map_html");
	if (!field) return;
	if (frm._kmz_map) {
		frm._kmz_observer.disconnect();
		frm._kmz_map.remove();
		frm._kmz_map = null;
	}
	const parse = (value) => {
		try {
			return value ? JSON.parse(value) : null;
		} catch (e) {
			return null;
		}
	};
	const pre = parse(frm.doc.kmz_map);
	const post = parse(frm.doc.post_survey_kmz_map);
	if (!(pre || post) || !window.L) {
		field.$wrapper.html(`<div class="text-muted small">${__("Attach the KMZ file above to see the route on the map.")}</div>`);
		return;
	}

	const swatch = (color, dashed) =>
		`<span style="display:inline-block;width:22px;border-top:4px ${dashed ? "dashed" : "solid"} ${color};vertical-align:middle;margin-right:6px"></span>`;
	const dot = (color) =>
		`<span style="display:inline-block;width:11px;height:11px;border-radius:50%;background:${color};vertical-align:middle;margin-right:6px"></span>`;
	field.$wrapper.html(`
		<div class="ug-kmz-map" style="height:460px;border:1px solid var(--border-color);border-radius:var(--border-radius-md);z-index:1"></div>
		<div class="small text-muted" style="display:flex;flex-wrap:wrap;gap:18px;margin-top:8px">
			<span>${swatch(KMZ_COLORS.proposed)}${__("Proposed route")} <b>${format_number(frm.doc.kmz_route_length || 0, null, 0)} m</b></span>
			<span>${swatch(KMZ_COLORS.existing, true)}${__("Existing route")} <b>${format_number(frm.doc.kmz_existing_route_length || 0, null, 0)} m</b></span>
			${post ? `<span>${swatch(KMZ_COLORS.post)}${__("Post-Survey route")} <b>${format_number(frm.doc.survey_length || 0, null, 0)} m</b></span>` : ""}
			<span>${dot(KMZ_COLORS.site)}${__("Tower (End)")}</span>
			<span>${dot(KMZ_COLORS.tapping)}${__("Tapping (Start)")}</span>
		</div>`);
	const el = field.$wrapper.find(".ug-kmz-map")[0];

	const map = L.map(el, { scrollWheelZoom: false });
	const tiles = frappe.utils.map_defaults.tiles;
	const street = L.tileLayer(tiles.default_tile.url, tiles.default_tile.options).addTo(map);
	const satellite = L.layerGroup([
		L.tileLayer(tiles.satellite_tile.url, tiles.satellite_tile.options),
		L.tileLayer(tiles.labels_tail.url, tiles.labels_tail.options),
	]);
	L.control.scale({ imperial: false }).addTo(map);

	// Pre-Survey points have a white ring, Post-Survey points a purple one.
	const kmz_layer = (data, is_post) => L.geoJSON(data, {
		style: (f) =>
			f.properties.route === "Existing"
				? { color: KMZ_COLORS.existing, weight: 4, dashArray: "8 6" }
				: { color: is_post ? KMZ_COLORS.post : KMZ_COLORS.proposed, weight: 5 },
		pointToLayer: (f, latlng) =>
			L.circleMarker(latlng, {
				radius: is_post ? 9 : 8,
				color: is_post ? KMZ_COLORS.post : "#ffffff",
				weight: is_post ? 3 : 2,
				fillOpacity: 1,
				fillColor: { Site: KMZ_COLORS.site, "Tapping Point": KMZ_COLORS.tapping }[f.properties.kind] || KMZ_COLORS.point,
			}),
		onEachFeature: (f, layer) => {
			const role = { Site: __("Tower (End)"), "Tapping Point": __("Start") }[f.properties.kind];
			const label = [is_post ? __("Post-Survey") : "", role, f.properties.name].filter(Boolean).join(" · ");
			layer.bindTooltip(frappe.utils.escape_html(label), {
				permanent: f.geometry.type === "Point",
				direction: is_post ? "bottom" : "top",
				offset: [0, is_post ? 8 : -8],
			});
		},
	});
	const overlays = {};
	if (pre) overlays[__("Pre-Survey KMZ")] = kmz_layer(pre, false).addTo(map);
	if (post) overlays[__("Post-Survey KMZ")] = kmz_layer(post, true).addTo(map);
	L.control.layers({ [__("Street")]: street, [__("Satellite")]: satellite }, overlays, { collapsed: false }).addTo(map);
	const route = L.featureGroup(Object.values(overlays));

	// The map is drawn while its tab may be hidden: fit it once it gets a size.
	let fitted = false;
	frm._kmz_observer = new ResizeObserver(() => {
		if (!el.offsetWidth) return;
		map.invalidateSize();
		if (!fitted && route.getBounds().isValid()) {
			map.fitBounds(route.getBounds(), { padding: [40, 40], maxZoom: 18 });
			fitted = true;
		}
	});
	frm._kmz_observer.observe(el);
	frm._kmz_map = map;
}

function add_punch_points(frm) {
	const dialog = new frappe.ui.Dialog({
		title: __("Add Punch Points"),
		fields: [
			{ fieldname: "pp_category", label: __("PP Category"), fieldtype: "Link", options: "PP Category", reqd: 1 },
			{
				fieldname: "responsible_party",
				label: __("Responsible Party"),
				fieldtype: "Select",
				options: "\nRKBG\nAirtel",
				description: __("Blank: the category's default."),
			},
			{ fieldname: "cb", fieldtype: "Column Break" },
			{
				// A new round once the last one is all closed; else the last round.
				fieldname: "pp_round",
				label: __("Round"),
				fieldtype: "Int",
				reqd: 1,
				default: (() => {
					const rounds = frm.doc.pp_rounds || [];
					const last = rounds[rounds.length - 1];
					return !last ? 1 : last.open_pp ? last.round_no : last.round_no + 1;
				})(),
				description: __("Punch points Airtel raised together are one round."),
			},
			{ fieldname: "ff1_status", label: __("Current FF1 Status"), fieldtype: "Data" },
			{ fieldname: "pe_name", label: __("PE Name"), fieldtype: "Data" },
			{ fieldname: "sb", fieldtype: "Section Break" },
			{
				fieldname: "lines",
				label: __("Punch points (one per line)"),
				fieldtype: "Long Text",
				reqd: 1,
				description: __("Paste Airtel's notepad list. Each line becomes one Punch Point."),
			},
		],
		primary_action_label: __("Create"),
		primary_action(values) {
			frappe.call({
				method: "underground.underground.doctype.ug_site.ug_site.add_punch_points",
				args: { site: frm.doc.name, ...values },
				freeze: true,
			}).then((r) => {
				dialog.hide();
				frappe.show_alert({
					message: __("{0} punch point(s) created", [(r.message || []).length]),
					indicator: "green",
				});
				frm.reload_doc();
			});
		},
	});
	dialog.show();
}

// Length laid = difference between the cable's start and end meter readings (saved by the server too).
function set_cable_length(frm, cdt, cdn) {
	const row = locals[cdt][cdn];
	frappe.model.set_value(cdt, cdn, "length_m", row.end_reading ? Math.abs(row.end_reading - (row.start_reading || 0)) : 0);
}

frappe.ui.form.on("UG Site Cable", {
	start_reading: set_cable_length,
	end_reading: set_cable_length,
});

// ---------------------------------------------------------------- Stage Journey
// The nine stages across the top of the form: done, current (red when past its SLA) and to come,
// each with its SLA days and owner, and the site's 180-day clock below. A stage opens its tab.
const UG_STAGES = [
	{ name: "1 - PO Receipt", short: __("PO"), tab: "tab_po" },
	{ name: "2 - KMZ and Team", short: __("KMZ & Team"), tab: "tab_kmz" },
	{ name: "3 - Survey and Feasibility", short: __("Survey"), tab: "tab_survey" },
	{ name: "4 - SLD and Exceptions", short: __("SLD"), tab: "tab_survey" },
	{ name: "5 - CWIP, ROW, Job ID, VLC", short: __("CWIP · ROW · VLC"), tab: "tab_row" },
	{ name: "6 - Material", short: __("Material"), tab: "tab_material" },
	{ name: "7 - Execution", short: __("Execution"), tab: "tab_execution" },
	{ name: "8 - FF1, PP, ATC", short: __("FF1 · PP · ATC"), tab: "tab_ff1" },
	{ name: "9 - Closure and Billing", short: __("Billing"), tab: "tab_closure" },
];
const UG_SITE_DAYS = 180;

function ug_stage_slas() {
	if (!frappe._ug_stage_slas) {
		frappe._ug_stage_slas = frappe
			.xcall("underground.underground.doctype.ug_site.ug_site.get_stage_slas")
			.then((rows) => Object.fromEntries((rows || []).map((r) => [r.name, r])))
			.catch(() => ({}));
	}
	return frappe._ug_stage_slas;
}

function render_stage_journey(frm) {
	const wrapper = $(frm.layout.wrapper);
	wrapper.find(".ug-journey").remove();
	if (frm.is_new()) return;
	ug_stage_slas().then((slas) => {
		wrapper.find(".ug-journey").remove();
		const d = frm.doc;
		const stages = d.is_mobilization ? [UG_STAGES[0], UG_STAGES[8]] : UG_STAGES;
		const ended = { Completed: "done", Truncated: "stopped", "MO - Billing Only": "done" }[d.current_stage];
		let current = stages.findIndex((s) => s.name === d.current_stage);
		if (ended) current = ended === "done" ? stages.length : -1;
		const ageing = cint(d.site_ageing);
		const overdue = cint(d.stage_overdue) === 1;

		const states = {};
		const steps = stages.map((s, i) => {
			const sla = slas[s.name] || {};
			const state = ended === "stopped" ? "todo" : i < current ? "done" : i === current ? (overdue ? "late" : "now") : "todo";
			states[s.name] = state;
			const days = sla.end_day != null ? __("Day {0}–{1}", [cint(sla.start_day), cint(sla.end_day)]) : "";
			const tip = [s.name, days, sla.owner_role].filter(Boolean).join(" · ");
			const dot = state === "done" ? frappe.utils.icon("check", "xs") : i + 1;
			return `<button type="button" class="ug-step ${state}" data-tab="${s.tab}" title="${frappe.utils.escape_html(tip)}">
				<span class="ug-dot">${dot}</span>
				<span class="ug-step-label">${frappe.utils.escape_html(s.short)}</span>
				<span class="ug-step-sub">${days}</span>
			</button>`;
		});

		const stage = UG_STAGES.find((s) => s.name === d.current_stage);
		const sla = (stage && slas[stage.name]) || {};
		const pill = ended
			? `<span class="indicator-pill ${ended === "done" ? "green" : "gray"}">${__(d.current_stage)}</span>`
			: `<span class="indicator-pill ${overdue ? "red" : "blue"}">${frappe.utils.escape_html(stage ? stage.short : d.current_stage || "")}</span>`;
		const late = overdue && sla.end_day != null ? ageing - cint(sla.end_day) : 0;
		const facts = [
			ended ? "" : sla.end_day != null ? __("stage due by Day {0}", [cint(sla.end_day)]) : "",
			ended ? "" : sla.owner_role ? __("with {0}", [__(sla.owner_role)]) : "",
			late > 0 ? `<b class="ug-late">${__("{0} days late", [late])}</b>` : "",
			d.handover_status === "Handed Over"
				? __("handed over at FF1 on {0}", [frappe.datetime.str_to_user(d.handover_date)])
				: "",
		].filter(Boolean);

		// The 180-day clock, with a tick where each stage is due.
		const pct = (day) => Math.min(100, Math.max(0, (day / UG_SITE_DAYS) * 100));
		const fill = ended === "done" ? "green" : ended ? "gray" : ageing > UG_SITE_DAYS ? "red" : ageing > 150 ? "orange" : "blue";
		const ticks = stages
			.map((s) => slas[s.name])
			.filter((row) => row && row.end_day != null)
			.map((row) => `<span class="ug-tick" style="left:${pct(row.end_day)}%"></span>`)
			.join("");
		const over = ageing > UG_SITE_DAYS ? ` · <span class="ug-late">${__("{0} days over", [ageing - UG_SITE_DAYS])}</span>` : "";

		color_stage_tabs(frm, states);

		$(`<div class="ug-journey">
			<div class="ug-journey-head">
				<span class="ug-journey-title">${__("Stage Journey")}</span>
				${pill}
				<span class="ug-journey-facts">${facts.join(" · ")}</span>
			</div>
			<div class="ug-steps">${steps.join("")}</div>
			<div class="ug-clock" title="${__("Day {0} of {1}", [ageing, UG_SITE_DAYS])}">
				<div class="ug-clock-bar"><span class="ug-clock-fill ${fill}" style="width:${pct(ageing)}%"></span>${ticks}</div>
				<span class="ug-clock-label"><b>${__("Day {0}", [ageing])}</b> / ${UG_SITE_DAYS}${over}</span>
			</div>
		</div>`)
			.prependTo(wrapper)
			.on("click", ".ug-step", function () {
				const field = frm.get_field($(this).data("tab"));
				if (field && field.tab) field.tab.set_active();
			});
	});
}

// Each tab gets the colour of its stage: green done, blue now, red late, grey to come.
const UG_TAB_STAGES = {
	tab_po: ["1 - PO Receipt"],
	tab_kmz: ["2 - KMZ and Team"],
	tab_cwip: ["5 - CWIP, ROW, Job ID, VLC"],
	tab_survey: ["3 - Survey and Feasibility", "4 - SLD and Exceptions"],
	tab_row: ["5 - CWIP, ROW, Job ID, VLC"],
	tab_job: ["5 - CWIP, ROW, Job ID, VLC"],
	tab_material: ["6 - Material"],
	tab_execution: ["7 - Execution"],
	tab_ff1: ["8 - FF1, PP, ATC"],
	tab_closure: ["9 - Closure and Billing"],
};

function color_stage_tabs(frm, states) {
	$(frm.layout.wrapper).addClass("ug-site-form");
	for (const tab of frm.layout.tabs || []) {
		const link = tab.tab_link && tab.tab_link.find(".nav-link");
		if (!link || !link.length) continue;
		link.removeClass("ug-tab-done ug-tab-now ug-tab-late ug-tab-todo");
		const own = (UG_TAB_STAGES[tab.df.fieldname] || []).map((name) => states[name]).filter(Boolean);
		if (!own.length) continue;
		const state = own.includes("late") ? "late" : own.includes("now") ? "now" : own.every((s) => s === "done") ? "done" : "todo";
		link.addClass(`ug-tab-${state}`);
	}
}

frappe.dom.set_style(`
.ug-site-form .form-tabs-list .nav-link { display: inline-flex; align-items: center; gap: 6px; border-radius: var(--border-radius-md) var(--border-radius-md) 0 0;
	transition: background-color .15s, color .15s; }
.ug-site-form .form-tabs-list .nav-link:hover { background: var(--subtle-fg, var(--gray-100)); color: var(--text-color); }
.ug-site-form .form-tabs-list .nav-link[class*="ug-tab-"]::before { content: ""; width: 8px; height: 8px; border-radius: 50%; flex: none; }
.ug-site-form .form-tabs-list .nav-link.ug-tab-done::before { background: var(--green-500); }
.ug-site-form .form-tabs-list .nav-link.ug-tab-now::before { background: var(--blue-500); box-shadow: 0 0 0 3px var(--blue-100); }
.ug-site-form .form-tabs-list .nav-link.ug-tab-late::before { background: var(--red-500); box-shadow: 0 0 0 3px var(--red-100); }
.ug-site-form .form-tabs-list .nav-link.ug-tab-todo::before { background: transparent; border: 1.5px solid var(--gray-400); }
.ug-site-form .form-tabs-list .nav-link.active { color: var(--text-color); font-weight: 600; }
.ug-site-form .form-tabs-list .nav-link.active.ug-tab-done { border-bottom-color: var(--green-500); }
.ug-site-form .form-tabs-list .nav-link.active.ug-tab-now { border-bottom-color: var(--blue-500); }
.ug-site-form .form-tabs-list .nav-link.active.ug-tab-late { border-bottom-color: var(--red-500); }
.ug-site-form .form-tabs-list .nav-link.active.ug-tab-todo { border-bottom-color: var(--gray-500, var(--gray-400)); }
.ug-journey { background: var(--card-bg); border: 1px solid var(--border-color); border-radius: var(--border-radius-lg);
	padding: var(--padding-md) var(--padding-lg); margin-bottom: var(--margin-md); }
.ug-journey-head { display: flex; flex-wrap: wrap; align-items: center; gap: var(--margin-sm); margin-bottom: var(--margin-md); }
.ug-journey-title { font-weight: 600; color: var(--heading-color, var(--text-color)); }
.ug-journey-facts { color: var(--text-muted); font-size: var(--text-sm); }
.ug-late { color: var(--red-600); }
.ug-steps { display: flex; overflow-x: auto; padding-bottom: 4px; }
.ug-step { flex: 1 0 92px; position: relative; display: flex; flex-direction: column; align-items: center; gap: 4px;
	background: none; border: 0; padding: 0 4px; cursor: pointer; color: var(--text-muted); }
.ug-step::before { content: ""; position: absolute; top: 14px; left: -50%; width: 100%; height: 2px; background: var(--gray-300); z-index: 0; }
.ug-step:first-child::before { display: none; }
.ug-step.done::before, .ug-step.now::before, .ug-step.late::before { background: var(--green-500); }
.ug-dot { position: relative; z-index: 1; width: 28px; height: 28px; border-radius: 50%; display: flex; align-items: center;
	justify-content: center; font-size: var(--text-sm); font-weight: 600; background: var(--card-bg); border: 2px solid var(--gray-300); }
.ug-step.done .ug-dot { background: var(--green-500); border-color: var(--green-500); color: #fff; }
.ug-step.done .ug-dot .icon { stroke: #fff; }
.ug-step.now .ug-dot { border-color: var(--blue-500); color: var(--blue-600); box-shadow: 0 0 0 4px var(--blue-100); }
.ug-step.late .ug-dot { border-color: var(--red-500); color: var(--red-600); box-shadow: 0 0 0 4px var(--red-100); }
.ug-step.now .ug-dot, .ug-step.late .ug-dot { animation: ug-pulse 2s ease-in-out infinite; }
.ug-step-label { font-size: var(--text-sm); font-weight: 500; text-align: center; line-height: 1.2; }
.ug-step.done .ug-step-label, .ug-step.now .ug-step-label, .ug-step.late .ug-step-label { color: var(--text-color); }
.ug-step-sub { font-size: var(--text-xs); color: var(--text-light, var(--text-muted)); }
.ug-step:hover .ug-step-label { text-decoration: underline; }
.ug-clock { display: flex; align-items: center; gap: var(--margin-md); margin-top: var(--margin-md); }
.ug-clock-bar { position: relative; flex: 1; height: 8px; border-radius: 4px; background: var(--gray-200); overflow: hidden; }
.ug-clock-fill { position: absolute; inset: 0 auto 0 0; border-radius: 4px; }
.ug-clock-fill.blue { background: var(--blue-500); }
.ug-clock-fill.orange { background: var(--orange-500); }
.ug-clock-fill.red { background: var(--red-500); }
.ug-clock-fill.green { background: var(--green-500); }
.ug-clock-fill.gray { background: var(--gray-500, var(--gray-400)); }
.ug-tick { position: absolute; top: 0; bottom: 0; width: 2px; background: var(--card-bg); opacity: .8; }
.ug-clock-label { font-size: var(--text-sm); color: var(--text-muted); white-space: nowrap; }
@keyframes ug-pulse { 50% { box-shadow: 0 0 0 7px transparent; } }
@media (prefers-reduced-motion: reduce) { .ug-step .ug-dot { animation: none !important; } }
`);
