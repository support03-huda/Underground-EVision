// Last edited: 2026-12-11  (Create -> Invoice only after Submit; 2026-12-10: attaching the certificate on a new record no longer saves at once - no "missing fields" error; it is read first, then Save)
// Copyright (c) 2026, huda and contributors
const ug_can = (key, fallback) => frappe.user.has_role(((frappe.boot.ug_roles || {})[key]) || fallback);  // 2026-11-28: UG Settings -> Who Can Do What

// 2026-11-27: fields filled from the certificate PDF (underground.certificate_reader)
const CERT_FIELDS = ["certificate_type", "certificate_no", "po_number_on_certificate", "job_type", "connectivity_from", "connectivity_to", "civil_length", "optical_length", "aerial_length", "ibd_length", "additional_blowing", "po_start_date", "at_offer_acceptance_date", "at_clearance_date", "rnp_days", "tat_achieved", "tat_waiver", "at_instances", "quality_penalty", "quality_penalty_reason", "performance_reward", "performance_penalty", "performance_penalty_reason", "partner_rating", "certificate_date"];

frappe.ui.form.on("UG Billing Certificate", {
	setup(frm) {
		frm.set_query("ug_site", () => ({ filters: { job_id: ["is", "set"], is_mobilization: 0 } }));
	},

	// 2026-11-21: attaching Airtel's ATC PDF fills everything, the job included (2026-11-28: ATC only)
	attachment(frm) {
		// 2026-12-10: Frappe saves the form right after an attach; on a new certificate that save came before the PDF was
		// read and stopped with "missing fields" - it is skipped (validate below), the user saves after the read
		if (frm.is_new() && frm.doc.attachment) frm._ug_skip_attach_save = true;
		// 2026-11-27: PDF removed -> the details read from it are cleared too
		if (!frm.doc.attachment) {
			const values = {};
			CERT_FIELDS.forEach((f) => frm.fields_dict[f] && (values[f] = null));
			frm.set_value(values);
			return;
		}
		if (!frm.is_new()) return;
		frappe.call({ method: "underground.underground.doctype.ug_billing_certificate.ug_billing_certificate.read_certificate_file",
			args: { file_url: frm.doc.attachment }, freeze: true, freeze_message: __("Reading the certificate...") })
			.then(({ message: v }) => {
				if (!v || !v.certificate_no) {
					frappe.show_alert({ message: __("Could not read this certificate; fill it in by hand."), indicator: "orange" });
					return;
				}
				const values = { ...v };
				delete values.job_id;
				Object.keys(values).forEach((k) => (values[k] === null || values[k] === "" || values[k] === 0) && delete values[k]);
				if (frm.doc.ug_site) delete values.ug_site;
				frm.set_value(values).then(() => {
					if (!v.ug_site) frappe.msgprint(__("No UG Site found for Job ID {0} / PO {1}: pick the site.", [v.job_id || "-", v.po_number_on_certificate || "-"]));
					else frappe.show_alert({ message: __("Read the {0} certificate {1} for Job {2}.", [v.certificate_type, v.certificate_no, v.job_id]), indicator: "green" });
				});
			});
	},

	validate(frm) {
		if (frm._ug_skip_attach_save) {
			frm._ug_skip_attach_save = false;
			frappe.validated = false;
		}
	},

	refresh(frm) {
		const d = frm.doc;
		if (d.po_check === "Mismatch") frm.set_intro(frappe.utils.escape_html(d.po_check_note || ""), "red");
		else if (d.po_check === "Matches") frm.set_intro(__("PO on the certificate matches the job's PO."), "green");
		// 2026-12-11: Save -> Submit -> Invoice: the invoice only from a submitted certificate
		if (frm.doc.docstatus === 1 && ug_can("roles_invoice_create", ["UG Billing Invoicing", "UG CFO", "UG Admin", "System Manager"])) {
			frm.add_custom_button(__("Invoice"), () => frappe.new_doc("UG Invoice", { billing_certificate: d.name }), __("Create")).addClass("btn-primary");
		}
		if (d.invoice) frm.add_custom_button(__("Invoice {0}", [d.invoice]), () => frappe.set_route("Form", "UG Invoice", d.invoice), __("View"));
	},
});
