// Last edited: 2026-12-11  (Submit Application button after Save; 2026-12-02)
// Copyright (c) 2026, huda and contributors

frappe.ui.form.on("ROW Application", {
	setup(frm) {
		frm.set_query("ug_site", () => ({ filters: { is_mobilization: 0, final_ug_status: "Active" } }));
	},

	refresh(frm) {
		if (frm.doc.sla_breached) frm.dashboard.add_indicator(__("ROW SLA breached"), "red");
		if (["Expiring", "Expired"].includes(frm.doc.bg_status))
			frm.dashboard.add_indicator(__("BG {0}", [frm.doc.bg_status]), "orange");
		render_row_progress(frm);
		// 2026-12-11: user's ask - Save, then Submit: once saved, a draft application is submitted with this button
		if (!frm.is_new() && !frm.is_dirty() && ["Draft", "", null, undefined].includes(frm.doc.application_status)
			&& frm.perm[0] && frm.perm[0].write) {
			frm.add_custom_button(__("Submit Application"), () =>
				frappe.confirm(__("Submit this application to {0}?", [frappe.utils.escape_html(frm.doc.row_authority || __("the authority"))]), () =>
					frappe.call({ method: "underground.underground.doctype.row_application.row_application.submit_application",
						args: { name: frm.doc.name }, freeze: true })
						.then(() => { frappe.show_alert({ message: __("Application submitted"), indicator: "green" }); frm.reload_doc(); })),
			).addClass("btn-primary");
		}
	},

	permission_status(frm) {
		if (frm.doc.permission_status === "Received" && !frm.doc.permission_date)
			frm.set_value("permission_date", frappe.datetime.get_today());
		if (frm.doc.permission_status === "Reapplied" && !frm.doc.reapplied_date)
			frm.set_value("reapplied_date", frappe.datetime.get_today());
	},

	application_pdf(frm) {
		// 2026-11-27: PDF removed from a new form -> its portal details cleared (a saved form: on the server)
		if (!frm.doc.application_pdf && frm.is_new()) {
			frappe.call("underground.cleanup.row_portal_field_list").then(({ message: fields }) => {
				const values = {};
				(fields || []).forEach((f) => frm.fields_dict[f] && (values[f] = null));
				frm.set_value(values);
			});
			return;
		}
		// A saved application reads the PDF on the server, in the save the Attach field triggers.
		if (!frm.is_new() || !/\.pdf$/i.test(frm.doc.application_pdf || "")) return;
		frappe.call({
			method: "underground.underground.doctype.row_application.row_application.read_row_pdf",
			args: { file_url: frm.doc.application_pdf, site: frm.doc.ug_site },
			freeze: true,
			freeze_message: __("Reading the portal application..."),
		}).then(({ message: r }) => {
			if (!r || !Object.keys(r.values || {}).length) {
				frappe.show_alert({ message: __("Could not read the portal details from this PDF."), indicator: "orange" });
				return;
			}
			const notes = r.notes || [];
			const values = { ...r.values };
			if (frm.doc.row_length_km) delete values.row_length_km;
			if (frm.doc.authority_type && values.authority_type && values.authority_type !== frm.doc.authority_type) {
				delete values.row_authority;
				notes.push(__("The portal authority is {0} but this application is for {1}: Authority not changed.",
					[values.authority_type, frm.doc.authority_type]));
			}
			values.portal_check = notes.join("\n") || null;
			["row_authority", "authority_type"].forEach((f) => frm.doc[f] && delete values[f]);
			frm.set_value(values).then(() => {
				if (notes.length) {
					frappe.msgprint({ title: __("Check the portal application"), indicator: "orange", message: notes.join("<br>") });
				} else {
					frappe.show_alert({ message: __("Portal application read."), indicator: "green" });
				}
			});
		});
	},

	initial_fee_paid_date(frm) {
		if (frm.doc.initial_fee_paid_date && ["", null, undefined, "Draft"].includes(frm.doc.application_status)) {
			frm.set_value("application_status", "Submitted");
		}
	},

	application_status(frm) {
		if (frm.doc.application_status !== "Draft" && !frm.doc.application_date)
			frm.set_value("application_date", frappe.datetime.get_today());
	},
});

// Progress bar at the top of the form: the ROW steps with their dates, and the key numbers.
function render_row_progress(frm) {
	if (frm.is_new()) return;
	const d = frm.doc;
	const esc = frappe.utils.escape_html;
	const date = (v) => (v ? frappe.datetime.str_to_user(v) : "");
	const money = (v) => format_currency(v || 0, "INR", 0);
	const rejected = d.row_stage === "Rejected";
	const steps = [
		[__("Applied"), d.application_date, ["Applied", "Demand Note Received", "DN Paid", "Permission Received", "Rejected"]],
		[__("Demand Note"), d.demand_note_date,
			["Demand Note Received", "DN Paid", "Permission Received"].concat(rejected && d.demand_note_date ? ["Rejected"] : [])],
		// 2026-11-24: "Fee Paid" step renamed "DN Paid"
		[__("DN Paid"), d.payment_date || d.balance_fee_paid_date,
			["DN Paid", "Permission Received"].concat(rejected && (d.payment_date || d.balance_fee_paid_date) ? ["Rejected"] : [])],
		[rejected ? __("Rejected") : __("Permission"), rejected ? d.rejection_date : d.permission_date,
			["Permission Received", "Rejected"]],
		[__("Work Done"), d.work_completed_date, d.work_completed_date ? [d.row_stage] : []],
		[__("Restored"), d.restoration_date, d.restoration_status === "Done" ? [d.row_stage] : []],
	];
	if (d.restoration_status === "Not Required") steps.pop();
	let current = steps.findIndex(([, , done]) => !done.includes(d.row_stage));
	if (current < 0) current = steps.length;
	const late = d.sla_breached && !["Permission Received", "Rejected"].includes(d.row_stage);
	const html = steps.map(([label, when, done], i) => {
		const state = done.includes(d.row_stage) ? (rejected && i === 3 ? "bad" : "done") : i === current ? (late ? "bad" : "now") : "todo";
		const color = { done: "var(--green-500)", now: "var(--blue-500)", bad: "var(--red-500)", todo: "var(--gray-300)" }[state];
		return `<div style="flex:1;min-width:90px">
			<div style="height:6px;border-radius:3px;background:${color}"></div>
			<div style="font-size:12px;font-weight:${state === "todo" ? 400 : 600};margin-top:5px;color:${state === "todo" ? "var(--text-muted)" : "var(--text-color)"}">${esc(label)}</div>
			<div style="font-size:11px;color:var(--text-muted)">${esc(date(when))}</div></div>`;
	}).join("");
	const facts = [
		[__("Ageing"), `${cint(d.row_ageing)} / ${cint(d.expected_days) || 40} ${__("days")}`, late ? "red" : ""],
		[__("Duct / ROW"), d.duct_length_m ? `${format_number(d.duct_length_m, null, 0)} m` : (d.row_length_km ? `${d.row_length_km} km` : "-"), ""],
		[__("Work to Finish By"), date(d.work_due_date) || "-",
			d.work_due_date && !d.work_completed_date && d.work_due_date < frappe.datetime.get_today() ? "red" : ""],
		[__("Restoration"), __(d.restoration_status || "-"), d.restoration_status === "Pending" ? "orange" : ""],
		[__("ROW Cost"), money(d.row_cost), ""],
		[__("SD Outstanding"), money(d.sd_outstanding), d.sd_outstanding ? "orange" : ""],
	].map(([label, value, color]) => `<div style="min-width:120px">
		<div style="font-size:11px;color:var(--text-muted)">${esc(label)}</div>
		<div style="font-weight:600;${color ? `color:var(--${color}-600)` : ""}">${esc(String(value))}</div></div>`).join("");
	frm.dashboard.add_section(`
		<div style="display:flex;gap:8px;flex-wrap:wrap">${html}</div>
		<div style="display:flex;gap:24px;flex-wrap:wrap;margin-top:14px">${facts}</div>`, __("ROW Progress"));
	frm.dashboard.show();
}

// 2026-12-02: review box - the authority's decision; a rejected application shows why, and reapplies on the same record
frappe.ui.form.on("ROW Application", {
	refresh(frm) {
		const d = frm.doc;
		if (frm.is_new() || !["Received", "Rejected", "Reapplied"].includes(d.permission_status)) return ug_review_box(frm, []);
		const rejected = d.permission_status === "Rejected";
		ug_review_box(frm, [{
			title: __("Permission from {0}", [d.row_authority || d.authority_type || __("the authority")]),
			status: __(d.permission_status),
			state: rejected ? "rejected" : d.permission_status === "Received" ? "approved" : "pending",
			text: d.permission_status === "Reapplied" ? __("Reapplied (attempt {0}) - waiting for the authority", [d.attempt_no || 2]) : "",
			reason: d.rejection_reason, on: rejected ? d.rejection_date : d.permission_date,
			actions: rejected && frm.perm[0] && frm.perm[0].write ? [
				{ label: __("Reapply"), primary: 1, click: () => {
					frm.set_value({ permission_status: "Reapplied", reapplied_date: frappe.datetime.get_today() });
					ug_goto_field(frm, "application_date");
					frappe.show_alert({ message: __("Update the application details and Save."), indicator: "blue" });
				} },
			] : [],
		}]);
	},
});
