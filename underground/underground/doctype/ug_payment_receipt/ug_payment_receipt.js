// Last edited: 2026-12-10  ("Get Open Invoices" renamed "Fetch Unpaid Invoices")
// Copyright (c) 2026, huda and contributors

const RCPT_METHOD = "underground.underground.doctype.ug_payment_receipt.ug_payment_receipt";

frappe.ui.form.on("UG Payment Receipt", {
	setup(frm) {
		frm.set_query("invoice", "allocations", () => ({ filters: { docstatus: 1, outstanding_amount: [">", 0] } }));
	},

	refresh(frm) {
		if (frm.doc.docstatus === 0) {
			frm.add_custom_button(__("Fetch Unpaid Invoices")  /* 2026-12-10: was Get Open Invoices */, () => get_open(frm)).addClass("btn-primary");
			// 2026-11-21: a receipt made from an invoice comes with its row; take the bank amount from it
			if (frm.is_new() && !flt(frm.doc.amount_received)) totals(frm, true);
		}
	},

	amount_received: (frm) => totals(frm),
});

// 2026-11-21: TDS / penalty / other deduction / reward on a row change what the bank paid for that invoice:
// Received = what was settled - deductions + reward, and the receipt's bank amount follows the rows
function deductions(row) {
	return flt(row.tds) + flt(row.penalty) + flt(row.other_deduction) - flt(row.reward);
}

function deduction_changed(frm, cdt, cdn) {
	const row = locals[cdt][cdn];
	const now = deductions(row);
	const before = flt(row._deductions);
	row._deductions = now;
	frappe.model.set_value(cdt, cdn, "amount", Math.max(flt(row.amount) - (now - before), 0));
}

frappe.ui.form.on("UG Payment Allocation", {
	invoice(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (!row.invoice) return;
		frappe.db.get_value("UG Invoice", row.invoice, ["outstanding_amount", "retention_balance"]).then(({ message }) => {
			frappe.model.set_value(cdt, cdn, "outstanding", message.outstanding_amount);
			if (!row.amount) frappe.model.set_value(cdt, cdn, "amount", flt(message.outstanding_amount) - flt(message.retention_balance));
			fill_penalty(frm, cdt, cdn);
		});
	},
	amount: (frm) => totals(frm, true),
	tds: deduction_changed,
	penalty: deduction_changed,
	other_deduction: deduction_changed,
	reward: deduction_changed,
	allocations_remove: (frm) => totals(frm, true),
});

// 2026-11-28 B1: the ATC penalty of the invoice's certificate is offered once on the receipt (not on the invoice);
// not again when another line of this receipt / an earlier receipt / the invoice already took it
function fill_penalty(frm, cdt, cdn) {
	const row = locals[cdt][cdn];
	if (!row.invoice || flt(row.penalty)) return;
	frappe.call({ method: `${RCPT_METHOD}.expected_penalty`, args: { invoice: row.invoice, receipt: frm.is_new() ? null : frm.doc.name } })
		.then(({ message: p }) => {
			if (!p || !flt(p.pending)) return;
			// one line per certificate takes it (answers come one by one, so the first line wins)
			frm._penalty_cert = frm._penalty_cert || {};
			const owner = frm._penalty_cert[p.certificate];
			if (owner && owner !== row.name && (frm.doc.allocations || []).some((r) => r.name === owner)) return;
			frm._penalty_cert[p.certificate] = row.name;
			frappe.model.set_value(cdt, cdn, "penalty", p.pending);
			if (p.reason && !row.remarks) frappe.model.set_value(cdt, cdn, "remarks", `ATC penalty: ${p.reason}`.slice(0, 140));
			frappe.show_alert({ message: __("ATC penalty {0} added for {1}", [format_currency(p.pending, "INR"), row.invoice_no || row.invoice]), indicator: "orange" }, 6);
		});
}

// keep_bank: the bank amount follows the rows while it was not typed differently
function totals(frm, keep_bank) {
	const allocated = (frm.doc.allocations || []).reduce((s, r) => s + flt(r.amount), 0);
	if (keep_bank && (!flt(frm.doc.amount_received) || flt(frm.doc.amount_received) === flt(frm.doc.allocated_total))) {
		frm.doc.amount_received = allocated;
		frm.refresh_field("amount_received");
	}
	frm.set_value("allocated_total", allocated);
	frm.set_value("unallocated", flt(frm.doc.amount_received) - allocated);
}

function get_open(frm) {
	frappe.prompt({ fieldname: "job_id", fieldtype: "Data", label: __("Job ID (blank for all)") }, ({ job_id }) =>
		frappe.call({ method: `${RCPT_METHOD}.open_invoices`, args: { job_id } }).then(({ message }) => {
			const have = new Set((frm.doc.allocations || []).map((r) => r.invoice));
			(message || []).filter((i) => !have.has(i.name)).forEach((i) =>
				frm.add_child("allocations", { invoice: i.name, invoice_no: i.invoice_no, job_id: i.job_id, ug_site: i.ug_site,
					outstanding: i.outstanding_amount, amount: 0 }));
			frm.refresh_field("allocations");
			// 2026-11-28 B1: offer each certificate's pending ATC penalty once
			(frm.doc.allocations || []).forEach((r) => fill_penalty(frm, r.doctype, r.name));
			if (!(message || []).length) frappe.msgprint(__("No unpaid invoices."));
		}), __("Unpaid Invoices"));  // 2026-12-10
}
