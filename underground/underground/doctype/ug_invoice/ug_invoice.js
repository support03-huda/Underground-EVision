// Last edited: 2026-12-21  (tax invoice attached -> saved and read on the server, form reloads with IRN / Ack; IRN, Ack No and Ack Date read from the tax invoice when it is attached in Documents; 2026-12-15: Submit button only for the invoice approver; 2026-12-11: Enter IRN by hand; Generate e-Invoice only when India Compliance e-Invoice is on; only submitted certificates in the ATC Certificate list; 2026-12-02: 2026-12-02: Generate e-Invoice through India Compliance)
// Copyright (c) 2026, huda and contributors

const INV_METHOD = "underground.underground.doctype.ug_invoice.ug_invoice";
const INV_APPROVER = ["UG CFO", "UG Admin", "System Manager"];

frappe.ui.form.on("UG Invoice", {
	setup(frm) {
		// a certificate can be billed again for its stages not billed yet (e.g. reconciliation / SD-BG later)
		frm.set_query("billing_certificate", () => ({ filters: { docstatus: 1 } }));  // 2026-12-11: submitted only
	},

	onload(frm) {
		if (frm.is_new() && frm.doc.billing_certificate && !(frm.doc.items || []).length) load_options(frm);
		frm.set_query("ug_site", () => ({ filters: frm.doc.invoice_kind === "Mobilization" ? {} : { job_id: ["is", "set"] } }));
	},

	// 2026-11-28: no lines yet (the picker was closed) -> open the picker again instead of "Missing Fields: Items"
	validate(frm) {
		if (frm.doc.docstatus || (frm.doc.items || []).length) return;
		const kind = frm.doc.invoice_kind || "Stage Bill";
		if (kind === "Stage Bill" && frm.doc.billing_certificate) load_options(frm);
		else if (kind !== "Stage Bill" && frm.doc.ug_site) load_kind_options(frm);
		else return;
		frappe.validated = false;
		frappe.show_alert({ message: __("Pick the stages and PO lines, click Use, then Save."), indicator: "orange" }, 6);
	},

	refresh(frm) {
		// 2026-12-02: IRN through India Compliance (its Sales Invoice); IRN / Ack / QR come back here
		// 2026-12-11: only when e-Invoice is on in GST Settings (paid API); otherwise "Enter IRN" by hand
		if (frm.doc.docstatus === 1 && !frm.doc.irn && frm.doc.erp_sales_invoice && cint((frm.doc.__onload || {}).ic_einvoice)) {
			frm.add_custom_button(__("Generate e-Invoice"), () => frappe.call({ method: "underground.erp.e_invoice",
				args: { invoice: frm.doc.name }, freeze: true, freeze_message: __("Getting the IRN...") })
				.then(() => frm.reload_doc()));
		}
		// 2026-12-11: IRN made on the IRP portal (upload the e-Invoice JSON there), entered here by hand
		if (frm.doc.docstatus === 1 && !frm.doc.irn) {
			frm.add_custom_button(__("Enter IRN"), () => ug_enter_irn(frm)).addClass("btn-primary");
		}
		const d = frm.doc;
		const call = (method, args) => frappe.call({ method: `${INV_METHOD}.${method}`, args: { name: d.name, ...args }, freeze: true })
			.then(() => frm.reload_doc());
		if (d.docstatus === 0) {
			// 2026-12-15: Billing has the submit right for the after-issue work only - no Submit button unless approver
			if (!frm.is_dirty() && !frm.is_new() && !ug_can("roles_invoice_approver")) frm.page.clear_primary_action();
			const kind = d.invoice_kind || "Stage Bill";
			if (kind === "Stage Bill" && d.billing_certificate) frm.add_custom_button(__("Select Stages & PO Lines"), () => load_options(frm)).addClass("btn-default");
			// 2026-11-28 B4/B6: Mobilization (100%, no ATC) and Rate Difference bills pick their own lines
			if (kind !== "Stage Bill" && d.ug_site) frm.add_custom_button(__("Select Lines"), () => load_kind_options(frm)).addClass("btn-default");
			// 2026-11-24: no approval step: Send for Approval / Approve / Return buttons removed; the
			// standard Submit issues the invoice (invoice no + today's date, posts the ERPNext Sales Invoice)
		}
		if (d.docstatus === 1) {
			frm.add_custom_button(__("Excel (Client Format)"), () => window.open(
				`/api/method/${INV_METHOD}.download_excel?name=${encodeURIComponent(d.name)}`), __("Download"));
			// 2026-11-21: e-invoice JSON for Tally / IRP, from the ERP's own figures
			frm.add_custom_button(__("e-Invoice JSON (for IRN)"), () => window.open(
				`/api/method/${INV_METHOD}.einvoice_json?name=${encodeURIComponent(d.name)}`), __("Download"));
			// 2026-11-23: always offered: a pack not made yet is made first (invoice + certificate + PO + reco approval)
			frm.add_custom_button(__("Portal Pack (PDF)"), () => {
				if (d.document_pack) return window.open(d.document_pack);
				frappe.call({ method: `${INV_METHOD}.compile_documents`, args: { name: d.name }, freeze: true,
					freeze_message: __("Merging invoice, certificate, PO and approvals...") }).then(({ message }) => {
					if (message.missing.length) frappe.show_alert({ message: `${__("Could not add")}: ${message.missing.join(", ")}`, indicator: "orange" }, 10);
					window.open(message.file_url);
					frm.reload_doc();
				});
			}, __("Download"));
			frm.add_custom_button(__("Compile Documents (one PDF)"), () =>
				frappe.call({ method: `${INV_METHOD}.compile_documents`, args: { name: d.name }, freeze: true,
					freeze_message: __("Merging invoice, certificate, PO and approvals...") }).then(({ message }) => {
					frappe.msgprint({ title: __("Document Pack"), indicator: message.missing.length ? "orange" : "green",
						message: `${__("Included")}: ${message.included.join(", ")}`
							+ (message.missing.length ? `<br>${__("Could not add")}: ${message.missing.join(", ")}` : "")
							+ `<br><a href="${message.file_url}" target="_blank">${__("Open the PDF")}</a>` });
					frm.reload_doc();
				}), __("Process"));
			if (d.portal_status !== "Submitted" && d.portal_status !== "Accepted") {
				frm.add_custom_button(__("Submitted on Portal"), () => {
					frm.set_value("portal_status", "Submitted");
					frm.scroll_to_field("portal_ref_no");
				}, __("Process"));
			}
			if (d.portal_status === "Submitted") {
				frm.add_custom_button(__("Accepted by Airtel"), () => {
					frm.set_value("portal_status", "Accepted");
					frm.save("Update");
				}, __("Process"));
				frm.add_custom_button(__("Rejected by Airtel"), () => {
					frm.set_value("portal_status", "Rejected");
					frm.scroll_to_field("rejection_reason");
				}, __("Process"));
			}
			if (d.outstanding_amount > 0) {
				frm.add_custom_button(__("Payment Receipt"), () => frappe.model.with_doctype("UG Payment Receipt", () => {
					const receipt = frappe.model.get_new_doc("UG Payment Receipt");
					Object.assign(frappe.model.add_child(receipt, "allocations"), {
						invoice: d.name, invoice_no: d.invoice_no, job_id: d.job_id, ug_site: d.ug_site,
						outstanding: d.outstanding_amount, amount: flt(d.outstanding_amount) - flt(d.retention_balance) });
					frappe.set_route("Form", "UG Payment Receipt", receipt.name);
				}), __("Create"));
			}
		}
		if (d.ug_site) frm.add_custom_button(__("Job (UG Site)"), () => frappe.set_route("Form", "UG Site", d.ug_site), __("View"));
	},

	billing_certificate(frm) {
		frm.clear_table("milestones");
		frm.clear_table("items");
		frm.refresh_fields();
		if (frm.doc.billing_certificate && (frm.doc.invoice_kind || "Stage Bill") === "Stage Bill") load_options(frm);
	},

	// 2026-11-28 B4/B6: bill kind changes what the invoice is built from
	invoice_kind(frm) {
		frm.clear_table("milestones");
		frm.clear_table("items");
		if (frm.doc.invoice_kind === "Mobilization") frm.set_value("billing_certificate", null);
		frm.refresh_fields();
		if (frm.doc.invoice_kind !== "Stage Bill" && frm.doc.ug_site) load_kind_options(frm);
	},

	ug_site(frm) {
		if ((frm.doc.invoice_kind || "Stage Bill") !== "Stage Bill" && frm.doc.ug_site && !(frm.doc.items || []).length) load_kind_options(frm);
	},
});

frappe.ui.form.on("UG Invoice Item", {
	qty: (frm, cdt, cdn) => set_amount(frm, locals[cdt][cdn]),
	rate: (frm, cdt, cdn) => set_amount(frm, locals[cdt][cdn]),
});

function bill_percent(frm) {
	return (frm.doc.milestones || []).reduce((s, m) => s + flt(m.percent), 0);
}

function set_amount(frm, row) {
	row.amount = flt(flt(row.qty) * flt(row.rate) * bill_percent(frm) / 100, 2);
	frm.refresh_field("items");
}

// Job ID → its POs (latest revision first) → stages of the certificate and the PO lines to bill.
function load_options(frm) {
	// 2026-11-21: one picker at a time (the form's load and the certificate field both asked for it, so a
	// second identical popup stayed behind and "Use" looked like it did nothing)
	if (frm._inv_picking || !frm.doc.billing_certificate) return;
	frm._inv_picking = true;
	frappe.call({ method: `${INV_METHOD}.get_billing_options`,
		args: { certificate: frm.doc.billing_certificate, invoice: frm.is_new() ? null : frm.doc.name } })
		.then(({ message: o }) => pick(frm, o))
		.catch(() => (frm._inv_picking = false));
}

function pick(frm, o) {
	const esc = frappe.utils.escape_html;
	const money = (v) => format_currency(v || 0, "INR");
	const pos = (o.pos || []).sort((a, b) => (b.rev_no || 0) - (a.rev_no || 0));
	const stages = o.stages || [];
	const html = `
		<div class="mb-2"><b>${__("Job ID")}:</b> ${esc(o.job_id || "-")} &nbsp; <b>${__("Project ID")}:</b> ${esc(o.ug_site)}
			&nbsp; <b>${__("Node")}:</b> ${esc(o.node_id || "")}</div>
		<div class="mb-3 ${o.po_check === "Mismatch" ? "text-danger" : "text-muted"}">${__("PO on the {0} certificate", [o.certificate_type])}:
			<b>${esc(o.po_on_certificate || "-")}</b> — ${esc(__(o.po_check || ""))}</div>
		<h6>${__("Billing stages of the {0}", [o.certificate_type])}</h6>
		<table class="table table-bordered table-sm" style="font-size:12px"><thead><tr><th></th><th>${__("Stage")}</th>
			<th class="text-right">%</th><th>${__("Status")}</th></tr></thead><tbody>
			${stages.map((s, i) => `<tr style="${s.eligible ? "" : "opacity:.55"}"><td><input type="checkbox" class="inv-stage" data-i="${i}"
				${s.eligible ? "checked" : "disabled"}></td><td>${esc(s.milestone)}${s.is_retention ? ` <span class="text-muted">(${__("retention, paid after {0} year(s)", [s.retention_years || 1])})</span>` : ""}</td>
				<td class="text-right">${s.percent}</td><td>${s.eligible ? __("Billable") : esc(s.reason || "")}</td></tr>`).join("")}
		</tbody></table>
		<h6>${__("Lines of every PO of this Job ID (original, revised, LA extension)")}</h6>
		<div class="inv-lines"></div>`;
	// one list of lines across the job's POs, latest revision first
	const all = [];
	pos.forEach((p) => p.lines.forEach((l) => all.push({ ...l, po_label: `${p.po_no || p.airtel_po || __("PO")} ${__("Rev")} ${p.rev_no || 0}`
		+ `${p.po_type ? ` (${p.po_type})` : ""}` })));
	const default_stages = stages.filter((s) => s.eligible).map((s) => s.milestone);  // 2026-11-28 B5
	const dialog = new frappe.ui.Dialog({
		title: __("Invoice for {0} ({1})", [o.job_id || o.ug_site, o.certificate_type]), size: "extra-large",
		fields: [{ fieldname: "html", fieldtype: "HTML" }],
		primary_action_label: __("Use"),
		primary_action() {
			const picked_stages = dialog.$wrapper.find("input.inv-stage:checked").map((_i, el) => stages[$(el).data("i")]).get();
			const lines = dialog.$wrapper.find("input.inv-line:checked").map((_i, el) => all[$(el).data("i")]).get();
			if (!picked_stages.length || !lines.length) {
				frappe.msgprint(__("Tick at least one stage and one PO line."));
				return;
			}
			try {
				apply(frm, o, picked_stages, lines);
			} catch (e) {
				console.error(e);
				frappe.msgprint({ title: __("Could not add the lines"), indicator: "red", message: String(e) });
				return;
			}
			dialog.hide();
			frappe.show_alert({ message: __("{0} stage(s) and {1} line(s) added: {2}% of the PO lines. Save the invoice.",
				[picked_stages.length, lines.length, picked_stages.reduce((s, x) => s + flt(x.percent), 0)]), indicator: "green" }, 7);
		},
	});
	dialog.onhide = () => (frm._inv_picking = false);
	dialog.fields_dict.html.$wrapper.html(html);
	let last = null;
	dialog.$wrapper.find(".inv-lines").html(`<table class="table table-bordered table-sm" style="font-size:12px">
		<thead><tr><th></th><th>${__("Line")}</th><th>${__("Item")}</th><th>${__("Description")}</th><th class="text-right">${__("Qty")}</th>
		<th>${__("UOM")}</th><th class="text-right">${__("Rate")}</th><th class="text-right">${__("PO Amount")}</th>
		<th class="text-right">${__("Billed")}</th><th class="text-right">${__("Balance")}</th></tr></thead><tbody>
		${all.map((l, i) => {
			const head = l.po_label !== last ? `<tr><td colspan="10" style="background:var(--subtle-fg)"><b>${esc(l.po_label)}</b></td></tr>` : "";
			last = l.po_label;
			// 2026-11-28 B5: stages are billed per PO line - a line that already had a ticked stage starts unticked
			const had = (l.billed_stages || []).filter((m) => default_stages.includes(m));
			const tick = !l.superseded && l.balance > 0 && !had.length;
			return head + `<tr style="${l.superseded || l.balance <= 0 ? "opacity:.5" : ""}">
				<td><input type="checkbox" class="inv-line" data-i="${i}" ${tick ? "checked" : ""} ${l.balance <= 0 ? "disabled" : ""}></td>
				<td>${esc(l.line_item || "")}</td><td>${esc(l.item_code || "")}${l.superseded ? `<div class="text-muted">${__("replaced by a later PO")}</div>` : ""}
					${(l.billed_stages || []).length ? `<div class="text-muted">${__("Billed")}: ${esc(l.billed_stages.join(", "))}</div>` : ""}</td>
				<td style="max-width:360px">${esc(l.description || "")}</td><td class="text-right">${format_number(l.qty)}</td><td>${esc(l.uom || "")}</td>
				<td class="text-right">${money(l.rate)}</td><td class="text-right">${money(l.amount)}</td>
				<td class="text-right">${money(l.billed)}</td><td class="text-right"><b>${money(l.balance)}</b></td></tr>`;
		}).join("")}</tbody></table>
		<div class="text-muted small">${__("Qty is set from the ATC length (civil {0} m, optical {1} m) and can still be changed on the invoice.",
			[format_number(o.cert_civil_length || 0), format_number(o.cert_optical_length || 0)])}</div>`);
	dialog.show();
}

function apply(frm, o, stages, lines) {
	frm.clear_table("milestones");
	stages.forEach((s) => frm.add_child("milestones", { milestone: s.milestone, percent: s.percent, is_retention: s.is_retention,
		retention_years: s.retention_years, condition: s.condition }));
	frm.clear_table("items");
	const label = frm.doc.site_label || o.site_label || o.ug_site;
	const qtys = atc_quantities(o, lines);  // 2026-11-28 B2
	lines.forEach((l, n) => {
		const description = [`${l.item_code ? `${l.item_code} - ` : ""}${l.description || ""}`.trim(), `Site ID - ${label}`,
			o.job_id ? `JOB ID - ${o.job_id}` : ""].filter(Boolean).join(". ").replace(/\.\s*JOB ID/, ", JOB ID");
		const row = frm.add_child("items", { po_line: l.po_line, line_item: l.line_item, item_code: l.item_code, description,
			uom: l.uom, qty: qtys[n], rate: l.rate, po_qty: l.qty, po_amount: l.amount, billed_before: l.billed,
			airtel_po: l.airtel_po, po_number: l.po_number });
		row.amount = flt(qtys[n] * l.rate * bill_percent(frm) / 100, 2);
	});
	// 2026-11-21: main PO = the first picked line's PO (lines can come from several POs of the job)
	const main = lines.find((l) => l.airtel_po);
	if (main) frm.set_value("airtel_po", main.airtel_po);
	frm.refresh_fields();
	frm.dirty();
}

// 2026-11-28 B2: billed qty from the ATC lengths. Metre lines with a PO civil length share the ATC civil length
// (in line order, each up to its PO qty); metre lines with only an optical length share the ATC optical length;
// other lines (IBD, Nos) and lines when the ATC has no length keep the PO qty.
function atc_quantities(o, lines) {
	const metre = (u) => /^(m|mtr|mtrs|meter|metre|meters|metres)$/i.test((u || "").trim());
	let civil = flt(o.cert_civil_length), optical = flt(o.cert_optical_length);
	return lines.map((l) => {
		if (!metre(l.uom)) return l.qty;
		if (flt(l.civil_length) && civil > 0) {
			const q = Math.min(civil, flt(l.qty));
			civil -= q;
			return q;
		}
		if (!flt(l.civil_length) && flt(l.optical_length) && optical > 0) {
			const q = Math.min(optical, flt(l.qty));
			optical -= q;
			return q;
		}
		return l.qty;
	});
}

// 2026-11-28 B4/B6: Mobilization bill (mobilization PO lines, 100%, no ATC) or Rate Difference bill (revised rate
// minus billed rate on what was already billed) - one 100% stage, the lines picked here
function load_kind_options(frm) {
	if (frm._inv_picking || !frm.doc.ug_site) return;
	frm._inv_picking = true;
	const kind = frm.doc.invoice_kind;
	frappe.call({ method: `${INV_METHOD}.get_kind_options`,
		args: { site: frm.doc.ug_site, kind, invoice: frm.is_new() ? null : frm.doc.name } })
		.then(({ message: o }) => {
			const esc = frappe.utils.escape_html;
			const money = (v) => format_currency(v || 0, "INR");
			const lines = o.lines || [];
			if (!lines.length) {
				frm._inv_picking = false;
				frappe.msgprint(kind === "Mobilization" ? __("This job has no mobilization PO lines.")
					: __("No billed line has a higher rate on a revised PO."));
				return;
			}
			const dialog = new frappe.ui.Dialog({
				title: __("{0} bill for {1}", [__(kind), o.job_id || frm.doc.ug_site]), size: "extra-large",
				fields: [{ fieldname: "html", fieldtype: "HTML" }],
				primary_action_label: __("Use"),
				primary_action() {
					const picked = dialog.$wrapper.find("input.inv-kline:checked").map((_i, el) => lines[$(el).data("i")]).get();
					if (!picked.length) return frappe.msgprint(__("Tick at least one line."));
					frm.clear_table("milestones");
					frm.add_child("milestones", { milestone: kind, percent: 100 });
					frm.clear_table("items");
					const label = frm.doc.site_label || o.site_label || frm.doc.ug_site;
					picked.forEach((l) => {
						const row = frm.add_child("items", { po_line: l.po_line, line_item: l.line_item, item_code: l.item_code,
							description: [`${l.item_code ? `${l.item_code} - ` : ""}${l.description || ""}`.trim(), `Site ID - ${label}`,
								o.job_id ? `JOB ID - ${o.job_id}` : ""].filter(Boolean).join(". "),
							uom: l.uom, qty: l.qty, rate: l.rate, po_qty: l.qty, po_amount: l.amount, billed_before: l.billed,
							airtel_po: l.airtel_po, po_number: l.po_number });
						row.amount = flt(l.qty * l.rate, 2);
					});
					const main = picked.find((l) => l.airtel_po);
					if (main) frm.set_value("airtel_po", main.airtel_po);
					frm.refresh_fields();
					frm.dirty();
					dialog.hide();
				},
			});
			dialog.onhide = () => (frm._inv_picking = false);
			dialog.fields_dict.html.$wrapper.html(`<table class="table table-bordered table-sm" style="font-size:12px">
				<thead><tr><th></th><th>${__("PO")}</th><th>${__("Item")}</th><th>${__("Description")}</th><th class="text-right">${__("Qty")}</th>
				<th>${__("UOM")}</th><th class="text-right">${__("Rate")}</th><th class="text-right">${__("Amount")}</th><th>${__("Status")}</th></tr></thead><tbody>
				${lines.map((l, i) => `<tr style="${l.done ? "opacity:.5" : ""}"><td><input type="checkbox" class="inv-kline" data-i="${i}"
					${l.done ? "disabled" : "checked"}></td><td>${esc(l.po_number || "")}</td><td>${esc(l.item_code || "")}</td>
					<td style="max-width:380px">${esc(l.description || "")}</td><td class="text-right">${format_number(l.qty)}</td>
					<td>${esc(l.uom || "")}</td><td class="text-right">${money(l.rate)}</td><td class="text-right">${money(l.amount)}</td>
					<td>${l.done ? __("already billed") : __("Billable")}</td></tr>`).join("")}</tbody></table>`);
			dialog.show();
		})
		.catch(() => (frm._inv_picking = false));
}

// 2026-12-11: the e-invoice made on einvoice1.gst.gov.in, recorded by hand (no India Compliance credits)
function ug_enter_irn(frm) {
	const dlg = new frappe.ui.Dialog({
		title: __("Enter IRN"),
		fields: [
			{ fieldname: "irn", fieldtype: "Data", label: __("IRN"), reqd: 1 },
			{ fieldname: "ack_no", fieldtype: "Data", label: __("Ack No") },
			{ fieldname: "ack_date", fieldtype: "Datetime", label: __("Ack Date") },
			{ fieldname: "signed_qr", fieldtype: "Small Text", label: __("Signed QR Code (text)") },
			{ fieldname: "qr_image", fieldtype: "Attach Image", label: __("Or QR Code Image") },
			{ fieldname: "signed_invoice", fieldtype: "Attach", label: __("Signed E-Invoice PDF") },
		],
		primary_action_label: __("Save"),
		primary_action(v) {
			frappe.call({ method: `${INV_METHOD}.record_irn`, args: { name: frm.doc.name, ...v }, freeze: true })
				.then(() => { dlg.hide(); frm.reload_doc(); });
		},
	});
	dlg.show();
}

// 2026-12-19: user - "IRN number and date should get OCR'd from the tax invoice when we attach it; Ack No too".
// 2026-12-21: a scanned invoice takes ~45 s to read, and a Save / Update in between lost the result in the browser. Now the
// attached file is saved at once and read on the server in the background (einvoice_reader.queue_read / fill_invoice);
// the form reloads when the IRN / Ack are in.
frappe.ui.form.on("UG Invoice Document", {
	attachment(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (!row.attachment || frm.doc.irn || frm.is_new() || row.document_type !== (frappe.boot.ug_einvoice_document_type || row.document_type)) return;
		frm.save(frm.doc.docstatus === 1 ? "Update" : "Save");  // 2026-12-21: saving starts the read (no wait in the browser)
	},
});
frappe.ui.form.on("UG Invoice", {
	signed_invoice(frm) {  // 2026-12-21: the Signed Invoice field is the same tax invoice - saving starts the read too
		if (frm.doc.signed_invoice && !frm.doc.irn && !frm.is_new()) frm.save(frm.doc.docstatus === 1 ? "Update" : "Save");
	},
	setup(frm) {  // 2026-12-21: the background read is done -> reload this invoice and say what was found
		frappe.realtime.on("ug_einvoice_read", (d) => {
			if (!d || d.name !== frm.doc.name) return;
			clearInterval(frm.ug_irn_poll);  // 2026-12-21: the push came - no more checking
			frm.reload_doc();
			frappe.show_alert(d.found && d.found.length
				? { message: __("Read from the tax invoice: {0}", [d.found.map((f) => __(frappe.meta.get_label(frm.doctype, f))).join(", ")]), indicator: "green" }
				: { message: __("IRN / Ack not found in this file - enter them by hand."), indicator: "orange" });
		});
	},
	after_save(frm) {  // 2026-12-21: when live updates are not reaching the browser, check for the IRN every few seconds
		const has_file = frm.doc.signed_invoice || (frm.doc.documents || []).some((r) => r.attachment
			&& r.document_type === frappe.boot.ug_einvoice_document_type);
		if (frm.doc.irn || !has_file) return;
		clearInterval(frm.ug_irn_poll);
		const step = 5000, tries = 36;  // 2026-12-21: every 5 s for up to 3 minutes (a scanned page takes ~15-45 s)
		let n = 0;
		frm.ug_irn_poll = setInterval(() => {
			if (++n > tries || frm.doc.irn) return clearInterval(frm.ug_irn_poll);
			frappe.db.get_value(frm.doctype, frm.doc.name, "irn").then(({ message }) => {
				if (!message || !message.irn || frm.doc.irn) return;
				clearInterval(frm.ug_irn_poll);
				frm.reload_doc().then(() => frappe.show_alert({ message: __("IRN / Ack read from the tax invoice."), indicator: "green" }));
			});
		}, step);
	},
});
