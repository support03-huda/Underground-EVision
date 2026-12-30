// Last edited: 2026-12-30  (New Site for Another Job button - same PO, KMZ and Node ID, metres taken from this site; BB pop-up: the route site row (last node to the tapping point) marked; PO Receipt Date / SLD Prepared removed from the form flow; Material tab: Received from Airtel - the inwards whose challan CWIP ID is this node's; Supervisor removed - no supervisor in UG (user): no approval card / buttons; Old Site (data entry): no hidden later tabs, no locked fields, every Create item; approval cards: PM / Supervisor / COO by name, not employee ID; new site form: the last site's green / blue / red tab marks cleared - they stayed till a reload; new PO (Revised / Length Extension): pop-up - the ageing starts again from Day 0, continue?; 2026-12-26: Quality Patch PO with a CWIP ID per line: pop-up makes one UG Site per ticked CWIP, Node ID typed per CWIP; Job ID done once entered - approval status removed; LA Final Amount highlighted - colour from UG Settings; BB PO pop-up: nodes ticked once, every line naming the nodes (T&D, IBD) shared out per node; lines naming no node to the node picked; BB PO: one UG Site per ticked node (pop-up Make Sites); Add Row back on the PO lines; BB PO: pop-up to tick its nodes and type each one's metres - node metres from the KMZ LM Paths (KMZ attached in the 2nd step re-opens it), the rest on a Route line; 2026-12-24: Old Site: attaching a KMZ asks the KMZ Received Date; KMZ Received Date always shown; Cable Laid table removed; 2026-12-26: Old Site (data entry): dates not filled with today; 2026-12-24: Add Punch Points: PP Sub-Category, filtered by the category; Attach Length Extension PO on its own; Revised PO dialog without Length Amendment; Stage Journey and tabs: CWIP / VLC right after KMZ, before Survey; 2026-12-22: KMZ tab split into KMZ and Team Assignment sub-tabs; 2026-12-21: Stage Journey: ROW before CWIP / VLC; clearing the PO / Mobilization PO no longer saves the site - it empties what the PO filled; 2026-12-19: Create -> Material Request opens the site's open request instead of a second one; opens on the tab asked by another form (Go to Site Material Tab / Open Site ROW Tab); ROW Budget card shows Approved On; sub-tabs in their own colour - UG Settings -> Sub-tab Colour; sub-tabs as pills, no line (user: underline looked ugly); FF1 / Punch Points tab in two sub-tabs - FF1 / Punch Points; ROW tab in two sub-tabs - ROW / ROW Budget & Payments, like Survey / SLD; Resend ROW Budget button when rejected / sent back; 2026-12-17: Vendor Work Order removed from the site - own sidebar item; ROW Budget & Payments as record cards with labelled amounts - no wrapping; 2026-12-16: Create -> Vendor Work Order once the execution vendor is assigned; Billing tab: Site Cost and Billing card - material per item, vendor, ROW, margin; punch point FF1 status removed; ROW Length x Rate / m once for the site - ROW Amount live; Material Request / Outward buttons only for who may use them - no permission popup; survey approval buttons for the PM, then the COO; punch point dialog Responsible Party from the dropdown master; survey details read-only except for the assigned survey person; PM / Supervisor / Vendor read-only once sent for approval, until rejected; 2026-12-15: ROW budget made in the ROW tab: Rate / m and Amount on ROW rows, Send ROW Budget for Approval button; ROW flow: Create -> ROW Budget / Payment Request / Budget Extension; ROW table sets application / permission status; 2026-12-14: PM / supervisor picked from Employees by UG Designation; ATC / ATOC Certificate in Create, invoice from an ATOC too; stage on hold flag; ROW Application removed: ROW table attachments - permission letter ticks Permission Received, demand note fills its received date; survey waits for its approver, not MIS by name; 2026-12-11: map waits for Leaflet and can no longer break the form - live fix; section cards / heading colours now in underground.js for every form (user); hiding later tabs is a UG Settings switch; later-stage tabs hidden behind "All tabs"; opens on the current stage's tab; Next line opens its tab; Create -> Invoice from a submitted ATC certificate only; Create menu items only once their stage is reached / approved; Survey / SLD tab split into two sub-tabs, Survey and SLD; KMZ step renamed "KMZ - Assign", green only after the COO approved and the PM accepted; 2026-12-10: Deployment Plan / Management off; final photos can be added after Execution is locked; tabs wrap to a second line instead of a sideways scrollbar; PM assignment: "Send for COO approval?" on save, Not Sent with Send for COO Approval, status bar says who rejected; 2026-12-04: 2026-12-04: KMZ map loads fully when its tab opens; Physical Progress steps wrap instead of scrolling; Material step done once released; KMZ node check ignores a shorter form of the same node; 2026-12-03: 2026-12-03: Stage Journey redesigned (compact); Billing tab finance block full width, with Next line, step dates and hover card; 2026-12-03: "Save Permanently?" box removed; 2026-12-02: MIS may unlock sections too; "Saved permanently" banner shown once; PO / KMZ locked separately; a draft asks again on the next save)
// Copyright (c) 2026, huda and contributors

frappe.ui.form.on("UG Site", {
	setup(frm) {
		frm.set_query("district", () => ({ filters: frm.doc.zone ? { zone: frm.doc.zone } : {} }));
		frm.set_query("route", () => ({ filters: frm.doc.district ? { district: frm.doc.district } : {} }));
		frm.set_query("project_manager", () => ({ filters: { status: "Active", ug_designation: "Project Manager" } })); // 2026-12-14: Employee
		frm.set_query("supervisor", () => ({ filters: { status: "Active", ug_designation: "Supervisor" } })); // 2026-12-14: Employee
		// 2026-12-01: the survey goes to a Site Team user
		frm.set_query("survey_assigned_to", () => ({ query: "underground.underground.doctype.ug_site.ug_site.survey_team_users" }));
		frm.set_query("execution_spoc", () => ({ filters: { is_active: 1 } }));
		frm.set_query("team_vendor", () => ({ filters: { is_active: 1 } }));
		frm.set_query("execution_vendor", () => ({ filters: { is_active: 1 } }));
		// 2026-12-24: Cable Laid table removed from the Material tab - its item filter went with it
		// The office list follows the row's authority type.
		frm.set_query("row_authority", "row_authorities", (doc, cdt, cdn) => {
			const row = locals[cdt][cdn];
			return { filters: row.authority_type ? { authority_type: row.authority_type } : {} };
		});
	},

	refresh(frm) {
		ug_po_upload(frm, ["po_copy", "mo_po_copy", "revised_po_copy"]);  // 2026-12-21: PO upload - PDF / Word only (UG Settings)
		// 2026-12-26: user - "give the Add Row option again in the PO lines" (was hidden 2026-12-21)
		ug_highlight_final_amount(frm);  // 2026-12-26: LA - Old PO + LA PO = Final Amount, highlighted
		// 2026-11-27: Route Name again from the KMZ (nearest named places along the route)
		if (!frm.is_new() && frm.doc.kmz_map && frm.perm[0] && frm.perm[0].write) {
			frm.add_custom_button(__("Fetch Route Name from KMZ"), () =>
				frappe.call({ method: "underground.route_namer.refresh_route", args: { site: frm.doc.name }, freeze: true,
					freeze_message: __("Finding the places along the route...") }).then(() => frm.reload_doc()), __("KMZ"));
		}
		render_stage_journey(frm);
		show_indicators(frm);
		color_final_length(frm);
		render_kmz_map(frm);
		render_pp_list(frm);
		render_finance(frm);
		add_approval_buttons(frm);
		// 2026-12-16: PM / Supervisor / Vendor read-only once sent for approval, editable again after a rejection
		Object.entries((frm.doc.__onload || {}).assign_locked || {}).forEach(([f, locked]) => frm.set_df_property(f, "read_only", locked));
		// 2026-12-16: survey details are the assigned survey person's - read-only for the PM and others
		((frm.doc.__onload || {}).survey_team_fields || []).forEach((f) => frm.set_df_property(f, "read_only", 1));
		if (frm.is_new() || frm.doc.is_mobilization) return;
		if (frm.doc.po_number && frm.perm[0] && frm.perm[0].write) ug_job_site_button(frm);  // 2026-12-30

		if (frm.doc.execution_release_date || cint(frm.doc.old_site)) {  // 2026-12-28: old site - any time
			frm.add_custom_button(__("Daily Progress"), () => {
				frappe.new_doc("UG Daily Progress", { ug_site: frm.doc.name });
			}, __("Create"));
		}
		// 2026-12-17: user - the Vendor Work Order is not made from the site any more: its own sidebar item, several nodes
		// 2026-12-11: user's ask - a Create item shows only once its stage is reached / approved (it went by role only, so
		// a site at Survey showed Invoice, Punch Points, ATC ...). See UG_CREATE_WHEN.
		const when = UG_CREATE_WHEN(frm.doc);
		// 2026-11-23: on ERPNext Stock the site's material moves through ERPNext's Material Request and Stock Entry
		if (frappe.boot.ug_erp_stock) {
			if (when.material_request && frappe.model.can_create("Material Request")) {  // 2026-12-16: only for who may make one
				frm.add_custom_button(__("Material Request"), () => ug_new_material_request(frm.doc.name), __("Create"));  // 2026-12-19: open one first
			}
			// 2026-12-11: Outward once the site has a submitted Material Request (and its VLC)
			// 2026-12-16: test run - the survey team got "Insufficient Permission for Material Request" on opening the site:
			// counted only for those who can read Material Requests and make the Outward
			if (frm.doc.vlc_code && frappe.model.can_read("Material Request") && frappe.model.can_create("Stock Entry")) {
				frappe.db.count("Material Request", { filters: { ug_site: frm.doc.name, docstatus: 1 } }).then((n) => {
					if (n) frm.add_custom_button(__("Outward (Challan)"), () =>
						frappe.new_doc("Stock Entry", { stock_entry_type: "Material Transfer", ug_site: frm.doc.name }), __("Create"));
				});
			}
			if (when.material_at_site) {
				frm.add_custom_button(__("Consumption"), () =>
					frappe.new_doc("Stock Entry", { stock_entry_type: "Material Issue", ug_site: frm.doc.name, ug_purpose: "Consumption" }),
				__("Create"));
				frm.add_custom_button(__("Return to Store"), () =>
					frappe.new_doc("Stock Entry", { stock_entry_type: "Material Transfer", ug_site: frm.doc.name, ug_purpose: "Return to Store" }),
				__("Create"));
			}
			// 2026-11-24: site done -> usable left-over to the Project Manager's stock, the rest as wastage
			// 2026-12-11: only once the site is handed over
			if (when.handed_over && frm.doc.project_manager) frm.add_custom_button(__("Release Balance to PM"), () => ug_release_to_pm(frm), __("Create"));
		} else if (when.material_request) {
			frm.add_custom_button(__("Material Request"), () =>
				frappe.new_doc("UG Material Request", { ug_site: frm.doc.name }), __("Create"));
		}
		if (frm.doc.vlc_code && !frappe.boot.ug_erp_stock) {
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
		if (when.ff1_submitted) frm.add_custom_button(__("Punch Points from List"), () => add_punch_points(frm), __("Create"));  // 2026-12-11
		// 2026-11-28: roles from UG Settings -> Who Can Do What
		// 2026-12-12: an ATOC certificate (before the ATC) can be billed too
		if ((when.atc_approved || when.ff1_accepted) && !frm.doc.is_mobilization && frappe.user.has_role((frappe.boot.ug_roles || {}).roles_invoice_create || ["UG Billing Invoicing", "UG Admin", "System Manager"])) {
			// an invoice starts from the job's ATC certificate not billed yet
			frm.add_custom_button(__("Invoice"), () => frappe.db.get_list("UG Billing Certificate", {
				// 2026-12-11: a submitted certificate only (Save -> Submit -> Invoice)
				filters: { ug_site: frm.doc.name, docstatus: 1 }, fields: ["name"], order_by: "certificate_date desc", limit: 1,
			}).then((rows) => rows.length
				? frappe.new_doc("UG Invoice", { billing_certificate: rows[0].name })
				: frappe.msgprint(__("Upload and submit the job's ATC / ATOC certificate first (Create → ATC / ATOC Certificate)."))), __("Create"));
		}
		// 2026-12-15: ROW money (ROW Manager - UG Settings -> Who Can Do What): the site's ROW Budget, then payment
		// requests / budget extensions once it is approved
		if (frm.doc.row_required === "Yes" && ug_can("roles_row_manager")) {
			// 2026-12-15: the budget itself is made in the ROW tab (Send ROW Budget for Approval) - nothing in Create for it
			if (flt(frm.doc.row_approved_budget)) {  // 2026-12-15: needs an approved budget
				frm.add_custom_button(__("ROW Payment Request"), () => frappe.new_doc("UG ROW Payment Request", { ug_site: frm.doc.name }), __("Create"));
				frm.add_custom_button(__("ROW Budget Extension"), () => frappe.new_doc("UG ROW Budget Extension", { ug_site: frm.doc.name }), __("Create"));
			}
		}
	},

	final_optical_length: color_final_length,

	work_type(frm) {
		if (frm.doc.work_type !== "LM") frm.set_value("ibd_included", 0);
	},

	po_copy(frm) {
		if (!frm.doc.po_copy) return ug_clear_po(frm, UG_PO_FIELDS, "po_lines");  // 2026-12-21: Clear - empty, no save
		if (!(frm.doc.po_copy || "").toLowerCase().endsWith(".pdf")) return;
		frm._bulk_declined = false;
		// The Attach field saves the form right after upload: skip that save and fill the form first,
		// so the next save files the PO and logs it in PO History.
		frm._skip_upload_save = true;
		fill_from_po(frm);
	},

	mo_po_copy(frm) {
		if (!frm.doc.mo_po_copy) return ug_clear_po(frm, UG_MO_PO_FIELDS);  // 2026-12-21: Clear - empty, no save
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
				{ fieldname: "file_url", fieldtype: "Attach", label: __("Revised PO (PDF / Word)"), reqd: 1,  // 2026-12-21: Word allowed too
				  options: ug_po_upload_options() },  // 2026-12-21: PDF / Word only (UG Settings -> PO File Types)
				{ fieldname: "received_on", fieldtype: "Date", label: __("Received On"), reqd: 1,
				  default: frappe.datetime.get_today() },
				{ fieldname: "po_type", fieldtype: "Select", label: __("PO Type"), default: "Auto detect",
				  // 2026-12-24: user - a Length Extension PO has its own button (Length Extension PO section)
				  options: ["Auto detect", "Revised PO", "Rate Revision", "Other"].join("\n") },
			],
			primary_action_label: __("Attach"),
			primary_action(values) {
				ug_confirm_ageing_restart(values, () => frappe.call({  // 2026-12-28: the ageing restarts - continue?
					method: "underground.underground.doctype.ug_site.ug_site.attach_revised_po",
					args: { site: frm.doc.name, ...values, via: "revised", restart_ageing: 1 },  // 2026-12-24 / 2026-12-28: + restart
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
					if (r.other_sites.length) apply_revised_po_to_others(r, { ...values, restart_ageing: 1 });  // 2026-12-28: same restart
					else if (no_site_note(r)) frappe.msgprint(no_site_note(r));
				}));
			},
		});
		dialog.show();
	},

	// 2026-12-24: user - the Length Extension PO (after the survey) is attached on its own; the site's lengths and T&D
	// scope then follow it till ATC and billing
	attach_le_po(frm) {
		if (frm.is_dirty()) {
			frappe.msgprint(__("Save the site first, then attach the Length Extension PO."));
			return;
		}
		const dialog = new frappe.ui.Dialog({
			title: __("Attach Length Extension PO"),
			fields: [
				{ fieldname: "file_url", fieldtype: "Attach", label: __("Length Extension PO (PDF / Word)"), reqd: 1,
				  options: ug_po_upload_options() },  // 2026-12-24: PDF / Word only (UG Settings -> PO File Types)
				{ fieldname: "received_on", fieldtype: "Date", label: __("Received On"), reqd: 1,
				  default: frappe.datetime.get_today() },
			],
			primary_action_label: __("Attach"),
			primary_action(values) {
				const args = { ...values, po_type: "Length Amendment", restart_ageing: 1 };  // 2026-12-24 / 2026-12-28: + ageing restart
				ug_confirm_ageing_restart(values, () => frappe.call({  // 2026-12-28: the ageing restarts - continue?
					method: "underground.underground.doctype.ug_site.ug_site.attach_revised_po",
					args: { site: frm.doc.name, ...args, via: "le" },
					freeze: true,
					freeze_message: __("Reading Length Extension PO..."),
				}).then(({ message: r }) => {
					dialog.hide();
					frm.reload_doc();
					frappe.show_alert({
						message: __("Length Extension PO {0} attached: {1} line(s). The site's length and T&D scope now follow it.", [
							r.po_number, r.lines]),
						indicator: "green",
					}, 10);
					if (r.other_sites.length) apply_revised_po_to_others(r, args);
					else if (no_site_note(r)) frappe.msgprint(no_site_note(r));
				}));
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
		if (frm.doc.survey_status === "Done" && !frm.doc.survey_actual_date && !cint(frm.doc.old_site))  // 2026-12-26: old site - by hand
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
	// 2026-12-12: the stage waits while approvals / alerts are open (reasons in Stage On Hold)
	if (d.stage_hold_reasons) flags.push([__("Stage on hold"), "red"]);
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
		if (status === "Not Sent") flags.push([__("{0}: not sent for COO approval", [__(kind)]), "gray"]);  // 2026-12-10
		if (status === "With COO") flags.push([__("{0}: waiting for COO approval", [__(kind)]), "orange"]);  // 2026-12-01
		if (status === "Rejected by COO") flags.push([__("{0} rejected by COO - assign another", [__(kind)]), "red"]);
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

// 2026-12-28: user - "when the PO changes the ageing should start again from Day 0; after attaching the new PO give a pop-up:
// the ageing will start again from Day 0, do you want to continue". Yes attaches (Day 0 = its received date), No attaches nothing.
function ug_confirm_ageing_restart(values, go) {
	frappe.confirm(
		__("A new PO is being attached: the site's ageing will start again from Day 0 ({0}). Do you want to continue?", [
			frappe.datetime.str_to_user(values.received_on)]),  // 2026-12-28: the new PO's received date
		go  // 2026-12-28: Yes - attach; No - nothing attached
	);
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
			district: frm.doc.district,  // 2026-12-01: Area Code into the Project ID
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
		args: { file_url: frm.doc.mo_po_copy, site: frm.is_new() ? null : frm.doc.name, node_id: frm.doc.node_id,
			cwip_id: frm.doc.cwip_id },  // 2026-12-26: a Quality Patch site is found on the MO PO by its CWIP ID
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

// 2026-12-21: user - "when I attach a PO and clear it, it gets saved automatically. It should clear, and all the data should
// be removed." Frappe's Attach field saves the form after Clear; that save is stopped (validate -> _skip_upload_save) and
// what the PO filled is emptied. Node ID and Work Type are emptied only on a new site (on a saved one they are the site's own).
const UG_PO_FIELDS = ["po_number", "po_receipt_date", "po_start_date", "po_end_date", "po_rev_no", "po_rev_date",
	"cwip_id", "nfa_no"];  // 2026-12-21: the fields fill_from_po fills
const UG_PO_NEW_SITE_FIELDS = ["node_id", "work_type", "ibd_included"];  // 2026-12-21: also filled from the PO on a new site
const UG_MO_PO_FIELDS = ["mo_po_number", "mo_po_date", "mo_po_amount", "mo_gst", "mo_amount_with_gst", "mo_qty", "mo_rate",
	"mo_uom"];  // 2026-12-21: the fields fill_from_mo_po fills (ug_site.mobilization_values)
function ug_clear_po(frm, fields, table) {
	frm._skip_upload_save = true;  // 2026-12-21: stops the save the Attach field's Clear makes
	setTimeout(() => { frm._skip_upload_save = false; }, 10000);  // 2026-12-21: only that one save, not a later real one
	const all = table === "po_lines" && frm.is_new() ? fields.concat(UG_PO_NEW_SITE_FIELDS) : fields;
	const values = {};
	all.filter((f) => frm.fields_dict[f] && frm.doc[f]).forEach((f) => { values[f] = null; });  // 2026-12-21: only filled ones
	if (table) frm.clear_table(table);  // 2026-12-21: the PO lines
	frm.set_value(values).then(() => {
		if (table) frm.refresh_field(table);
		frappe.show_alert({ message: __("PO removed and its details cleared. Attach the right PO, then save."), indicator: "orange" });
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
		// 2026-12-26: BB PO on a new form - the pop-up makes one UG Site per ticked node
		if (po.bb && frm.is_new()) return ug_pick_bb_nodes(frm, po);
		// 2026-12-26: Quality Patch PO with a CWIP ID per line on a new form - the pop-up makes one UG Site per ticked CWIP
		if (po.cwip && frm.is_new()) return ug_pick_cwip_lines(frm, po);
		ug_apply_po(frm, po);
	});
}

// 2026-12-26: the PO's values into the form (the body of fill_from_po before; a BB PO comes here after the pop-up)
function ug_apply_po(frm, po) {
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
					po.node_id || po.cwip_id, `<a href="/app/ug-site/${po.existing_site}">${po.existing_site}</a>`,  // 2026-12-26: or its CWIP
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
		if (!cint(frm.doc.old_site)) fill("po_receipt_date", frappe.datetime.get_today());  // 2026-12-26: old site - real date by hand
		fill("po_start_date", po.po_start_date);
		// 2026-12-30: PO End Date left blank (user)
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
			const missing = ["work_type"].filter((f) => !frm.doc[f]).map((f) => __(frappe.meta.get_label(frm.doctype, f)));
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
}

// 2026-12-26: user - "BB: the nodes are in the description; each node a separate UG Site, managed like LM; IBD may come
// together". Pop-up: tick the nodes once (a node with a site already stays unticked); every line naming the nodes (T&D,
// and IBD - "the IBD of those nodes") is shared out: a qty left blank = the node's KMZ LM Path (T&D only) + an equal share
// of the rest, so the sites add up to the PO; lines naming no node go whole to the node picked. Make Sites makes one UG
// 2026-12-30: user - "sometimes they get the job of a node from the middle (Job ID 7): an option on the site to create a
// new site with the same PO, same KMZ and same Node ID". Metres typed are taken from this site's T&D line (server:
// create_job_site); blank = the new site starts with no PO line.
function ug_job_site_button(frm) {
	frm.add_custom_button(__("New Site for Another Job (same PO & KMZ)"), () => {
		const d = new frappe.ui.Dialog({
			title: __("New Site for Another Job of {0}", [frm.doc.node_id || frm.doc.name]),
			fields: [
				{ fieldname: "node_id", fieldtype: "Data", label: __("Node ID"), default: frm.doc.node_id },
				{ fieldname: "metres", fieldtype: "Float", label: __("Metres for this Job (taken from this site's T&D)") },
			],
			primary_action_label: __("Create Site"),
			primary_action(v) {
				frappe.call({ method: "underground.underground.doctype.ug_site.ug_site.create_job_site",
					args: { site: frm.doc.name, metres: v.metres, node_id: v.node_id }, freeze: true })
					.then(({ message: r }) => { d.hide(); frappe.set_route("Form", "UG Site", r.name); });
			},
		});
		d.show();
	});
}

// Site per ticked node (server: create_bb_sites).
function ug_pick_bb_nodes(frm, po) {
	if (frm.doc.kmz_file && !po._kmz) {  // 2026-12-26: a KMZ already on the form gives the LM Path metres
		return frappe.call({ method: "underground.underground.doctype.ug_site.ug_site.bb_kmz_metres", args: { kmz_file: frm.doc.kmz_file } })
			.then(({ message }) => ug_pick_bb_nodes(frm, Object.assign(po, { _kmz: message || {} })));
	}
	const lm = (po._kmz || {}).nodes || {};
	const sites = po.bb.sites || {};
	// 2026-12-26: one tick per node; one qty row per PO line and node it names
	const node_rows = po.bb.nodes.map((node) => ({ node, site: sites[node] || "", take: sites[node] ? 0 : 1, kmz_m: flt(lm[node]) || null,
		kind: node === po.bb.route_site ? __("Route (last node to tapping point)") : __("Node") }));  // 2026-12-30: the route site marked
	const rows = [];
	po.bb.lines.forEach((l) => l.nodes.forEach((node) => rows.push({
		line_no: l.line_no, scope: l.scope, po_qty: l.qty, uom: l.uom, node, qty: null,
	})));
	const whole = po.whole_lines || [];  // 2026-12-26: lines naming no node (server: read_po_copy)
	const d = new frappe.ui.Dialog({
		title: __("BB PO {0}: {1}", [po.po_number, po.bb.route]),
		size: "extra-large",
		fields: [
			{ fieldtype: "HTML", options: `<p>${__("Each ticked node becomes its own UG Site. Every PO line naming the nodes (T&D, IBD) is shared out between them: a qty left blank = the node's KMZ LM Path (T&D) + an equal share of the rest, so the sites add up to the PO (the KMZ attached later shares the T&D out again).")}</p>` },
			{
				fieldname: "nodes", fieldtype: "Table", label: __("Nodes"), cannot_add_rows: 1, cannot_delete_rows: 1, in_place_edit: 1, data: node_rows,
				fields: [
					{ fieldname: "node", fieldtype: "Data", label: __("Node"), in_list_view: 1, read_only: 1, columns: 3 },
					{ fieldname: "kind", fieldtype: "Data", label: __("Type"), in_list_view: 1, read_only: 1, columns: 2 },  // 2026-12-30
					{ fieldname: "site", fieldtype: "Data", label: __("Site Already"), in_list_view: 1, read_only: 1, columns: 2 },
					{ fieldname: "kmz_m", fieldtype: "Float", label: __("KMZ LM (m)"), in_list_view: 1, read_only: 1, columns: 2 },
					{ fieldname: "take", fieldtype: "Check", label: __("Make Site"), in_list_view: 1, columns: 1 },  // 2026-12-30: 1 col for Type
				],
			},
			{
				fieldname: "picks", fieldtype: "Table", label: __("PO Lines per Node"), cannot_add_rows: 1, cannot_delete_rows: 1, in_place_edit: 1, data: rows,
				fields: [
					{ fieldname: "line_no", fieldtype: "Data", label: __("PO Line"), in_list_view: 1, read_only: 1, columns: 1 },
					{ fieldname: "scope", fieldtype: "Data", label: __("Scope"), in_list_view: 1, read_only: 1, columns: 1 },
					{ fieldname: "po_qty", fieldtype: "Float", label: __("PO Qty"), in_list_view: 1, read_only: 1, columns: 2 },
					{ fieldname: "uom", fieldtype: "Data", label: __("Unit"), in_list_view: 1, read_only: 1, columns: 1 },
					{ fieldname: "node", fieldtype: "Data", label: __("Node"), in_list_view: 1, read_only: 1, columns: 2 },
					{ fieldname: "qty", fieldtype: "Float", label: __("Qty (blank = shared)"), in_list_view: 1, columns: 3 },
				],
			},
			{ fieldname: "extra_node", fieldtype: "Select", label: __("Lines Naming No Node Go To"), options: po.bb.nodes, default: po.bb.nodes[0],
				hidden: whole.length ? 0 : 1 },
			{ fieldtype: "HTML", options: whole.length ? `<p class="text-muted">${__("Lines naming no node: {0}", [whole.join(" · ")])}</p>` : "" },
		],
		primary_action_label: __("Make Sites"),
		primary_action(v) {
			const take = (v.nodes || []).filter((r) => cint(r.take) && !r.site).map((r) => r.node);  // 2026-12-26: ticked nodes
			if (!take.length) return frappe.msgprint(__("Tick at least one node without a site."));
			const picks = (v.picks || []).filter((r) => take.includes(r.node));
			frappe.call({
				method: "underground.underground.doctype.ug_site.ug_site.create_bb_sites",
				args: {
					file_url: frm.doc.po_copy, extra_node: v.extra_node, lm: lm,
					picks: picks.map((r) => ({ line_no: r.line_no, node: r.node, qty: flt(r.qty) })),
					po_receipt_date: frm.doc.po_receipt_date || frappe.datetime.get_today(), district: frm.doc.district,
				},
				freeze: true, freeze_message: __("Making UG Sites..."),
			}).then(({ message: r }) => {
				d.hide();
				const links = r.created.map((s) => `<a href="/app/ug-site/${s.name}">${s.name}</a> · ${s.node_id}`).join("<br>");
				frappe.msgprint({ title: __("{0} BB UG Site(s) made from PO {1}", [r.created.length, r.po_number]), indicator: "green",
					message: links + (r.existing.length ? "<br><br>" + __("Already had a site: {0}", [r.existing.join(", ")]) : "") });
				frappe.set_route("List", "UG Site", { po_number: r.po_number });
			});
		},
	});
	d.show();
}

// 2026-12-26: client - "service PO: 6 items, each with a CWIP ID; a column for the Node ID found with the help of CWIP; each
// entry a separate UG Site". Pop-up: one row per CWIP (a CWIP with a site already stays unticked), Node ID typed per row (may
// stay blank and be typed on the site later); Make Sites makes one UG Site per ticked CWIP (server: create_cwip_sites).
function ug_pick_cwip_lines(frm, po) {
	const rows = po.cwip.map((c) => ({ cwip_id: c.cwip_id, lines: c.lines, scope: c.scope, qty: c.qty, uom: c.uom,
		site: c.site || "", node_id: "", take: c.site ? 0 : 1 }));
	const d = new frappe.ui.Dialog({
		title: __("Quality Patch PO {0}: {1} CWIP IDs", [po.po_number, rows.length]),
		size: "extra-large",
		fields: [
			{ fieldtype: "HTML", options: `<p>${__("Each ticked CWIP becomes its own UG Site with its PO lines. Type the Node ID found from the CWIP (or later on the site).")}</p>` },
			{
				fieldname: "cwips", fieldtype: "Table", label: __("CWIP IDs"), cannot_add_rows: 1, cannot_delete_rows: 1, in_place_edit: 1, data: rows,
				fields: [
					{ fieldname: "cwip_id", fieldtype: "Data", label: __("CWIP ID"), in_list_view: 1, read_only: 1, columns: 2 },
					{ fieldname: "lines", fieldtype: "Data", label: __("PO Line"), in_list_view: 1, read_only: 1, columns: 1 },
					{ fieldname: "qty", fieldtype: "Float", label: __("PO Qty"), in_list_view: 1, read_only: 1, columns: 1 },
					{ fieldname: "uom", fieldtype: "Data", label: __("Unit"), in_list_view: 1, read_only: 1, columns: 1 },
					{ fieldname: "site", fieldtype: "Data", label: __("Site Already"), in_list_view: 1, read_only: 1, columns: 2 },
					{ fieldname: "node_id", fieldtype: "Data", label: __("Node ID"), in_list_view: 1, columns: 2 },
					{ fieldname: "take", fieldtype: "Check", label: __("Make Site"), in_list_view: 1, columns: 1 },
				],
			},
		],
		primary_action_label: __("Make Sites"),
		primary_action(v) {
			const picks = (v.cwips || []).filter((r) => cint(r.take) && !r.site).map((r) => ({ cwip_id: r.cwip_id, node_id: r.node_id || "" }));
			if (!picks.length) return frappe.msgprint(__("Tick at least one CWIP without a site."));
			frappe.call({
				method: "underground.underground.doctype.ug_site.ug_site.create_cwip_sites",
				args: { file_url: frm.doc.po_copy, picks, po_receipt_date: frm.doc.po_receipt_date || frappe.datetime.get_today(),
					district: frm.doc.district },
				freeze: true, freeze_message: __("Making UG Sites..."),
			}).then(({ message: r }) => {
				d.hide();
				const links = r.created.map((s) => `<a href="/app/ug-site/${s.name}">${s.name}</a> · ${s.cwip_id}${s.node_id ? " · " + s.node_id : ""}`).join("<br>");
				frappe.msgprint({ title: __("{0} UG Site(s) made from PO {1}", [r.created.length, r.po_number]), indicator: "green",
					message: links + (r.existing.length ? "<br><br>" + __("Already had a site: {0}", [r.existing.join(", ")]) : "") });
				frappe.set_route("List", "UG Site", { po_number: r.po_number });
			});
		},
	});
	d.show();
}

// 2026-12-26: user - "LA + old PO = final amount: show the final amount highlighted". Background from UG Settings ->
// LA Final Amount Colour.
function ug_highlight_final_amount(frm) {
	const f = frm.get_field("le_final_amount");
	if (!f || !frm.doc.le_po_number) return;
	const colour = frappe.boot.ug_final_amount_colour || "";  // 2026-12-26: from boot (UG Settings), readable by every user
	$(f.wrapper).find(".control-value, .like-disabled-input, input").css({ background: colour, "font-weight": 700 });
	$(f.wrapper).find(".control-label").css("font-weight", 700);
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
		// 2026-12-04: test run 2 - the KMZ gives "PATAS" for node "PATAS/KHADKIGAON": the same node, only shorter.
		// Compared on letters / digits only, a node that starts with the other's name is no mismatch.
		const ug_norm = (s) => String(s || "").toUpperCase().replace(/[^A-Z0-9]/g, "");
		const [kn, sn] = [ug_norm(kmz.node_id), ug_norm(frm.doc.node_id)];
		if (kn && sn && !(kn.startsWith(sn) || sn.startsWith(kn))) {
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
		if (!frm.doc.kmz_received_date && !cint(frm.doc.old_site)) set.kmz_received_date = frappe.datetime.get_today();  // 2026-12-26
		frm.set_value(set).then(() => {
			// 2026-12-24: user - "there is no option there": an Old Site gets no date from today, so it is asked here
			if (cint(frm.doc.old_site) && !frm.doc.kmz_received_date) {
				frappe.prompt({ fieldname: "kmz_received_date", fieldtype: "Date", label: __("KMZ Received Date"), reqd: 1 },
					(v) => frm.set_value("kmz_received_date", v.kmz_received_date), __("Old Site: when was the KMZ received?"), __("Set"));
			}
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
	// 2026-12-28: user - "there is no supervisor in UG": Supervisor removed
	{ kind: "Vendor", prefix: "vendor", user_field: "vendor_user" },
];

function add_approval_buttons(frm) {
	if (frm.is_new()) return;
	APPROVALS.forEach(({ kind, prefix, user_field }) => {
		if (kind === "Vendor") return; // 2026-11-25: the vendor approves / closes nothing; the assigned vendor is fixed
		const status = frm.doc[`${prefix}_approval_status`];
		const group = __(kind);
		// Only the assigned person approves, rejects or closes; Admin / Back Office follow the board.
		const assignee = frm.doc[user_field] === frappe.session.user;
		// 2026-11-24: Admin may approve / reject / close on behalf of the assigned person
		const admin = frappe.user.has_role(["UG Admin", "System Manager"]);
		const act = (action) => () => window.ug_assignment_action(frm.doc.name, kind, action, () => frm.reload_doc());
		if (status === "In Progress" && (assignee || admin)) frm.add_custom_button(__("Close"), act("close"), group);
		// 2026-12-01: a new PM waits for the COO: Yes -> the PM is asked, No (with reason) -> back to MIS
		if (status === "With COO" && frappe.user.has_role(["UG COO", "UG Admin", "System Manager"])) {
			const decide = (approve, remarks) => frappe.call({
				method: "underground.underground.doctype.ug_site.ug_site.coo_decide_assignment",
				args: { site: frm.doc.name, kind, approve, remarks }, freeze: true,
			}).then(() => frm.reload_doc());
			frm.add_custom_button(__("Approve (COO)"), () =>
				frappe.confirm(__("Approve {0} {1} for this site? The {0} is then asked.", [__(kind), frm.doc.project_manager]),
					() => decide(1)), group);
			frm.add_custom_button(__("Reject (COO)"), () =>
				frappe.prompt({ fieldname: "remarks", fieldtype: "Small Text", label: __("Reason for rejecting"), reqd: 1 },
					({ remarks }) => decide(0, remarks), __("Reject {0}", [__(kind)]), __("Reject")), group);
		}
		// 2026-12-10: saved with "Save only" - send it now
		if (status === "Not Sent" && frm.perm[0] && frm.perm[0].write)
			frm.add_custom_button(__("Send for COO Approval"), () =>
				window.ug_assignment_action(frm.doc.name, kind, "send_request", () => frm.reload_doc()), group);
		// 2026-12-01: rejected - ask the same person again (another person picked on the site is asked on save)
		if (["Rejected", "Rejected by COO"].includes(status) && frm.doc[user_field] !== frappe.session.user && frm.perm[0] && frm.perm[0].write) {
			frm.add_custom_button(__("Ask Again for Approval"), () =>
				frappe.call({
					method: "underground.underground.doctype.ug_site.ug_site.resend_assignment_request",
					args: { site: frm.doc.name, kind }, freeze: true,
				}).then(() => frm.reload_doc()), group);
		}
		if (status !== "Pending") return;
		if (assignee || admin) {
			frm.add_custom_button(assignee ? __("Approve") : __("Approve (as Admin)"), act("approve"), group);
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
	survey: "#0891b2",  // 2026-11-28: survey route from the survey lat / long and geo-tagged survey photos
};

// 2026-11-28: the survey as walked: Survey Start -> geo-tagged survey photos (nearest the start first) -> Survey End
function survey_track(doc) {
	const ok = (lat, lon) => flt(lat) && flt(lon);
	const start = ok(doc.survey_start_latitude, doc.survey_start_longitude)
		? { lat: flt(doc.survey_start_latitude), lon: flt(doc.survey_start_longitude), label: __("Survey Start"), kind: "start" } : null;
	const end = ok(doc.survey_latitude, doc.survey_longitude)
		? { lat: flt(doc.survey_latitude), lon: flt(doc.survey_longitude), label: __("Survey End"), kind: "end" } : null;
	const photos = (doc.survey_photos || []).filter((p) => ok(p.latitude, p.longitude))
		.map((p, i) => ({ lat: flt(p.latitude), lon: flt(p.longitude), label: p.caption || __("Survey Photo {0}", [i + 1]), kind: "photo" }));
	const metres = (a, b) => {
		const r = Math.PI / 180, R = 6371000;
		const x = (b.lon - a.lon) * r * Math.cos(((a.lat + b.lat) / 2) * r), y = (b.lat - a.lat) * r;
		return Math.sqrt(x * x + y * y) * R;
	};
	const from = start || end || photos[0];
	if (from) photos.sort((a, b) => metres(from, a) - metres(from, b));
	const points = [start, ...photos, end].filter(Boolean);
	let length = 0;
	for (let i = 1; i < points.length; i++) length += metres(points[i - 1], points[i]);
	return { points, length };
}


// 2026-12-11: map drawn once Leaflet is loaded; a map error is logged and no longer stops the rest of the form
// (on live it blanked the map, emptied the Create menu and made the PM box come on every save)
function render_kmz_map(frm) {
	window.ug_leaflet().then(() => {
		try {
			render_kmz_map_now(frm);
		} catch (e) {
			console.error("UG site map", e);
		}
	});
}

function render_kmz_map_now(frm) {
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
	const survey = survey_track(frm.doc);  // 2026-11-28
	if (!(pre || post || survey.points.length) || !window.L) {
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
			${survey.points.length ? `<span>${swatch(KMZ_COLORS.survey, true)}${__("Survey (lat / long, photos)")} <b>${format_number(survey.length, null, 0)} m</b></span>` : ""}
			<span>${dot(KMZ_COLORS.site)}${__("Tower (End)")}</span>
			<span>${dot(KMZ_COLORS.tapping)}${__("Tapping (Start)")}</span>
		</div>`);
	const el = field.$wrapper.find(".ug-kmz-map")[0];

	// Mouse-wheel zoom once the map is clicked (so scrolling the form does not zoom it), off again
	// when the mouse leaves; the + / - buttons and double-click always zoom.
	const map = L.map(el, { scrollWheelZoom: false, zoomControl: true, doubleClickZoom: true, maxZoom: 20 });
	map.on("click focus", () => map.scrollWheelZoom.enable());
	map.on("mouseout", () => map.scrollWheelZoom.disable());
	const tiles = frappe.utils.map_defaults.tiles;
	const street = L.tileLayer(tiles.default_tile.url, tiles.default_tile.options).addTo(map);
	const satellite = ug_satellite_layer();  // 2026-12-01: Esri labels (Stadia gave 401 on live)
	L.control.scale({ imperial: false }).addTo(map);

	// Pre-Survey points have a white ring, Post-Survey points a purple one.
	const kmz_layer = (data, is_post) => L.geoJSON(data, {
		style: (f) =>
			f.properties.route === "Existing"
				? { color: KMZ_COLORS.existing, weight: 4, dashArray: "8 6" }
				: f.properties.route === "Other"
					? { color: "#9a9a93", weight: 3, dashArray: "4 6" }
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
	// 2026-11-28: survey lat / long and geo-tagged photos, own colour
	if (survey.points.length) {
		const g = L.featureGroup();
		if (survey.points.length > 1) {
			L.polyline(survey.points.map((p) => [p.lat, p.lon]), { color: KMZ_COLORS.survey, weight: 4, dashArray: "2 8", lineCap: "round" }).addTo(g);
		}
		survey.points.forEach((p) => {
			const big = p.kind !== "photo";
			L.circleMarker([p.lat, p.lon], {
				radius: big ? 8 : 5, color: "#ffffff", weight: 2, fillOpacity: 1,
				fillColor: p.kind === "end" ? KMZ_COLORS.site : p.kind === "start" ? KMZ_COLORS.tapping : KMZ_COLORS.survey,
			}).bindTooltip(frappe.utils.escape_html(p.label), { permanent: big, direction: "right", offset: [8, 0] }).addTo(g);
		});
		overlays[__("Survey (lat / long)")] = g.addTo(map);
	}
	const layers_control = L.control.layers({ [__("Street")]: street, [__("Satellite")]: satellite }, overlays,
		{ collapsed: false }).addTo(map);
	const route = L.featureGroup(Object.values(overlays));
	const fit_route = () => route.getBounds().isValid()
		&& map.fitBounds(route.getBounds(), { padding: [40, 40], maxZoom: 18 });
	const FitControl = L.Control.extend({
		options: { position: "topleft" },
		onAdd() {
			const btn = L.DomUtil.create("a", "leaflet-bar");
			btn.href = "#";
			btn.title = __("Show whole route");
			btn.innerHTML = "&#x2922;";
			btn.style.cssText = "display:block;width:30px;height:30px;line-height:30px;text-align:center;background:#fff;font-size:16px;color:#333";
			L.DomEvent.on(btn, "click", (e) => {
				L.DomEvent.stop(e);
				fit_route();
			});
			return btn;
		},
	});
	new FitControl().addTo(map);

	// The map is drawn while its tab may be hidden: fit it once it gets a size.
	// 2026-12-04: the map stayed grey with only a small corner of tiles. Leaflet ignores invalidateSize() until a view
	// is set, so the first fit used the size measured while the tab was hidden. Now a view is set at once (map
	// "loaded"), every resize re-reads the real size, and the route is re-fitted (shortly after the last resize)
	// until the user drags / zooms the map.
	if (route.getBounds().isValid()) fit_route();
	else map.setView([20.6, 78.9], 5);
	let touched = false, fit_timer = null;
	L.DomEvent.on(el, "mousedown touchstart wheel", () => { touched = true; });
	frm._kmz_observer = new ResizeObserver(() => {
		if (!el.offsetWidth) return;
		map.invalidateSize({ pan: false });
		if (touched) return;
		clearTimeout(fit_timer);
		fit_timer = setTimeout(() => {
			map.invalidateSize({ pan: false });
			fit_route();
		}, 150);
	});
	frm._kmz_observer.observe(el);
	frm._kmz_map = map;
}

// FF1 / Punch Points tab: this site's punch points, with Add buttons (the punch points live on the site).
function render_pp_list(frm) {
	const field = frm.get_field("pp_list_html");
	if (!field) return;
	const $w = field.$wrapper.empty();
	if (frm.is_new()) {
		$w.html(`<div class="text-muted">${__("Save the site first, then add its punch points.")}</div>`);
		return;
	}
	const esc = frappe.utils.escape_html;
	const $bar = $(`<div style="display:flex;gap:8px;margin-bottom:10px">
		<button class="btn btn-xs btn-primary ug-pp-list">${__("Add Punch Points from List")}</button>
		<button class="btn btn-xs btn-default ug-pp-new">${__("New Punch Point")}</button>
		<button class="btn btn-xs btn-default ug-pp-report">${__("Punch Point Report")}</button></div>`).appendTo($w);
	$bar.find(".ug-pp-list").on("click", () => add_punch_points(frm));
	$bar.find(".ug-pp-report").on("click", () =>
		frappe.set_route("query-report", "Site Punch Points", { view: "All Punch Points", ug_site: frm.doc.name, only_open: 0 }));
	$bar.find(".ug-pp-new").on("click", () => frappe.new_doc("UG Punch Point", { ug_site: frm.doc.name }));
	const $list = $(`<div class="text-muted">${__("Loading...")}</div>`).appendTo($w);
	frappe.db.get_list("UG Punch Point", {
		filters: { ug_site: frm.doc.name },
		fields: ["name", "pp_round", "pp_category", "sub_category", "issue_description", "responsible_party", "status", "current_ageing"],
		order_by: "pp_round asc, creation asc",
		limit: 500,
	}).then((rows) => {
		if (!rows.length) {
			$list.html(__("No punch points yet."));
			return;
		}
		const pill = { Open: "red", "In Progress": "orange", Closed: "green" };
		const body = rows.map((r) => `<tr data-name="${esc(r.name)}" style="cursor:pointer">
			<td>${esc(r.name)}</td><td class="text-center">${r.pp_round || ""}</td>
			<td>${esc(r.pp_category || "")}${r.sub_category ? `<br><small class="text-muted">${esc(r.sub_category)}</small>` : ""}</td>
			<td>${esc(r.issue_description || "")}</td><td>${esc(r.responsible_party || "")}</td>
			<td><span class="indicator-pill ${pill[r.status] || "gray"}">${esc(__(r.status || ""))}</span></td>
			<td class="text-right">${r.status === "Closed" ? "" : cint(r.current_ageing) + " " + __("days")}</td></tr>`).join("");
		$list.removeClass("text-muted").html(`<table class="table table-bordered table-hover" style="font-size:12px;margin:0">
			<thead><tr><th>${__("ID")}</th><th>${__("Round")}</th><th>${__("Category")}</th><th>${__("Issue")}</th>
			<th>${__("Responsible")}</th><th>${__("Status")}</th><th class="text-right">${__("Ageing")}</th></tr></thead>
			<tbody>${body}</tbody></table>`);
		$list.find("tr[data-name]").on("click", (e) => frappe.set_route("Form", "UG Punch Point", e.currentTarget.dataset.name));
	});
}

function add_punch_points(frm) {
	const dialog = new frappe.ui.Dialog({
		title: __("Add Punch Points"),
		fields: [
			{ fieldname: "pp_category", label: __("PP Category"), fieldtype: "Link", options: "PP Category", reqd: 1,
			  onchange: () => dialog.set_value("sub_category", null) },  // 2026-12-24: a new category clears the sub-category
			// 2026-12-24: user - "in PP, add sub PP category": only the sub-categories of the chosen category
			{ fieldname: "sub_category", label: __("PP Sub-Category"), fieldtype: "Link", options: "PP Sub Category",
			  get_query: () => ({ filters: { pp_category: dialog.get_value("pp_category") || "" } }) },
			{
				fieldname: "responsible_party",
				label: __("Responsible Party"),
				fieldtype: "Select",
				options: "",  // 2026-12-16: filled from the UG Punch Point "Responsible Party" master below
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
	// 2026-12-16: Responsible Party options from the UG Dropdown master of the punch point field
	ug_master_options("UG Punch Point", "responsible_party").then((o) => dialog.set_df_property("responsible_party", "options", o));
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
// The journey steps (UG_STEPS) across the top of the form: done, current (red when past its SLA) and to come,
// each with its SLA days and owner, and the site's 180-day clock below. A stage opens its tab.
const UG_STAGES = [
	{ name: "1 - PO Receipt", short: __("PO"), tab: "tab_po" },
	{ name: "2 - KMZ and Team", short: __("KMZ & Team"), tab: "tab_kmz" },
	{ name: "3 - Survey and Feasibility", short: __("Survey"), tab: "tab_survey" },
	{ name: "4 - SLD and Exceptions", short: __("SLD"), tab: "tab_survey" },  // 2026-12-01: SLD shares the Survey tab
	{ name: "5 - CWIP, ROW, Job ID, VLC", short: __("CWIP · ROW · VLC"), tab: "tab_cwip" },
	{ name: "6 - Material", short: __("Material"), tab: "tab_material" },
	{ name: "7 - Execution", short: __("Execution"), tab: "tab_execution" },
	{ name: "8 - FF1, PP, ATC", short: __("FF1 · PP · ATC"), tab: "tab_ff1" },
	{ name: "9 - Closure and Billing", short: __("Billing"), tab: "tab_closure" },
];
const UG_SITE_DAYS = 180;

// The steps shown on the Stage Journey, in the order of the form's tabs. Each step is done when its
// own work is done; `stage` is the backend stage whose SLA days it shows. The backend stages
// (UG_STAGES, current_stage, the SLA and the 180-day clock) are not changed by this list.
const UG_ROW_DONE = ["All Received", "Not Required"];
const UG_STEPS = [
	{ short: __("PO"), tab: "tab_po", stage: "1 - PO Receipt", done: (d) => (d.po_lines || []).length > 0 || !!d.po_number },
	// 2026-12-11: user's ask - "KMZ - Assign": green only when the KMZ is received AND the Project Manager is approved by
	// the COO and has accepted (Supervisor not counted for now)
	{ short: __("KMZ - Assign"), tab: "tab_kmz", stage: "2 - KMZ and Team",
		done: (d) => !!cint(d.kmz_received) && ug_assign_done(d) },
	// 2026-12-24: user - "after KMZ, CWIP ID and VLC, then survey"
	{ short: __("CWIP / VLC"), tab: "tab_cwip", stage: "5 - CWIP, ROW, Job ID, VLC", done: (d) => !!d.cwip_id && !!d.vlc_code },
	// 2026-11-27: steps in the process order of the tabs (PO, KMZ, Survey, SLD, CWIP / VLC, ROW, Job ID ...)
	{ short: __("Survey"), tab: "tab_survey", sub: "survey", stage: "3 - Survey and Feasibility",
		done: (d) => d.survey_status === "Done" && d.survey_photos_received === "Yes" },
	{ short: __("SLD"), tab: "tab_survey", sub: "sld", stage: "4 - SLD and Exceptions", done: (d) => !!cint(d.sld_prepared) },
	// 2026-12-01: ROW has its own tab again; Survey and SLD share one
	// 2026-12-21: user - "flow at the top: ROW -> CWIP" - ROW now before CWIP / VLC (as the tabs)
	{ short: __("ROW"), tab: "tab_row", stage: "5 - CWIP, ROW, Job ID, VLC",
		done: (d) => d.row_required === "No" || UG_ROW_DONE.includes(d.row_overall_status) },
	{ short: __("Job ID"), tab: "tab_job", stage: "5 - CWIP, ROW, Job ID, VLC",
		done: (d) => !!d.job_id },  // 2026-12-26: Job ID Approval Status removed
	// 2026-12-04: test run 3 - part of the cable never came, so Material stayed open on a Completed site; a site
	// released for execution (it needs material at the site) has its Material step done
	{ short: __("Material"), tab: "tab_material", stage: "6 - Material",
		done: (d) => !!cint(d.material_dispatched) || !!d.execution_release_date },
	{ short: __("Execution"), tab: "tab_execution", stage: "7 - Execution",
		done: (d) => d.otdr_status === "Passed" || !["", null, undefined, "Pending"].includes(d.ff1_submission_status) },
	{ short: __("FF1 / PP"), tab: "tab_ff1", stage: "8 - FF1, PP, ATC",
		done: (d) => d.ff1_submission_status === "Accepted" && ["No PP", "All Closed", "", null, undefined].includes(d.pp_closure_status) },
	{ short: __("ATC"), tab: "tab_atc", stage: "8 - FF1, PP, ATC", done: (d) => d.atc_status === "Approved" },
	{ short: __("Closure"), tab: "tab_closure", stage: "9 - Closure and Billing", done: (d) => d.handover_status === "Handed Over" },
	{ short: __("Billing"), tab: "tab_billing", stage: "9 - Closure and Billing", done: (d) => d.billing_status === "Paid" },
];

// 2026-12-03: for each step (same order as UG_STEPS) the day it was done and what is still left - shown on the
// step, in its hover card and in the "Next" line of the Stage Journey. Only fields already on the site.
// 2026-12-11: an assignment is done once the person accepted (In Progress) or the work is over (Closed)
const UG_ACCEPTED = ["In Progress", "Closed"];
// (COO approved and PM accepted; Supervisor not counted for now - user's call)
const ug_assign_done = (d) => !!d.project_manager && UG_ACCEPTED.includes(d.pm_approval_status);
const ug_pm_wait = (d) => ({
	"Not Sent": __("Project Manager: not sent for COO approval"),
	"With COO": __("Project Manager: waiting for the COO"),
	Pending: __("Project Manager: waiting for the PM to accept"),
	Rejected: __("Project Manager: rejected by the PM - assign again"),
	"Rejected by COO": __("Project Manager: rejected by the COO - assign again"),
}[d.pm_approval_status] || ug_is(d.pm_approval_status, __("Project Manager")));
const ug_left = (pairs) => pairs.filter(([missing]) => missing).map(([, text]) => text);
const ug_is = (v, label) => __("{0}: {1}", [label, __(v || "Pending")]);
const UG_STEP_EXTRA = [
	{ date: (d) => d.po_start_date, left: (d) => ug_left([[!d.po_number, __("Attach the PO PDF")]]) },
	{ date: (d) => d.kmz_received_date, left: (d) => ug_left([[!d.kmz_file, __("Attach the KMZ")], [!cint(d.kmz_received), __("Tick KMZ Received")],
		// 2026-12-11: the assignment too
		[!d.project_manager, __("Assign the Project Manager")],
		[!!d.project_manager && !UG_ACCEPTED.includes(d.pm_approval_status), ug_pm_wait(d)]]) },
	{ date: (d) => d.vlc_request_date, left: (d) => ug_left([[!d.cwip_id, __("Enter the CWIP ID")], [!d.vlc_code, __("Enter the VLC Code")]]) },  // 2026-12-24: CWIP / VLC after KMZ, as UG_STEPS
	{ date: (d) => d.survey_actual_date, left: (d) => ug_left([[d.survey_status !== "Done", ug_is(d.survey_status, __("Survey"))],
		[d.survey_photos_received !== "Yes", __("Add the geo-tagged survey photos")]]) },
	{ date: (d) => d.sld_upload_date, left: (d) => ug_left([[!d.sld_file, __("Attach the SLD")]]) },  // 2026-12-30: SLD Prepared follows the file
	{ date: () => null, left: (d) => ug_left([[!d.row_required, __("Set ROW Required")],  // 2026-12-21: ROW before CWIP, as UG_STEPS
		[d.row_required === "Yes" && !UG_ROW_DONE.includes(d.row_overall_status), ug_is(d.row_overall_status, __("ROW permissions"))]]) },
	{ date: () => null, left: (d) => ug_left([[!d.job_id, __("Enter the Job ID")]]) },  // 2026-12-26: no Job ID approval
	{ date: (d) => d.airtel_booking_date, left: (d) => ug_left([[!cint(d.material_dispatched) && !d.execution_release_date,
		__("Send material to the site")]]) },
	{ date: (d) => d.final_length_date || d.execution_start_date, left: (d) => ug_left([[d.otdr_status !== "Passed", ug_is(d.otdr_status, __("OTDR test"))]]) },
	{ date: (d) => d.pp_closure_date || d.ff1_submission_date, left: (d) => ug_left([
		[d.ff1_submission_status !== "Accepted", ug_is(d.ff1_submission_status, __("FF1 submission"))],
		[!["No PP", "All Closed", "", null, undefined].includes(d.pp_closure_status), ug_is(d.pp_closure_status, __("Punch points"))]]) },
	{ date: (d) => d.atc_date, left: (d) => ug_left([[d.atc_status !== "Approved", ug_is(d.atc_status, __("ATC"))]]) },
	{ date: (d) => d.handover_date, left: (d) => ug_left([[d.handover_status !== "Handed Over", ug_is(d.handover_status, __("Handover"))]]) },
	{ date: (d) => d.financial_closure_date || d.invoice_date, left: (d) => ug_left([[d.billing_status !== "Paid", ug_is(d.billing_status, __("Billing"))]]) },
];
UG_STEPS.forEach((step, i) => Object.assign(step, UG_STEP_EXTRA[i] || {}));
const ug_role_name = (role) => __(role || "").replace(/^UG /, "");
const ug_short_date = (v) => (v ? moment(frappe.datetime.str_to_obj(v)).format("D MMM") : "");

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
	$("body > .ug-pop").prop("hidden", true);  // 2026-12-03: no hover card left over from the last render
	if (frm.is_new()) {
		// 2026-12-28: user - "open a site, go back, add a new site: the steps show the last site's green marks till a
		// refresh". The tab buttons are reused from the last site: their marks (and tabs hidden as later stages) are cleared
		color_stage_tabs(frm, {}, new Set());
		return;
	}
	const for_doc = frm.doc.name;  // 2026-12-28: the site this render is for
	ug_stage_slas().then((slas) => {
		if (frm.is_new() || frm.doc.name !== for_doc) return;  // 2026-12-28: another (or a new) site opened meanwhile
		wrapper.find(".ug-journey").remove();
		const d = frm.doc;
		const stages = d.is_mobilization ? [UG_STAGES[0], UG_STAGES[8]] : UG_STAGES;
		const flow = d.is_mobilization ? [UG_STEPS[0], UG_STEPS[UG_STEPS.length - 1]] : UG_STEPS;
		const ended = { Completed: "done", Truncated: "stopped", "MO - Billing Only": "done" }[d.current_stage];
		const ageing = cint(d.site_ageing);
		const overdue = cint(d.stage_overdue) === 1;

		// Done = its own work is done; the first step not done is "now" (red when the site's stage is overdue).
		const done = flow.map((s) => ended === "done" || !!s.done(d));
		const current = ended ? -1 : done.indexOf(false);
		const states = {};
		const info = [];  // 2026-12-03: what the hover card shows
		const steps = flow.map((s, i) => {
			const sla = slas[s.stage] || {};
			const state = ended === "stopped" ? "todo" : done[i] ? "done" : i === current ? (overdue ? "late" : "now") : "todo";
			// 2026-12-01: two steps on one tab (Survey + SLD): the tab shows the more urgent one
			const rank = { done: 0, stopped: 0, todo: 1, now: 2, late: 3 };
			if (!(s.tab in states) || rank[state] > rank[states[s.tab]]) states[s.tab] = state;
			const days = sla.end_day != null ? __("Day {0}–{1}", [cint(sla.start_day), cint(sla.end_day)]) : "";
			const tip = [s.short, s.stage, days, sla.owner_role].filter(Boolean).join(" · ");
			const dot = state === "done" ? frappe.utils.icon("check", "xs") : i + 1;
			// 2026-12-03: a short line under each step - Done / Now / Late, or the day the step is due
			const when = s.date ? s.date(d) : null;
			const sub = state === "done" ? ug_short_date(when) || __("Done")
				: { now: __("Now"), late: __("Late") }[state] || (sla.end_day != null ? __("Day {0}", [cint(sla.end_day)]) : "");
			info.push({ label: s.short, state, when, owner: ug_role_name(sla.owner_role), days,
				left: state === "done" || !s.left ? [] : s.left(d) });
			return `<button type="button" class="ug-step ${state}" data-tab="${s.tab}" data-sub="${s.sub || ""}" data-i="${i}" aria-label="${frappe.utils.escape_html(tip)}">
				<span class="ug-dot">${dot}</span>
				<span class="ug-step-label">${frappe.utils.escape_html(s.short)}</span>
				<span class="ug-step-sub">${frappe.utils.escape_html(sub)}</span>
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

		// 2026-12-11: user's ask (simpler for new users) - tabs of stages not reached yet are hidden ("All tabs" shows
		// them); tabs with a step done or under way, and every tab of the current stage, stay
		const cur_stage = current >= 0 ? flow[current].stage : null;
		const order = (st) => UG_STAGES.findIndex((x) => x.name === st);
		const later = new Set();
		if (cur_stage) flow.forEach((s, i) => {
			if (i > current && !done[i] && order(s.stage) > order(cur_stage)) later.add(s.tab);
		});
		flow.forEach((s, i) => { if (done[i] || i === current) later.delete(s.tab); });
		color_stage_tabs(frm, states, later);
		// 2026-12-11: open on the current step's tab when the site is opened (not on every save / reload)
		if (current >= 0 && frm._ug_opened_on !== d.name) {
			frm._ug_opened_on = d.name;
			const f = frm.get_field(flow[current].tab);
			if (f && f.tab) f.tab.set_active();
			if (flow[current].sub) ug_show_subtab(frm, flow[current].tab, flow[current].sub);
		}

		// 2026-12-03: compact card (user: less space, more attractive) - one header line with the 180-day meter,
		// the "Next" line only while the site runs, then the steps with their date / due day
		const done_count = done.filter(Boolean).length;
		let next = "";
		if (current >= 0) {
			// the first thing left on the current step, who has it and how long is left
			const now = info[current];
			const due = sla.end_day != null ? cint(sla.end_day) - ageing : null;
			const due_text = due == null ? "" : due >= 0 ? __("due in {0} days", [due]) : __("{0} days late", [-due]);
			next = `<div class="ug-next ${now.state}" role="button" tabindex="0" data-tab="${flow[current].tab}" data-sub="${flow[current].sub || ""}">
				<span class="ug-next-tag">${__("Next")}</span>
				<span class="ug-next-what">${frappe.utils.escape_html(now.left[0] || now.label)}</span>
				${now.left.length > 1 ? `<span class="ug-next-more">+${now.left.length - 1}</span>` : ""}
				${now.owner ? `<span class="ug-next-who">${frappe.utils.escape_html(now.owner)}</span>` : ""}
				${due_text ? `<span class="ug-next-due">${due_text}</span>` : ""}
			</div>`;
		}
		const over_days = ageing - UG_SITE_DAYS;
		$(`<div class="ug-journey ${!ended && (overdue || over_days > 0) ? "is-late" : ""}">
			<div class="ug-jh">
				<span class="ug-jt">${__("Stage Journey")}</span>
				<span class="ug-jc">${done_count}/${flow.length}</span>
				${pill}
				${facts.length && !next ? `<span class="ug-jf">${facts.join('<i class="ug-sep"></i>')}</span>` : ""}
				<span class="ug-jday ${fill}" title="${__("Day {0} of {1}", [ageing, UG_SITE_DAYS])}">
					<span class="ug-jday-txt"><b>${__("Day {0}", [ageing])}</b> / ${UG_SITE_DAYS}${
						over_days > 0 ? ` <em class="${ended ? "muted" : ""}">+${over_days}</em>` : ""}</span>
					<span class="ug-jday-bar"><i style="width:${pct(ageing)}%"></i></span>
				</span>
			</div>
			${next}
			<div class="ug-steps">${steps.join("")}</div>
		</div>`)
			.prependTo(wrapper)
			// 2026-12-03: hover card - owner, due days, done on, what is left
			.on("mouseenter focusin", ".ug-step", function () {
				const it = info[cint($(this).data("i"))];
				// 2026-12-03: one card on <body>, fixed - inside the form it went under the sticky tab bar
				let $pop = $("body > .ug-pop");
				if (!$pop.length) $pop = $('<div class="ug-pop" hidden></div>').appendTo(document.body);
				if (!it) return;
				const esc = frappe.utils.escape_html;
				const state = { done: __("Done"), now: __("In progress"), late: __("Late"), todo: __("To come") }[it.state];
				const row = (k, v) => (v ? `<div class="ug-pop-row"><span>${k}</span><b>${esc(v)}</b></div>` : "");
				$pop.html(`<div class="ug-pop-head"><b>${esc(it.label)}</b><span class="ug-pop-state ${it.state}">${state}</span></div>
					${row(__("With"), it.owner)}${row(__("Due"), it.days)}
					${row(__("Done on"), it.when ? frappe.datetime.str_to_user(it.when) : "")}
					${it.left.length ? `<div class="ug-pop-left">${__("Still to do")}</div><ul>${it.left.map((l) => `<li>${esc(l)}</li>`).join("")}</ul>` : ""}
					<div class="ug-pop-foot">${__("Click to open the tab")}</div>`);
				const dot = this.getBoundingClientRect();
				$pop.prop("hidden", false);
				const w = $pop.outerWidth();
				const h = $pop.outerHeight();
				const left = Math.min(Math.max(8, dot.left + dot.width / 2 - w / 2), window.innerWidth - w - 8);
				const below = dot.bottom + 6;
				$pop.css({ left, top: below + h > window.innerHeight - 8 ? Math.max(8, dot.top - h - 6) : below });
			})
			.on("mouseleave focusout", ".ug-step", function () {
				$("body > .ug-pop").prop("hidden", true);
			})
			.on("click", ".ug-step, .ug-next", function () {
				const field = frm.get_field($(this).data("tab"));
				if (field && field.tab) field.tab.set_active();
				if ($(this).data("sub")) ug_show_subtab(frm, $(this).data("tab"), $(this).data("sub"));  // 2026-12-11
			});
	});
}

// 2026-12-11: user's ask (approved list) - when each Create item may show: only once its stage is reached / approved
const UG_PP_CLEAR = ["No PP", "All Closed", "", null, undefined];
const UG_CREATE_WHEN = (d) => cint(d.old_site) ? new Proxy({}, { get: () => true }) : ({  // 2026-12-28: old site - every item
	material_request: d.survey_approval_status === "Approved" && d.site_feasibility === "Feasible"
		&& ["In Progress", "Closed"].includes(d.pm_approval_status),
	material_at_site: !!cint(d.material_dispatched),
	ff1_submitted: !["", null, undefined, "Pending"].includes(d.ff1_submission_status),
	ff1_accepted: d.ff1_submission_status === "Accepted" && UG_PP_CLEAR.includes(d.pp_closure_status),
	atc_approved: d.atc_status === "Approved",
	handed_over: d.handover_status === "Handed Over",
});

// 2026-12-11: user's ask - tabs inside a tab. The Survey / SLD tab has two sub-tabs; only the sections of the open one
// show (Frappe has no nested tabs: a bar at the top of the tab shows / hides its sections).
const UG_SUBTABS = {
	// 2026-12-22: user's ask - the KMZ tab split like Survey / SLD: the KMZ (file, route, map) and the team assignment
	tab_kmz: [
		{ key: "kmz", label: __("KMZ"), sections: ["sec_kmz", "sec_kmz_route", "sec_kmz_map"] },  // 2026-12-22: KMZ file, route, map
		{ key: "team", label: __("Team Assignment"), sections: ["sec_team", "sec_assignments"] },  // 2026-12-22: PM / supervisor / vendor
	],
	tab_survey: [
		{ key: "survey", label: __("Survey"), sections: ["sec_survey", "sec_survey_details", "sec_survey_more", "sec_post_survey_kmz",
			"sec_feasibility", "sec_survey_photos", "sec_survey_approval"] },
		{ key: "sld", label: __("SLD"), sections: ["sec_sld", "sec_upload", "sec_exceptions", "sec_followup"] },
	],
	// 2026-12-19: user's ask - ROW and ROW Budget & Payments on their own sub-tabs, like Survey / SLD
	tab_row: [
		{ key: "row", label: __("ROW"), sections: ["sec_row_auth", "sec_row_cost", "sec_row_authorities"] },  // 2026-12-19: authorities
		{ key: "row_money", label: __("ROW Budget & Payments"), sections: ["sec_row_money", "sec_row_money_list"] },  // 2026-12-19: money
	],
	// 2026-12-19: user's ask - FF1 and Punch Points on their own sub-tabs too
	tab_ff1: [
		{ key: "ff1", label: __("FF1"), sections: ["sec_ff1", "sec_final_length"] },  // 2026-12-19: FF1, compliance, final length
		{ key: "pp", label: __("Punch Points"), sections: ["sec_pp_list", "sec_pp", "sec_pp_rounds"] },  // 2026-12-19: list, summary, rounds
	],
};

function ug_setup_subtabs(frm) {
	frm._ug_subtab = frm._ug_subtab || {};
	Object.entries(UG_SUBTABS).forEach(([tab_name, subs]) => {
		const tab = (frm.layout.tabs || []).find((t) => t.df && t.df.fieldname === tab_name);
		if (!tab || !tab.wrapper) return;
		let $bar = $(tab.wrapper).children(".ug-subtabs");
		if (!$bar.length) {
			$bar = $(`<div class="ug-subtabs" role="tablist">${subs.map((x) =>
				`<button type="button" class="ug-subtab" role="tab" data-key="${x.key}">${frappe.utils.escape_html(x.label)}</button>`).join("")}</div>`);
			$(tab.wrapper).prepend($bar);
			$bar.on("click", ".ug-subtab", function () { ug_show_subtab(frm, tab_name, $(this).data("key")); });
		}
		ug_show_subtab(frm, tab_name, frm._ug_subtab[tab_name] || subs[0].key);
	});
	// fix-it buttons (ug_goto_field) open the sub-tab of the field they go to
	frm.ug_open_subtab_of = (fieldname) => {
		let section = null;
		for (const df of frm.meta.fields) {
			if (df.fieldtype === "Section Break" || df.fieldtype === "Tab Break") section = df.fieldname;
			if (df.fieldname === fieldname) break;
		}
		Object.entries(UG_SUBTABS).forEach(([tab_name, subs]) => {
			const sub = subs.find((x) => x.sections.includes(section) || x.sections.includes(fieldname));
			if (sub) ug_show_subtab(frm, tab_name, sub.key);
		});
	};
}

function ug_show_subtab(frm, tab_name, key) {
	const subs = UG_SUBTABS[tab_name];
	if (!subs) return;
	frm._ug_subtab = frm._ug_subtab || {};
	frm._ug_subtab[tab_name] = key;
	subs.forEach((x) => x.sections.forEach((sec) => {
		const f = frm.fields_dict[sec];
		if (f && f.wrapper) $(f.wrapper).toggleClass("ug-subtab-off", x.key !== key);
	}));
	const tab = (frm.layout.tabs || []).find((t) => t.df && t.df.fieldname === tab_name);
	if (tab && tab.wrapper) $(tab.wrapper).find(".ug-subtab").each(function () {
		$(this).toggleClass("active", $(this).data("key") === key).attr("aria-selected", $(this).data("key") === key);
	});
}

frappe.ui.form.on("UG Site", {
	refresh: ug_setup_subtabs,
});

// 2026-12-28: user - Airtel's challan names the node's CWIP ID: the inwards mapped to this site, on the Material tab
frappe.ui.form.on("UG Site", {
	refresh(frm) {
		const f = frm.fields_dict.airtel_inward_html;
		if (!f || frm.is_new()) return;
		const for_doc = frm.doc.name;  // 2026-12-28: drop a late answer for another site
		frappe.call({ method: "underground.challan.site_inwards", args: { site: frm.doc.name } }).then(({ message: rows }) => {
			if (frm.doc.name !== for_doc) return;
			const esc = frappe.utils.escape_html;
			if (!(rows || []).length) {
				f.$wrapper.html(`<p class="text-muted">${__("No Airtel inward with this site's CWIP ID yet.")}</p>`);
				return;
			}
			const body = rows.map((r) => (r.items || []).map((it, i) => `<tr>
				${i ? "<td></td><td></td>" : `<td><a href="/app/stock-entry/${encodeURIComponent(r.name)}">${esc(r.ug_challan_no || r.name)}</a></td>
				<td>${frappe.datetime.str_to_user(r.ug_challan_date || r.posting_date)}</td>`}
				<td>${esc(it.item_name || it.item_code)}</td><td class="text-right">${format_number(it.qty)} ${esc(it.uom || "")}</td></tr>`).join("")).join("");
			f.$wrapper.html(`<table class="table table-bordered table-sm"><thead><tr><th>${__("Challan No")}</th><th>${__("Date")}</th>
				<th>${__("Item")}</th><th class="text-right">${__("Qty")}</th></tr></thead><tbody>${body}</tbody></table>`);
		});
	},
});

// 2026-12-19: another form asked to open this site on a tab (underground.js ug_open_site_tab) - after the form has drawn
frappe.ui.form.on("UG Site", {
	refresh(frm) {
		const want = JSON.parse(sessionStorage.getItem("ug_site_open_tab") || "null");  // 2026-12-19: {site, tab}
		if (!want || want.site !== frm.doc.name) return;
		sessionStorage.removeItem("ug_site_open_tab");  // 2026-12-19: once only
		setTimeout(() => {
			const tab = (frm.layout.tabs || []).find((t) => t.df && t.df.fieldname === want.tab);
			if (tab) tab.set_active();  // 2026-12-19: e.g. the Material tab
		}, 300);
	},
});

frappe.dom.set_style(`
/* 2026-12-11: section cards and heading colours moved to underground.js for every form (user) */
.ug-subtab-off { display: none !important; }
/* 2026-12-11: later-stage tabs hidden; "All tabs" switch; the Next line opens its tab */
.ug-site-form .ug-tab-later { display: none !important; }
.ug-all-tabs .nav-link { color: var(--text-muted) !important; font-size: var(--text-sm); border: 0; background: none; }
.ug-all-tabs .nav-link:hover { color: var(--text-color) !important; }
.ug-next[role="button"] { cursor: pointer; }
.ug-next[role="button"]:hover .ug-next-what { text-decoration: underline; }
.ug-subtabs { display: flex; flex-wrap: wrap; gap: var(--margin-sm); margin: var(--margin-md) var(--padding-md) var(--margin-sm); }  /* 2026-12-19: pills, no line */
.ug-subtab { border: 1px solid var(--border-color); background: var(--subtle-fg, var(--gray-100));  /* 2026-12-19: closed one - soft grey pill */
	padding: var(--padding-xs) var(--padding-lg); border-radius: var(--border-radius-full, 999px);  /* 2026-12-19: rounded pill */
	font-size: var(--text-md); color: var(--text-muted); font-weight: 500; transition: background .15s, color .15s; }  /* 2026-12-19 */
.ug-subtab:hover { color: var(--ug-subtab, var(--ug-brand, var(--primary))); border-color: var(--ug-subtab, var(--ug-brand, var(--primary))); }  /* 2026-12-19: hover - sub-tab colour edge */
.ug-subtab.active { background: var(--ug-subtab, var(--ug-brand, var(--primary))); border-color: var(--ug-subtab, var(--ug-brand, var(--primary)));  /* 2026-12-19: open one filled - UG Settings -> Sub-tab Colour */
	color: var(--ug-card-bg, var(--card-bg)); font-weight: 600; box-shadow: var(--shadow-sm); }  /* 2026-12-19: text in the card colour */
`);

// Each tab gets the colour of its journey step: green done, blue now, red late, grey to come.
// 2026-12-11: tabs in `later` (stages not reached) are hidden unless "All tabs" is on (kept per browser)
const UG_ALL_TABS_KEY = "ug_site_all_tabs";
function color_stage_tabs(frm, states, later) {
	$(frm.layout.wrapper).addClass("ug-site-form");
	// 2026-12-11: only when UG Settings -> Site Form: Hide Tabs of Later Stages is ticked
	later = cint((frappe.boot.ug_ui || {}).hide_later_tabs) && !cint(frm.doc.old_site) ? later || new Set() : new Set();  // 2026-12-28: old site - all tabs
	const all = localStorage.getItem(UG_ALL_TABS_KEY) === "1";
	let active_hidden = false;
	for (const tab of frm.layout.tabs || []) {
		const link = tab.tab_link && tab.tab_link.find(".nav-link");
		if (!link || !link.length) continue;
		link.removeClass("ug-tab-done ug-tab-now ug-tab-late ug-tab-todo");
		const state = states[tab.df.fieldname];
		if (state) link.addClass(`ug-tab-${state}`);
		const hide = !all && later.has(tab.df.fieldname);
		tab.tab_link.toggleClass("ug-tab-later", hide);
		if (hide && link.hasClass("active")) active_hidden = true;
	}
	if (active_hidden) {
		const first = (frm.layout.tabs || []).find((t) => t.tab_link && !t.tab_link.hasClass("ug-tab-later") && !t.tab_link.hasClass("hide"));
		if (first) first.set_active();
	}
	const $bar = frm.layout.tabs && frm.layout.tabs[0] && frm.layout.tabs[0].tab_link && frm.layout.tabs[0].tab_link.parent();
	if (!$bar || !$bar.length) return;
	$bar.find(".ug-all-tabs").remove();
	if (!later.size) return;
	$(`<li class="nav-item ug-all-tabs"><button type="button" class="nav-link">${
		all ? __("Fewer tabs") : __("All tabs (+{0})", [later.size])}</button></li>`)
		.appendTo($bar)
		.on("click", "button", () => {
			localStorage.setItem(UG_ALL_TABS_KEY, all ? "0" : "1");
			color_stage_tabs(frm, states, later);
		});
}

// 2026-12-01: Billing tab - Job Progress & Finance
frappe.dom.set_style(`
/* 2026-12-03: the finance block now has its own full-width section - physical and financial cards side by side */
.ug-fin { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 420px), 1fr)); gap: var(--margin-md); align-items: start; }
.ug-fin-card { background: var(--card-bg); border: 1px solid var(--border-color); border-radius: var(--border-radius-lg);
	padding: var(--padding-md) var(--padding-lg); min-width: 0; }
.ug-fin-head { display: flex; align-items: center; gap: var(--margin-sm); flex-wrap: wrap; margin-bottom: var(--margin-sm); }
.ug-fin-title { font-weight: 600; color: var(--heading-color, var(--text-color)); }
.ug-fin-overall { margin-left: auto; color: var(--text-muted); font-size: var(--text-sm); white-space: nowrap; }
.ug-fin-overall b { color: var(--text-color); font-size: var(--text-lg); }
.ug-fin-bar { height: 6px; border-radius: 3px; background: var(--gray-200); overflow: hidden; }
.ug-fin-bar > span { display: block; height: 100%; border-radius: 3px; background: var(--blue-500); }
.ug-fin-bar-lg { height: 8px; margin-bottom: var(--margin-md); }
/* 2026-12-04: steps wrap onto more rows (no sideways scroll), full names shown */
.ug-fin-steps { display: grid; grid-template-columns: repeat(auto-fill, minmax(140px, 1fr)); gap: var(--margin-sm); }
.ug-fin-step { min-width: 0; padding: 8px 10px; border: 1px solid var(--border-color);
	border-radius: var(--border-radius-md); background: var(--subtle-fg, var(--gray-50)); }
.ug-fin-step-head { display: flex; align-items: baseline; justify-content: space-between; gap: 6px; margin-bottom: 6px; }
.ug-fin-step-label { font-size: var(--text-sm); color: var(--text-color); line-height: 1.3; overflow-wrap: anywhere; }
.ug-fin-step-pct { font-size: var(--text-sm); font-weight: 600; font-variant-numeric: tabular-nums; flex: none; }
.ug-fin-step.done .ug-fin-bar > span { background: var(--green-500); }
.ug-fin-step.done .ug-fin-step-pct { color: var(--green-600); }
.ug-fin-step.todo .ug-fin-step-pct { color: var(--text-muted); }
.ug-fin-tiles { display: grid; grid-template-columns: repeat(auto-fill, minmax(170px, 1fr)); gap: var(--margin-sm); }
.ug-fin-tile { padding: 8px 10px; border: 1px solid var(--border-color); border-radius: var(--border-radius-md); min-width: 0; }
.ug-fin-tile-label { font-size: var(--text-xs); color: var(--text-muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.ug-fin-tile-value { font-size: var(--text-md); font-weight: 600; font-variant-numeric: tabular-nums; white-space: nowrap;
	overflow: hidden; text-overflow: ellipsis; }
.ug-fin-tile.good .ug-fin-tile-value { color: var(--green-600); }
.ug-fin-tile.warn .ug-fin-tile-value { color: var(--orange-600); }
`);

frappe.dom.set_style(`
/* 2026-12-10: user's ask - no sideways scrollbar under the tabs: the tabs that do not fit go to a second line */
.ug-site-form .form-tabs-list .form-tabs { flex-wrap: wrap; overflow: visible; row-gap: 0; }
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
/* 2026-12-03: Stage Journey - compact card */
.ug-journey { position: relative; background: var(--card-bg); border: 1px solid var(--border-color); border-radius: 12px;
	padding: 10px 14px 8px; margin-bottom: var(--margin-sm); box-shadow: 0 1px 3px rgba(16,24,40,.06); }
.ug-journey::before { content: ""; position: absolute; left: -1px; top: 10px; bottom: 10px; width: 3px; border-radius: 0 3px 3px 0;
	background: var(--green-500); }
.ug-journey.is-late::before { background: var(--red-500); }
.ug-jh { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 8px; }
.ug-jt { font-weight: 700; font-size: var(--text-md); color: var(--heading-color, var(--text-color)); }
.ug-jc { font-size: 11px; font-weight: 700; color: var(--text-muted); background: var(--gray-100); border-radius: 999px; padding: 1px 7px;
	font-variant-numeric: tabular-nums; }
.ug-jf { display: inline-flex; flex-wrap: wrap; align-items: center; gap: 2px 0; font-size: var(--text-xs); color: var(--text-muted); }
.ug-sep { display: inline-block; width: 3px; height: 3px; border-radius: 50%; background: var(--gray-400); margin: 0 7px; }
.ug-late { color: var(--red-600); font-weight: 600; }
.ug-jday { margin-left: auto; display: flex; flex-direction: column; gap: 3px; min-width: 130px; }
.ug-jday-txt { font-size: 11px; color: var(--text-muted); text-align: right; white-space: nowrap; font-variant-numeric: tabular-nums; }
.ug-jday-txt b { color: var(--text-color); font-size: var(--text-xs); }
.ug-jday-txt em { font-style: normal; font-weight: 700; color: var(--red-600); }
.ug-jday-txt em.muted { color: var(--text-muted); }
.ug-jday-bar { position: relative; height: 4px; border-radius: 2px; background: var(--gray-100); overflow: hidden; }
.ug-jday-bar i { position: absolute; inset: 0 auto 0 0; border-radius: 2px; background: var(--blue-500); }
.ug-jday.orange .ug-jday-bar i { background: var(--orange-500); }
.ug-jday.red .ug-jday-bar i { background: var(--red-500); }
.ug-jday.green .ug-jday-bar i { background: var(--green-500); }
.ug-jday.gray .ug-jday-bar i { background: var(--gray-500, var(--gray-400)); }
.ug-next { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 8px; margin-top: 8px; padding: 4px 8px 4px 4px;
	border-radius: 8px; background: var(--blue-50, var(--gray-50)); font-size: var(--text-xs); }
.ug-next.late { background: var(--red-50, #fff5f5); }
.ug-next-tag { font-size: 10px; font-weight: 700; text-transform: uppercase; letter-spacing: .05em; color: #fff;
	background: var(--blue-500); border-radius: 5px; padding: 2px 6px; }
.ug-next.late .ug-next-tag { background: var(--red-500); }
.ug-next-what { font-weight: 600; color: var(--text-color); }
.ug-next-more { font-weight: 600; color: var(--text-muted); }
.ug-next-who { color: var(--text-muted); }
.ug-next-who::before, .ug-next-due::before { content: "·"; margin-right: 8px; color: var(--gray-400); }
.ug-next-due { font-weight: 600; color: var(--blue-600); }
.ug-next.late .ug-next-due { color: var(--red-600); }
.ug-steps { display: flex; overflow-x: auto; margin-top: 10px; padding: 2px 0; scrollbar-width: thin; }
.ug-step { flex: 1 0 58px; position: relative; display: flex; flex-direction: column; align-items: center; gap: 1px;
	background: none; border: 0; padding: 0 2px; cursor: pointer; color: var(--text-muted); }
.ug-step::before { content: ""; position: absolute; top: 9px; left: -50%; width: 100%; height: 2px; background: var(--gray-200); }
.ug-step:first-child::before { display: none; }
.ug-step.done::before, .ug-step.now::before { background: var(--green-500); }
.ug-step.late::before { background: linear-gradient(90deg, var(--green-500), var(--red-500)); }
.ug-dot { position: relative; z-index: 1; width: 20px; height: 20px; border-radius: 50%; display: flex; align-items: center;
	justify-content: center; font-size: 10px; font-weight: 700; background: var(--card-bg); border: 1.5px solid var(--gray-300);
	color: var(--text-muted); transition: transform .15s; }
.ug-step:hover .ug-dot, .ug-step:focus-visible .ug-dot { transform: scale(1.15); }
.ug-step.done .ug-dot { background: var(--green-500); border-color: var(--green-500); color: #fff; }
.ug-step.done .ug-dot .icon { stroke: #fff; width: 10px; height: 10px; }
.ug-step.now .ug-dot { border: 2px solid var(--blue-500); color: var(--blue-600); box-shadow: 0 0 0 3px var(--blue-100); }
.ug-step.late .ug-dot { border-color: var(--red-500); background: var(--red-500); color: #fff; box-shadow: 0 0 0 3px var(--red-100); }
.ug-step.now .ug-dot, .ug-step.late .ug-dot { animation: ug-pulse 2s ease-in-out infinite; }
.ug-step-label { margin-top: 3px; font-size: 11px; font-weight: 600; line-height: 1.15; text-align: center; white-space: nowrap;
	color: var(--text-muted); }
.ug-step.done .ug-step-label { color: var(--text-color); }
.ug-step.now .ug-step-label { color: var(--blue-600); }
.ug-step.late .ug-step-label { color: var(--red-600); }
.ug-step-sub { font-size: 10px; line-height: 1.15; color: var(--text-light, var(--text-muted)); white-space: nowrap; }
.ug-step.now .ug-step-sub { color: var(--blue-600); font-weight: 600; }
.ug-step.late .ug-step-sub { color: var(--red-600); font-weight: 600; }
.ug-step:focus-visible { outline: none; }
.ug-step:focus-visible .ug-step-label { text-decoration: underline; }
/* hover card (on <body>) */
.ug-pop { position: fixed; z-index: 1060; width: 230px; padding: 9px 11px; border-radius: 10px; background: var(--card-bg);
	border: 1px solid var(--border-color); box-shadow: 0 10px 28px rgba(16,24,40,.18); font-size: var(--text-xs); pointer-events: none; }
.ug-pop[hidden] { display: none; }
.ug-pop-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 5px; font-size: var(--text-sm); }
.ug-pop-state { font-size: 10px; font-weight: 700; border-radius: 999px; padding: 1px 7px; background: var(--gray-100); color: var(--text-muted); }
.ug-pop-state.done { background: var(--green-100); color: var(--green-700, var(--green-600)); }
.ug-pop-state.now { background: var(--blue-100); color: var(--blue-700, var(--blue-600)); }
.ug-pop-state.late { background: var(--red-100); color: var(--red-700, var(--red-600)); }
.ug-pop-row { display: flex; justify-content: space-between; gap: 10px; padding: 1px 0; color: var(--text-muted); }
.ug-pop-row b { color: var(--text-color); font-weight: 600; text-align: right; }
.ug-pop-left { margin-top: 5px; font-size: 10px; font-weight: 700; text-transform: uppercase; letter-spacing: .05em; color: var(--text-muted); }
.ug-pop ul { margin: 2px 0 0; padding-left: 15px; }
.ug-pop li { margin: 1px 0; color: var(--text-color); }
.ug-pop-foot { margin-top: 5px; font-size: 10px; color: var(--text-light, var(--text-muted)); }
@keyframes ug-pulse { 50% { box-shadow: 0 0 0 6px transparent; } }
@media (prefers-reduced-motion: reduce) { .ug-step .ug-dot { animation: none !important; transition: none; } }
`);


// Billing tab: physical progress and financial progress of the job, side by side, and financial closure.
function render_finance(frm) {
	const field = frm.get_field("finance_html");
	if (!field || frm.is_new() || frm.doc.is_mobilization) return;
	const $w = field.$wrapper;
	const esc = frappe.utils.escape_html;
	const money = (v) => format_currency(v || 0, "INR", 0);
	frappe.call({ method: "underground.underground.doctype.ug_invoice.ug_invoice.job_finance", args: { site: frm.doc.name } })
		.then(({ message: f }) => {
			// 2026-12-01: physical progress on one line at the top (one cell per step, scrolls sideways instead of
			// wrapping when zoomed), the money below as tiles - no floats, so it holds at any zoom
			const pct = (v) => `${Math.round(flt(v))}%`;
			const tone = (v) => (flt(v) >= 100 ? "done" : flt(v) > 0 ? "doing" : "todo");
			const pill = (text, color) => `<span class="indicator-pill ${color}">${esc(__(text || ""))}</span>`;
			const steps = f.physical.map((p) => `
				<div class="ug-fin-step ${tone(p.percent)}" title="${esc(p.label)}: ${pct(p.percent)}">
					<div class="ug-fin-step-head"><span class="ug-fin-step-label">${esc(p.label)}</span>
						<span class="ug-fin-step-pct">${pct(p.percent)}</span></div>
					<div class="ug-fin-bar"><span style="width:${Math.min(flt(p.percent), 100)}%"></span></div>
				</div>`).join("");
			const tile = (label, value, cls = "") => `
				<div class="ug-fin-tile ${cls}"><div class="ug-fin-tile-label">${label}</div>
					<div class="ug-fin-tile-value">${value}</div></div>`;
			$w.html(`<div class="ug-fin">
				<div class="ug-fin-card">
					<div class="ug-fin-head">
						<span class="ug-fin-title">${__("Physical Progress")}</span>
						${pill(f.operational_status, f.operational_status === "Completed" ? "green" : "blue")}
						<span class="ug-fin-overall">${__("Overall")} <b>${pct(f.overall)}</b></span>
					</div>
					<div class="ug-fin-bar ug-fin-bar-lg"><span style="width:${Math.min(flt(f.overall), 100)}%"></span></div>
					<div class="ug-fin-steps">${steps}</div>
				</div>
				<div class="ug-fin-card">
					<div class="ug-fin-head">
						<span class="ug-fin-title">${__("Financial Progress")}</span>
						${pill(f.financial_status, f.financial_status === "Financially Closed" ? "green" : "orange")}
						<span class="ug-fin-overall">${__("Realization")} <b>${pct(f.realization)}</b></span>
					</div>
					<div class="ug-fin-tiles">
						${tile(__("Approved PO Value"), money(f.po_value))}
						${tile(__("ATC Billing"), money(f.atc_billed))}
						${tile(__("Invoiced (excl. GST)"), money(f.invoiced_basic))}
						${tile(__("Invoiced (incl. GST)"), money(f.invoiced_total))}
						${tile(__("Payment Received"), money(f.received), "good")}
						${tile(__("Outstanding Receivables"), money(f.outstanding), flt(f.outstanding) > 0 ? "warn" : "")}
						${tile(__("Retention Outstanding"), money(f.retention))}
						${tile(__("Penalties / Deductions"), money(f.deductions))}
						${tile(__("Rewards"), money(f.rewards))}
					</div>
				</div>
				<div class="ug-fin-card ug-site-money"></div>
			</div>`);
			ug_site_money(frm, $w.find(".ug-site-money"));  // 2026-12-16: cost and billing of the site
		});
	if (frappe.user.has_role(["UG CFO", "UG Admin", "System Manager"])) {
		const reopen = frm.doc.financial_status === "Financially Closed";
		frm.add_custom_button(reopen ? __("Reopen Financially") : __("Close Financially"), () =>
			frappe.confirm(reopen ? __("Reopen this job financially?") : __("Close this job financially? All stages must be billed and every invoice settled, retention included."),
				() => frappe.call({ method: "underground.underground.doctype.ug_invoice.ug_invoice.close_financially",
					args: { site: frm.doc.name, reopen: reopen ? 1 : 0 }, freeze: true }).then(() => frm.reload_doc())), __("Billing"));
	}
	const when = UG_CREATE_WHEN(frm.doc);  // 2026-12-11
	if (when.ff1_accepted && frappe.user.has_role(["UG FF1 ATC", "UG Admin", "System Manager"])) {
		// 2026-12-12: ATOC back (In-Building too) - one menu item for both certificates
		frm.add_custom_button(__("ATC / ATOC Certificate"), () => frappe.new_doc("UG Billing Certificate", { ug_site: frm.doc.name }), __("Create"));
	}
	// 2026-11-21: Airtel Material Reco of this job, filled by the system from the stock records
	// 2026-11-28: roles from UG Settings -> Who Can Do What
	if ((when.atc_approved || when.handed_over) && frappe.user.has_role((frappe.boot.ug_roles || {}).roles_material_reco || ["UG Material", "UG Material", "UG Billing Invoicing", "UG Admin", "System Manager"])) {
		frm.add_custom_button(__("Material Reco (Airtel)"), () => frappe.new_doc("UG Material Reco", { ug_site: frm.doc.name }), __("Create"));
	}
}

// 2026-12-16: user - the site's input (material taken / used / to recover for duct and fibre alike, vendor, ROW) against
// its billing, and the margin (underground.site_money.site_summary)
function ug_site_money(frm, $card) {
	frappe.xcall("underground.site_money.site_summary", { site: frm.doc.name }).then((m) => {
		if (!m) return;
		const esc = frappe.utils.escape_html;
		const money = (v) => format_currency(flt(v), frappe.boot.sysdefaults.currency, 0);
		const num = (v) => format_number(flt(v), null, 3);
		const tile = (label, value, cls = "") => `<div class="ug-fin-tile ${cls}"><div class="ug-fin-tile-label">${label}</div>
			<div class="ug-fin-tile-value">${value}</div></div>`;
		const tone = (v) => (flt(v) < 0 ? "warn" : "good");  // 2026-12-16: loss in orange, profit in green
		const mats = m.materials.length ? `<div style="overflow-x:auto;margin-bottom:var(--margin-sm)">
			<table class="table table-bordered table-sm" style="margin:0;font-size:13px">
			<thead><tr style="background:var(--subtle-fg)"><th>${__("Material")}</th><th class="text-right">${__("Asked")}</th>
				<th class="text-right">${__("Taken")}</th><th class="text-right">${__("Consumed")}</th><th class="text-right">${__("Wastage")}</th>
				<th class="text-right">${__("Recover from Contractor")}</th><th class="text-right">${__("Value Taken")}</th>
				<th class="text-right">${__("Value Used")}</th><th class="text-right">${__("Value to Recover")}</th></tr></thead>
			<tbody>${m.materials.map((r) => `<tr><td><b>${esc(r.item)}</b> <span class="text-muted">${esc(r.uom || "")}</span></td>
				<td class="text-right">${num(r.asked)}</td><td class="text-right">${num(r.taken)}</td><td class="text-right">${num(r.consumed)}</td>
				<td class="text-right">${num(r.wastage)}</td><td class="text-right"><b>${num(r.recover)}</b></td>
				<td class="text-right">${money(r.taken_value)}</td><td class="text-right">${money(r.used_value)}</td>
				<td class="text-right">${money(r.recover_value)}</td></tr>`).join("")}</tbody></table></div>` : "";
		$card.html(`<div class="ug-fin-head"><span class="ug-fin-title">${__("Site Cost and Billing")}</span></div>
			${mats}
			<div class="ug-fin-tiles">
				${tile(__("Material Used"), money(m.cost.material))}
				${tile(__("Material to Recover"), money(m.cost.material_recover))}
				${tile(__("Vendor Cost (paid {0})", [money(m.cost.vendor_paid)]), money(m.cost.vendor))}
				${tile(__("ROW Budget (paid {0})", [money(m.cost.row_paid)]), money(m.cost.row))}
				${tile(__("Total Site Input"), money(m.cost.total))}
				${tile(__("PO Value"), money(m.billing.po_value))}
				${tile(__("Invoiced (excl. GST)"), money(m.billing.invoiced))}
				${tile(__("Payment Received"), money(m.billing.received), "good")}
				${tile(__("Margin on Invoiced"), money(m.margin.on_invoiced), tone(m.margin.on_invoiced))}
				${tile(__("Margin on PO"), money(m.margin.on_po), tone(m.margin.on_po))}
			</div>`);
	});
}

// 2026-11-24: "Release Balance to PM": what is left in the site's warehouse; the usable part goes to the
// Project Manager's own stock (for his next site), the difference is booked as wastage (Damage / Scrap).
function ug_release_to_pm(frm) {
	frappe.call({ method: "underground.pm_stock.release_preview", args: { site: frm.doc.name } }).then(({ message: p }) => {
		const rows = (p && p.rows) || [];
		if (!rows.length) {
			frappe.msgprint(__("Nothing is left in the site's warehouse."));
			return;
		}
		const d = new frappe.ui.Dialog({
			title: __("Release Balance to {0}", [p.project_manager]),
			size: "large",
			fields: [{
				fieldname: "rows", fieldtype: "Table", cannot_add_rows: 1, cannot_delete_rows: 1, in_place_edit: 1, data: rows,
				fields: [
					{ fieldname: "item", fieldtype: "Link", options: "UG Material Item", label: __("Item"), in_list_view: 1, read_only: 1, columns: 3 },
					{ fieldname: "uom", fieldtype: "Data", label: __("UOM"), in_list_view: 1, read_only: 1, columns: 1 },
					{ fieldname: "balance", fieldtype: "Float", label: __("Left at Site"), in_list_view: 1, read_only: 1, columns: 2 },
					{ fieldname: "norm", fieldtype: "Percent", label: __("Wastage Norm"), in_list_view: 1, read_only: 1, columns: 2 },
					{ fieldname: "usable", fieldtype: "Float", label: __("Usable (to PM)"), in_list_view: 1, columns: 2 },
				],
			}],
			primary_action_label: __("Release"),
			primary_action(values) {
				const data = (values.rows || []).map((r) => ({ item: r.item, usable: r.usable }));
				const waste = (values.rows || []).filter((r) => (r.balance || 0) - (r.usable || 0) > 0.001)
					.map((r) => `${r.item}: ${format_number(r.balance - r.usable, null, 2)}`);
				frappe.confirm(__("Usable material goes to {0}'s stock.", [p.project_manager])
					+ (waste.length ? "<br>" + __("Booked as wastage") + ": " + waste.join(", ") : ""), () =>
					frappe.call({ method: "underground.pm_stock.release_to_pm", args: { site: frm.doc.name, rows: data }, freeze: true })
						.then(({ message }) => {
							d.hide();
							frappe.show_alert({ message: __("Done: {0}", [message.join(", ")]), indicator: "green" });
							frm.reload_doc();
						}));
			},
		});
		d.show();
	});
}

// 2026-12-01: Survey Photos Received / Final Geo-tagged Photos follow the photo tables (the server sets them on save)
function ug_photos_received(frm) {
	const has = (table) => (frm.doc[table] || []).some((r) => r.photo);
	frm.set_value("survey_photos_received", has("survey_photos") ? "Yes" : "No");
	frm.set_value("final_photos_status", has("final_photos") ? "Received" : "Pending");
}
frappe.ui.form.on("UG Site", {
	survey_photos_remove: ug_photos_received,
	final_photos_remove: ug_photos_received,
});
frappe.ui.form.on("UG Photo", {
	photo(frm) {
		if (frm.doctype === "UG Site") ug_photos_received(frm);
	},
});

// 2026-12-01: Survey Approval - Approve / Reject Survey buttons for the roles in UG Settings -> Who Can Do What ->
// Approve Survey, while the survey is Done and waiting (or rejected)
frappe.ui.form.on("UG Site", {
	refresh(frm) {
		// 2026-12-16: PM first, then the COO - the buttons only for the person whose turn it is (server decides)
		const step = (frm.doc.__onload || {}).survey_decider;
		if (frm.is_new() || !step) return;
		const path = "underground.underground.doctype.ug_site.ug_site.";
		const group = __("Survey");
		frm.add_custom_button(step === "pm" ? __("Approve Survey (send to COO)") : __("Approve Survey"), () =>
			frappe.call(path + "approve_survey", { site: frm.doc.name }).then(() => frm.reload_doc()), group);
		frm.add_custom_button(__("Reject Survey"), () =>
			frappe.prompt({ fieldname: "reason", fieldtype: "Small Text", label: __("Reason"), reqd: 1 }, (v) =>
				frappe.call(path + "reject_survey", { site: frm.doc.name, reason: v.reason }).then(() => frm.reload_doc()),
			__("Reject Survey")), group);
	},
});

// ---------------------------------------------------------------- 2026-12-01: sections saved permanently
// Saving asks "Save permanently?" for the sections changed: Yes locks them (read-only; only the COO unlocks, with a
// reason), No keeps them as a draft. A section = one permission level of the client's role sheet (ug_site.py SECTIONS).
const UG_SECTIONS = { 1: "PO & KMZ", 2: "Survey & SLD", 3: "CWIP / VLC / Job ID", 4: "ROW", 5: "Material",
	6: "Execution & DPR", 7: "FF1 / PP / ATC", 8: "Client Billing", 9: "Site Closure" };
// 2026-12-02: what "Save permanently" locks (ug_site.py LOCK_PARTS): level 1 split into PO and KMZ, the PM / supervisor
// assignment never locked
const UG_LOCK_PARTS = { ...UG_SECTIONS, 1: "PO", 10: "KMZ" };
const UG_SPLIT_LEVEL = 1, UG_KMZ_PART = 10, UG_KMZ_FIRST = "kmz_received", UG_ASSIGN_FIRST = "project_manager";
const UG_PART_LEVEL = (part) => (part === UG_KMZ_PART ? UG_SPLIT_LEVEL : part);

function ug_part_map(meta) {
	const out = {};
	let part = UG_SPLIT_LEVEL;
	meta.fields.forEach((df) => {
		if (df.fieldname === UG_KMZ_FIRST) part = UG_KMZ_PART;
		else if (df.fieldname === UG_ASSIGN_FIRST) part = null;
		if (cint(df.permlevel) === UG_SPLIT_LEVEL) out[df.fieldname] = part;
	});
	return out;
}

function ug_lock_part(df, parts) {
	const level = cint(df.permlevel);
	if (level === UG_SPLIT_LEVEL) return df.fieldname in parts ? parts[df.fieldname] : UG_SPLIT_LEVEL;
	return UG_LOCK_PARTS[level] ? level : null;
}

const UG_APPEND_ONLY = ["final_photos"];  // 2026-12-10
const UG_NOT_INPUT = ["Section Break", "Column Break", "Tab Break", "HTML", "Button", "Heading", "Fold"];

function ug_locked(frm) {
	try {
		return (JSON.parse(frm.doc.locked_sections || "[]") || []).map(cint);
	} catch (e) {
		return [];
	}
}

frappe.ui.form.on("UG Site", {
	refresh(frm) {
		frm._ug_snapshot = JSON.parse(JSON.stringify(frm.doc));
		// 2026-12-01: fields only some roles enter (same list as FIELD_GUARDS in ug_site.py)
		UG_FIELD_GUARDS.forEach(([fields, roles]) => {
			// 2026-12-28: old site (data entry) - anyone enters them; unticked -> back to read-only
			const base = (f) => (frappe.get_meta("UG Site").fields.find((df) => df.fieldname === f) || {}).read_only || 0;  // 2026-12-28: form's own setting
			fields.forEach((f) => frm.set_df_property(f, "read_only", !cint(frm.doc.old_site) && !frappe.user.has_role(roles) ? 1 : base(f)));
		});
		// the Management and Deployment Plan tabs are for the management roles, MIS and the PM
		const mgmt = frappe.user.has_role(["UG COO", "UG Management Representative", "UG Group Director", "UG Group Advisor",
			"UG CFO", "UG MIS", "UG Admin", "System Manager"]);
		["sec_coo", "sec_monitoring", "sec_advisor"].forEach((f) => frm.toggle_display(f, mgmt));
		frm.toggle_display(["sec_deployment", "sec_deployment_rows"], !frappe.user.has_role("UG Accounts") || mgmt);
		ug_deployment_buttons(frm);
		const locked = cint(frm.doc.old_site) ? [] : ug_locked(frm);  // 2026-12-28: old site - saved-permanently sections stay editable
		// only the sections locked now (read-only) or unlocked since (back to normal) are touched, so other
		// read-only rules of the form stay as they are
		const touch = new Set([...locked, ...(frm._ug_was_locked || [])]);
		const parts = ug_part_map(frappe.get_meta("UG Site"));
		frappe.get_meta("UG Site").fields.forEach((df) => {
			const part = ug_lock_part(df, parts);  // 2026-12-02: by lock part (PO / KMZ separately)
			if (UG_NOT_INPUT.includes(df.fieldtype) || part === null || !touch.has(part)) return;
			// 2026-12-10: final photos can still be added after Execution is saved permanently (ug_site.py APPEND_ONLY_TABLES)
			if (UG_APPEND_ONLY.includes(df.fieldname)) return;
			frm.set_df_property(df.fieldname, "read_only", locked.includes(part) ? 1 : df.read_only || 0);
		});
		frm._ug_was_locked = locked;
		// 2026-12-02: Frappe appends a new banner on every refresh - drop our old one first (it showed 2-3 times)
		frm.layout.message.find(".ug-lock-alert").closest(".form-message").remove();
		if (!frm.layout.message.children().length) frm.layout.message.addClass("hidden");
		if (locked.length) {
			const names = locked.map((l) => __(UG_LOCK_PARTS[l])).join(", ");
			frm.dashboard.set_headline_alert(`<span class="indicator blue ug-lock-alert">${__("Saved permanently")}: ${frappe.utils.escape_html(names)}</span>`);
			// 2026-12-02: COO or the ERP admin (UG Admin); 2026-12-02: and MIS (ug_site.UNLOCK_ROLES)
			if (frappe.user.has_role(["UG COO", "UG Admin", "UG MIS"]) || frappe.session.user === "Administrator") {
				frm.add_custom_button(__("Unlock Section"), () => {
					const d = new frappe.ui.Dialog({
						title: __("Unlock Section"),
						fields: [
							{ fieldname: "section", fieldtype: "Select", label: __("Section"), reqd: 1,
								options: locked.map((l) => ({ value: String(l), label: __(UG_LOCK_PARTS[l]) })) },
							{ fieldname: "reason", fieldtype: "Small Text", label: __("Reason"), reqd: 1 },
						],
						primary_action_label: __("Unlock"),
						primary_action(v) {
							frappe.call({ method: "underground.underground.doctype.ug_site.ug_site.unlock_section",
								args: { site: frm.doc.name, section: v.section, reason: v.reason }, freeze: true })
								.then(() => { d.hide(); frm.reload_doc(); });
						},
					});
					d.show();
				});
			}
		}
	},
	// 2026-12-03: "Save Permanently?" box removed (user's call) - every Save is a normal save; sections already
	// locked stay read-only until unlocked
});

// 2026-12-01: fields only some roles enter (ug_site.py FIELD_GUARDS); System Manager / UG Admin always may
const UG_ADMINS = ["UG Admin", "System Manager"];
const UG_FIELD_GUARDS = [
	[["airtel_booking_status", "airtel_order_id", "airtel_booking_date", "airtel_booking_ref", "airtel_bookings"], ["UG Material", "UG MIS", ...UG_ADMINS]],  // 2026-12-30: + Order ID
	[["deployment_plan"], ["UG MIS", "UG Project Manager", ...UG_ADMINS]],
	[["coo_instructions", "coo_remarks", "coo_target_date", "escalation_decision"], ["UG COO", "UG Group Director", ...UG_ADMINS]],
	[["monitoring_remarks", "pending_actions", "action_owner", "target_closure_date", "follow_up_date", "escalation_remarks"],
		["UG Management Representative", ...UG_ADMINS]],
	[["advisory_remarks"], ["UG Group Advisor", ...UG_ADMINS]],
];

// 2026-12-01: deployment plan - MIS / PM send it, the COO approves or rejects (with a reason)
const UG_DEPLOYMENT_ON = false;  // 2026-12-10: Deployment Plan and Management tabs removed (client); kept off, not deleted
function ug_deployment_buttons(frm) {
	if (frm.is_new() || !UG_DEPLOYMENT_ON) return;
	const path = "underground.underground.doctype.ug_site.ug_site.";
	const status = frm.doc.deployment_plan_status;
	const group = __("Deployment Plan");
	if ((frm.doc.deployment_plan || []).length && ["Draft", "Rejected", "", null, undefined].includes(status)
		&& frappe.user.has_role(["UG MIS", "UG Project Manager", ...UG_ADMINS])) {
		frm.add_custom_button(__("Send to COO"), () => {
			if (frm.is_dirty()) return frappe.msgprint(__("Save the site first."));
			frappe.call({ method: path + "send_deployment_plan", args: { site: frm.doc.name }, freeze: true })
				.then(() => frm.reload_doc());
		}, group);
	}
	if (status === "Pending COO" && frappe.user.has_role(["UG COO", ...UG_ADMINS])) {
		const decide = (approve, remarks) => frappe.call({ method: path + "decide_deployment_plan",
			args: { site: frm.doc.name, approve, remarks }, freeze: true }).then(() => frm.reload_doc());
		frm.add_custom_button(__("Approve Plan"), () => decide(1), group);
		frm.add_custom_button(__("Reject Plan"), () => frappe.prompt(
			{ fieldname: "remarks", fieldtype: "Small Text", label: __("Reason"), reqd: 1 },
			({ remarks }) => decide(0, remarks), __("Reject Deployment Plan"), __("Reject")), group);
	}
}

// 2026-12-02: review box - PM / Supervisor allocation, survey and deployment plan, with fix / resend buttons
frappe.ui.form.on("UG Site", {
	refresh(frm) {
		if (frm.is_new()) return;
		const d = frm.doc;
		const path = "underground.underground.doctype.ug_site.ug_site.";
		const reload = () => frm.reload_doc();
		const can_write = (lvl) => frm.perm[lvl] && frm.perm[lvl].write;
		const items = [];
		const people = (d.__onload || {}).people || {};  // 2026-12-28: names from the server (UGSite.people_names)
		const who = (field) => people[field] || d[field];  // 2026-12-28: employee name, else the ID
		const coo = people.coo || __("the COO");  // 2026-12-28: the COO by name, else "the COO"
		[["Project Manager", "pm", "project_manager"]].forEach(([kind, p, field]) => {  // 2026-12-28: Supervisor removed (user)
			const status = d[`${p}_approval_status`];
			if (!status || status === "Closed") return;
			const rejected = ["Rejected", "Rejected by COO"].includes(status);
			// 2026-12-10: Not Sent (saved with "Save only"); the COO already said yes while the PM is asked
			// 2026-12-28: names, not employee IDs (user)
			const waiting = { "With COO": __("Waiting for {0} (COO) to approve {1}", [coo, who(field)]),
				Pending: kind === "Project Manager" ? __("COO approved · waiting for {0} to accept the site", [who(field)])
					: __("Waiting for {0} to accept the site", [who(field)]),
				"Not Sent": __("Saved, not sent to the COO yet: send it when ready") }[status];
			const status_label = { Rejected: __("Rejected by {0}", [kind === "Project Manager" ? __("PM") : __(kind)]),
				"Rejected by COO": __("Rejected by COO"), "Not Sent": __("Not sent") }[status] || __(status);
			const actions = [];
			if (rejected && can_write(1)) {
				actions.push({ label: __("Assign Another {0}", [__(kind)]), primary: 1, click: () => ug_goto_field(frm, field) },
					{ label: __("Ask Again for Approval"), click: () => frappe.call({ method: path + "resend_assignment_request",
						args: { site: d.name, kind }, freeze: true }).then(reload) });
			}
			if (status === "Not Sent" && frm.perm[0] && frm.perm[0].write) {
				actions.push({ label: __("Send for COO Approval"), primary: 1,
					click: () => window.ug_assignment_action(d.name, kind, "send_request", reload) },
					{ label: __("Change {0}", [__(kind)]), click: () => ug_goto_field(frm, field) });
			}
			items.push({
				title: __("{0} allocation", [__(kind)]) + (d[field] ? ` – ${who(field)}` : ""), status: status_label,  // 2026-12-28: name
				state: rejected ? "rejected" : status === "In Progress" ? "approved" : status === "Not Sent" ? "idle" : "pending",
				text: waiting, reason: d[`${p}_approval_remarks`], on: d[`${p}_approved_on`], actions,
			});
		});
		if (d.survey_approval_status) {
			const rejected = d.survey_approval_status === "Rejected";
			items.push({
				title: __("Survey"), status: __(d.survey_approval_status),
				state: rejected ? "rejected" : d.survey_approval_status === "Approved" ? "approved" : "pending",
				// 2026-12-16: who it waits for - the PM, then the COO
				text: d.survey_approval_status === "Pending" ? __("Waiting for the PM to approve the survey")
					: d.survey_approval_status === "Pending COO" ? __("PM approved - waiting for {0} (COO)", [coo]) : "",  // 2026-12-28: COO name
				reason: d.survey_rejection_reason, by: d.survey_approved_by, on: d.survey_approved_on,
				actions: rejected && can_write(2) ? [
					{ label: __("Fix the Survey"), primary: 1, click: () => ug_goto_field(frm, "survey_length") },
					{ label: __("Resubmit for Approval"), click: () => frappe.call({ method: path + "resubmit_survey",
						args: { site: d.name }, freeze: true }).then(reload) },
				] : [],
			});
		}
		// 2026-12-10: Deployment Plan tab removed (client) - no longer shown in the review box
		if (UG_DEPLOYMENT_ON && ["Pending COO", "Approved", "Rejected"].includes(d.deployment_plan_status)) {
			const rejected = d.deployment_plan_status === "Rejected";
			const sender = frappe.user.has_role(["UG MIS", "UG Project Manager", "UG Admin", "System Manager"]);
			items.push({
				title: __("Deployment Plan"), status: __(d.deployment_plan_status),
				state: rejected ? "rejected" : d.deployment_plan_status === "Approved" ? "approved" : "pending",
				text: d.deployment_plan_status === "Pending COO" ? __("Waiting for {0} (COO)", [coo]) : "",  // 2026-12-28: COO name
				reason: d.deployment_coo_remarks, by: d.deployment_approved_by, on: d.deployment_approved_on,
				actions: rejected && sender ? [
					{ label: __("Edit the Plan"), primary: 1, click: () => ug_goto_field(frm, "deployment_plan") },
					{ label: __("Send to COO Again"), click: () => frappe.call({ method: path + "send_deployment_plan",
						args: { site: d.name }, freeze: true }).then(reload) },
				] : [],
			});
		}
		ug_review_box(frm, items);
	},
});

// 2026-12-10: user's ask - saving a site with a newly picked Project Manager asks "Send for COO approval?":
// Send for Approval -> the COO is asked (With COO); Save only -> Not Sent (the Send for COO Approval button stays on the
// site and the Assignments board). The COO saving it approves it at once (the PM is asked). Closing the box saves nothing.
frappe.ui.form.on("UG Site", {
	refresh(frm) {
		frm._ug_pm_saved = frm.doc.project_manager || null;
		frm._ug_pm_choice = false;
		// opened from the Approval Inbox / rejection popup with "Assign Another": straight to the field
		const go = frappe.ug_goto;
		if (go && go.doctype === frm.doctype && go.name === frm.doc.name) {
			frappe.ug_goto = null;
			setTimeout(() => ug_goto_field(frm, go.field), 300);
		}
	},
	validate(frm) {
		if (!frappe.validated || frm._ug_pm_choice) return;
		const pm = frm.doc.project_manager;
		if (!pm || pm === frm._ug_pm_saved) return;
		frappe.validated = false;
		ug_ask_send_pm(frm, pm);
	},
	after_save(frm) {
		frm._ug_pm_choice = false;
	},
});

function ug_ask_send_pm(frm, pm) {
	const esc = (v) => frappe.utils.escape_html(v == null ? "" : String(v));
	const is_coo = frappe.user.has_role("UG COO");
	const old = frm._ug_pm_saved;
	const waiting = old && ["With COO", "Pending", "Not Sent"].includes(frm.doc.pm_approval_status);
	const initials = (pm || "").split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0].toUpperCase()).join("");
	const step = (label, cls) => `<div class="ug-sp-step ${cls}"><span></span>${esc(label)}</div>`;
	const steps = is_coo
		? step(__("You (COO) approve"), "done") + step(__("{0} accepts", [pm]), "next")
		: step(__("Saved"), "done") + step(__("COO approves"), "next") + step(__("{0} accepts", [pm]), "");
	const dialog = new frappe.ui.Dialog({
		title: is_coo ? __("Approve and send to the PM?") : __("Send for COO approval?"),
		fields: [{ fieldtype: "HTML", fieldname: "body" }],
		primary_action_label: is_coo ? __("Approve & Send") : __("Send for Approval"),
		primary_action: () => go(0),
		secondary_action_label: __("Save only"),
		secondary_action: () => go(1),
	});
	let chosen = false;
	function go(hold) {
		if (chosen) return;
		chosen = true;
		dialog.hide();
		frm.doc.ug_hold_request = hold;
		frm._ug_pm_choice = true;
		frm.save().finally(() => {
			delete frm.doc.ug_hold_request;
			frm._ug_pm_choice = false;  // a failed save asks again next time
		});
	}
	dialog.fields_dict.body.$wrapper.html(`<div class="ug-sp">
		<div class="ug-sp-person">
			<span class="ug-sp-avatar">${esc(initials)}</span>
			<div><div class="ug-sp-name">${esc(pm)}</div>
				<div class="ug-sp-role">${esc(__("Project Manager"))} · ${esc(frm.doc.node_id || frm.doc.name || __("new site"))}</div></div>
		</div>
		<div class="ug-sp-steps">${steps}</div>
		<p class="ug-sp-text">${is_coo
			? __("As the COO your approval is given now; {0} is asked to accept the site.", [`<b>${esc(pm)}</b>`])
			: __("{0} is sent to the COO for approval. After the COO approves, {0} is asked to accept the site.", [`<b>${esc(pm)}</b>`])}</p>
		${waiting ? `<div class="ug-sp-warn">${esc(__("The earlier request for {0} is cancelled.", [old]))}</div>` : ""}
		<p class="ug-sp-muted">${esc(__("Save only: the site is saved and nothing is sent. Send it later with Send for COO Approval."))}</p>
	</div>`);
	dialog.show();
}

frappe.dom.set_style(`
.ug-sp { display: flex; flex-direction: column; gap: 14px; }
.ug-sp-person { display: flex; align-items: center; gap: 12px; padding: 12px; border: 1px solid var(--border-color);
	border-radius: 12px; background: var(--subtle-fg, var(--control-bg)); }
.ug-sp-avatar { display: grid; place-items: center; width: 40px; height: 40px; flex: none; border-radius: 50%;
	background: var(--purple-100, #efe9fd); color: var(--purple-700, #5a3fb5); font-weight: 700; }
.ug-sp-name { font-weight: 600; font-size: var(--text-lg, 15px); }
.ug-sp-role { color: var(--text-muted); font-size: var(--text-sm, 12px); }
.ug-sp-steps { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.ug-sp-step { display: inline-flex; align-items: center; gap: 6px; padding: 4px 10px; border-radius: 999px;
	background: var(--control-bg, #f4f5f6); color: var(--text-muted); font-size: var(--text-sm, 12px); font-weight: 500; }
.ug-sp-step span { width: 8px; height: 8px; border-radius: 50%; background: var(--gray-400, #c0c6cc); }
.ug-sp-step + .ug-sp-step::before { content: "→"; margin: 0 4px 0 -2px; color: var(--gray-400, #c0c6cc); order: -1; }
.ug-sp-step.done { color: var(--green-700, #1c7a4c); background: var(--green-50, #effaf4); }
.ug-sp-step.done span { background: var(--green-500, #30a66d); }
.ug-sp-step.next { color: var(--orange-700, #b25b00); background: var(--orange-50, #fff7ed); }
.ug-sp-step.next span { background: var(--orange-500, #f59e0b); }
.ug-sp-text { margin: 0; line-height: 1.5; }
.ug-sp-warn { padding: 8px 12px; border-radius: 8px; background: var(--orange-50, #fff7ed); color: var(--orange-700, #b25b00);
	font-size: var(--text-sm, 12px); }
.ug-sp-muted { margin: 0; color: var(--text-muted); font-size: var(--text-sm, 12px); }
`);

// 2026-12-12: ROW table (ROW Application removed) - a permission letter ticks Permission Received, a demand note fills
// its received date (today) when empty; the server does the same on save
// 2026-12-15: ROW flow - a permission letter sets Permission Status Received (and its date), an application PDF sets
// Application Status Applied; the server checks the rest on save (underground.row.apply_row_rules)
frappe.ui.form.on("UG Site ROW Authority", {
	permission_letter(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (row.permission_letter && row.permission_status === "Pending") frappe.model.set_value(cdt, cdn, "permission_status", "Received");
		if (row.permission_letter && !row.permission_date && !cint(frm.doc.old_site))  // 2026-12-26: old site - real date by hand
			frappe.model.set_value(cdt, cdn, "permission_date", frappe.datetime.get_today());
		frappe.model.set_value(cdt, cdn, "permission_received", row.permission_status === "Received" ? 1 : 0);
	},
	application_pdf(frm, cdt, cdn) {  // 2026-12-15
		const row = locals[cdt][cdn];
		if (row.application_pdf && row.application_status === "Not Applied") frappe.model.set_value(cdt, cdn, "application_status", "Applied");
		if (row.application_pdf && !row.application_date && !cint(frm.doc.old_site))  // 2026-12-26: old site - real date by hand
			frappe.model.set_value(cdt, cdn, "application_date", frappe.datetime.get_today());
	},
	demand_note_pdf(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (row.demand_note_pdf && !row.demand_note_received_date && !cint(frm.doc.old_site)) {  // 2026-12-26: old site - by hand
			frappe.model.set_value(cdt, cdn, "demand_note_received_date", frappe.datetime.get_today());
		}
	},
	// 2026-12-16: an authority row's rate is the site's one Rate / m now (UG Site -> ROW Length, Rate and Amount):
	// the first authority type's rate fills it when it is empty
	authority_type(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (!row.authority_type || flt(frm.doc.row_rate_per_m)) return;
		frappe.db.get_value("ROW Authority Type", row.authority_type, "rate_per_m").then(({ message }) =>
			frm.set_value("row_rate_per_m", flt((message || {}).rate_per_m)));
	},
});

// 2026-12-16: user - one ROW Length x Rate / m for all the site's authorities = ROW Amount (Total Projected ROW Cost), live
frappe.ui.form.on("UG Site", {
	row_length_m: (frm) => ug_row_total(frm),
	row_rate_per_m: (frm) => ug_row_total(frm),
});
function ug_row_total(frm) {  // 2026-12-16: was the sum of the authority rows' Amount
	frm.set_value("row_projected_cost", flt(frm.doc.row_length_m) * flt(frm.doc.row_rate_per_m));
}

// 2026-12-15: ROW tab -> ROW Budget & Payments: the site's ROW Budget, payment requests and budget extensions with
// their status (click opens one), and New buttons for the ROW Manager - so the whole ROW flow is seen in the ROW tab
frappe.ui.form.on("UG Site", {
	refresh(frm) {
		const field = frm.get_field("row_money_html");
		if (!field || frm.is_new() || frm.doc.row_required !== "Yes") return;
		frappe.xcall("underground.row_money.site_records", { site: frm.doc.name }).then((r) => ug_row_money_html(frm, field, r));
	},
});

function ug_row_money_html(frm, field, r) {
	const m = (v) => format_currency(v, "INR", 0);
	const colour = { Draft: "gray", "Pending COO": "orange", "Pending CFO": "orange", Approved: "green",
		"Needs Correction": "yellow", Rejected: "red" };
	const pill = (s) => `<span class="indicator-pill ${colour[s] || "gray"}">${__(s)}</span>`;
	// 2026-12-17: user - "fix this": the old table squeezed the amounts into wrapping columns. Now each record is a small card:
	// number + status, then labelled values (label above, value below) that never wrap; long text (reason) takes the rest
	const kv = (label, value, cls = "") => value === "" ? "" :
		`<div class="ug-rowm-kv ${cls}"><span>${label}</span><b>${value}</b></div>`;  // 2026-12-17: one labelled value
	const table = (title, doctype, rows, cols) => `
		<div class="ug-rowm-block"><div class="ug-rowm-title">${title}</div>
		${rows.length ? rows.map((row) => `
			<div class="ug-rowm-row" data-doctype="${doctype}" data-name="${frappe.utils.escape_html(row.name)}">
				<div class="ug-rowm-name">${frappe.utils.escape_html(row.name)}</div>${cols(row).join("")}</div>`).join("")
		: `<div class="text-muted small">${__("None yet")}</div>`}</div>`;
	const $w = $(field.wrapper).html(`
		${table(__("ROW Budget"), "UG ROW Budget", r.budgets, (b) => [pill(b.status), kv(__("Projected"), m(b.projected_cost)),
			kv(__("Approved"), flt(b.approved_budget) ? m(b.approved_budget) : "", "ug-rowm-good"),
			kv(__("Approved On"), b.approved_on ? frappe.datetime.str_to_user(b.approved_on) : "")])}  // 2026-12-19: date and time
		${table(__("Payment Requests"), "UG ROW Payment Request", r.requests, (q) => [pill(q.status),
			kv(__("Purpose"), frappe.utils.escape_html(q.purpose || ""), "ug-rowm-wide"), kv(__("Amount"), m(q.amount)),
			kv(__("Paid"), q.payment_status === "Paid" ? m(q.released_amount) : "", "ug-rowm-good")])}
		${table(__("Budget Extensions"), "UG ROW Budget Extension", r.extensions, (x) => [pill(x.status),
			kv(__("Extra Budget"), `+ ${m(x.additional_budget)}`), kv(__("Reason"), frappe.utils.escape_html((x.reason || "").slice(0, 80)), "ug-rowm-wide")])}
		<div class="ug-rowm-actions"></div>`);
	$w.find(".ug-rowm-row[data-name]").on("click", function () {  // 2026-12-17: cards, not table rows
		frappe.set_route("Form", $(this).data("doctype"), $(this).data("name"));  // 2026-12-15: open the record
	});
	if (!r.can_manage) return;
	const $a = $w.find(".ug-rowm-actions");
	// 2026-12-17: user - "buttons bhi fix karo": brand outline buttons with a + icon (were small plain grey ones)
	const btn = (label, fn) => $(`<button class="btn btn-sm ug-rowm-btn">${frappe.utils.icon("add", "sm")}<span>${label}</span></button>`)
		.on("click", fn).appendTo($a);
	// 2026-12-15: the budget is made here - Rate / m on each ROW row, then this button builds the ROW Budget and sends it
	const status = (r.budgets[0] || {}).status;
	if (!status || ["Draft", "Needs Correction", "Rejected"].includes(status)) {
		btn(status && status !== "Draft" ? __("Resend ROW Budget for Approval") : __("Send ROW Budget for Approval"), () => {  // 2026-12-19: Resend when rejected / sent back
			const send = () => frappe.call({ method: "underground.row_money.send_site_budget", args: { site: frm.doc.name },
				freeze: true }).then(() => frm.reload_doc());  // 2026-12-15: ROW rows -> budget -> COO
			frappe.confirm(__("Send the ROW budget of {0} (Total Projected ROW Cost) to the COO?", [m(frm.doc.row_projected_cost)]),
				() => (frm.is_dirty() ? frm.save().then(send) : send()));  // 2026-12-15: unsaved rates are saved first
		}).addClass("btn-primary");
	}
	if (flt(frm.doc.row_approved_budget) && flt(frm.doc.row_projected_cost) > flt(frm.doc.row_approved_budget)) {
		// 2026-12-15: the ROW rows now cost more than the approved budget - say so (an extension is needed)
		$a.before(`<div class="text-danger small" style="margin-bottom: var(--margin-xs)">${__(
			"Total Projected ROW Cost {0} is more than the approved budget {1} - raise a Budget Extension.",
			[m(frm.doc.row_projected_cost), m(frm.doc.row_approved_budget)])}</div>`);
	}
	if (flt(frm.doc.row_approved_budget)) {  // 2026-12-15: requests / extensions need an approved budget
		btn(__("New Payment Request"), () => frappe.new_doc("UG ROW Payment Request", { ug_site: frm.doc.name }));
		btn(__("New Budget Extension"), () => frappe.new_doc("UG ROW Budget Extension", { ug_site: frm.doc.name }));
	}
}
frappe.dom.set_style(`
/* 2026-12-15: ROW Budget & Payments list in the ROW tab */
.ug-rowm-block { margin-bottom: var(--margin-md); }
.ug-rowm-title { font-weight: 600; margin-bottom: var(--margin-sm); color: var(--ug-heading, var(--heading-color)); }
/* 2026-12-17: one record = one card: number, status, labelled values side by side; the card edge turns brand on hover */
.ug-rowm-row { display: flex; align-items: center; flex-wrap: wrap; gap: var(--margin-sm) var(--margin-lg); cursor: pointer;
	padding: var(--padding-sm) var(--padding-md); margin-bottom: var(--margin-xs); background: var(--card-bg);
	border: 1px solid var(--border-color); border-radius: var(--border-radius-md); transition: border-color .12s, box-shadow .12s; }
.ug-rowm-row:hover { border-color: var(--ug-brand, var(--primary)); box-shadow: var(--shadow-sm); }
.ug-rowm-name { font-weight: 600; color: var(--ug-heading, var(--heading-color)); white-space: nowrap; }
.ug-rowm-kv { display: flex; flex-direction: column; white-space: nowrap; line-height: 1.3; }
.ug-rowm-kv span { font-size: var(--text-xs); color: var(--text-muted); text-transform: uppercase; letter-spacing: .04em; }
.ug-rowm-kv b { font-weight: 600; color: var(--text-color); }
.ug-rowm-kv.ug-rowm-good b { color: var(--ug-green, var(--green-600)); }  /* 2026-12-17: approved / paid money in green */
.ug-rowm-kv.ug-rowm-wide { white-space: normal; flex: 1 1 140px; min-width: 0; }  /* 2026-12-17: text takes the rest, may wrap */
.ug-rowm-kv.ug-rowm-wide b { font-weight: 500; }
.ug-rowm-actions { display: flex; flex-direction: row; flex-wrap: wrap; gap: var(--margin-sm); margin-top: var(--margin-sm); padding-bottom: var(--padding-sm); }  /* 2026-12-17: space above and below the buttons */
/* 2026-12-17: action buttons - soft brand fill, brand edge and text; solid brand on hover; the main one (Send) solid */
.ug-rowm-actions .ug-rowm-btn { display: inline-flex; align-items: center; gap: var(--margin-xs); font-weight: 600;
	color: var(--ug-brand, var(--primary)); background: var(--ug-brand-soft, var(--subtle-accent)); border: 1px solid var(--ug-brand, var(--primary));
	border-radius: var(--border-radius-md); padding: var(--padding-xs) var(--padding-md); box-shadow: none; transition: background .12s, color .12s; }
.ug-rowm-actions .ug-rowm-btn .icon { stroke: currentColor; }
.ug-rowm-actions .ug-rowm-btn:hover, .ug-rowm-actions .ug-rowm-btn.btn-primary { background: var(--ug-brand, var(--primary)); color: var(--ug-card-bg, var(--card-bg)); }  /* 2026-12-17: text in the card colour (no colour in code) */
`);
