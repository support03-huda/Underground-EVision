// Last edited: 2026-12-02
// Copyright (c) 2026, huda and contributors

// 2026-11-21: Airtel Material Reco made by the system: refresh, files, mail to Airtel, approval
const RECO_METHOD = "underground.underground.doctype.ug_material_reco.ug_material_reco";

frappe.ui.form.on("UG Material Reco", {
	refresh(frm) {
		if (frm.is_new()) return;
		const d = frm.doc;
		const call = (method, args, msg) => frappe.call({ method: `${RECO_METHOD}.${method}`, args: { name: d.name, ...args },
			freeze: true, freeze_message: msg }).then(() => frm.reload_doc());
		if (d.status !== "Approved") {
			frm.add_custom_button(__("Refresh from System"), () => call("refresh_from_system", {}, __("Reading the site's stock records...")));
		}
		frm.add_custom_button(__("Make Excel & PDF"), () => call("make_files", {}, __("Making the reco sheet...")), __("Reco Sheet"));
		if (d.reco_excel) frm.add_custom_button(__("Excel"), () => window.open(d.reco_excel), __("Reco Sheet"));
		if (d.reco_pdf) frm.add_custom_button(__("PDF"), () => window.open(d.reco_pdf), __("Reco Sheet"));
		// 2026-11-28: Airtel's MRS (L-1 & L-2) format as a second Excel
		frm.add_custom_button(__("Make Airtel MRS (L-1 / L-2)"), () => call("make_mrs", {}, __("Making the MRS sheet...")), __("Reco Sheet"));
		if (d.mrs_excel) frm.add_custom_button(__("MRS Excel"), () => window.open(d.mrs_excel), __("Reco Sheet"));
		if (["Draft", "Rejected", "Sent to Airtel"].includes(d.status)) {
			frm.add_custom_button(__("Send to Airtel"), () => frappe.call({ method: `${RECO_METHOD}.mail_defaults`, args: { name: d.name } })
				.then(({ message: m }) => {
					const dialog = new frappe.ui.Dialog({
						title: __("Send Reco to Airtel"),
						fields: [
							{ fieldname: "to", fieldtype: "Data", label: __("To (Airtel)"), reqd: 1, default: m.to },
							{ fieldname: "cc", fieldtype: "Data", label: __("CC"), default: m.cc },
							{ fieldname: "subject", fieldtype: "Data", label: __("Subject"), read_only: 1, default: m.subject },
						],
						primary_action_label: __("Send"),
						primary_action(v) {
							dialog.hide();
							call("send_to_airtel", { to: v.to, cc: v.cc }, __("Sending the reco with the ATC certificate..."));
						},
					});
					dialog.show();
				}), __("Airtel")).addClass("btn-primary");
		}
		if (d.status === "Sent to Airtel") {
			frm.set_intro(__("Sent to Airtel on {0}. Their \"Approved\" reply on this mail approves it by itself.", [frappe.datetime.str_to_user(d.sent_on)]), "blue");
			frm.add_custom_button(__("Approved by Airtel"), () => frappe.prompt([
				{ fieldname: "approved_by", fieldtype: "Data", label: __("Approved By (Airtel)") },
				{ fieldname: "approved_on", fieldtype: "Date", label: __("Approved On"), default: frappe.datetime.get_today() },
			], (v) => call("mark_approved", v), __("Approved by Airtel")), __("Airtel"));
		}
		if (d.status === "Approved") {
			frm.set_intro(__("Approved by Airtel {0} on {1}.", [d.approved_by_airtel || "", frappe.datetime.str_to_user(d.approved_on)]), "green");
			if (d.approval_pdf) frm.add_custom_button(__("Approval Mail PDF"), () => window.open(d.approval_pdf), __("Reco Sheet"));
		}
	},
});

// 2026-12-02: review box - Airtel's approval of the reco; a rejected reco shows Airtel's remarks, revise and send again
frappe.ui.form.on("UG Material Reco", {
	refresh(frm) {
		const d = frm.doc;
		if (frm.is_new() || !["Sent to Airtel", "Approved", "Rejected"].includes(d.status)) return ug_review_box(frm, []);
		const rejected = d.status === "Rejected";
		ug_review_box(frm, [{
			title: __("Airtel approval of the reconciliation"), status: __(d.status),
			state: rejected ? "rejected" : d.status === "Approved" ? "approved" : "pending",
			text: d.status === "Sent to Airtel" ? __("Waiting for Airtel") : rejected ? __("Correct the lines, make the sheet again (Reco Sheet) and send it (Airtel → Send to Airtel).") : "",
			reason: d.rejection_reason, on: d.approved_on,
			actions: rejected && frm.perm[0] && frm.perm[0].write ? [
				{ label: __("Revise the Lines"), primary: 1, click: () => frm.scroll_to_field(frm.meta.fields.find((f) => f.fieldtype === "Table")?.fieldname) },
			] : [],
		}]);
	},
});
