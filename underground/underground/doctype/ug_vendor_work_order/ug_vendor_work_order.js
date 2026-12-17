// Last edited: 2026-12-17  (one vendor, several nodes: Add Nodes list, node picker = the vendor's sites; 2026-12-16: new: Vendor Work Order - Send for Approval (PM), Approve / Reject (COO), open the PDF)
// Copyright (c) 2026, huda and contributors

const UG_WO = "underground.underground.doctype.ug_vendor_work_order.ug_vendor_work_order";  // 2026-12-16: server methods

frappe.ui.form.on("UG Vendor Work Order", {
	setup(frm) {
		// 2026-12-17: a node row may only be one of this vendor's sites (was the single Project ID field)
		frm.set_query("ug_site", "lines", () => ({ filters: { execution_vendor: frm.doc.vendor || "" } }));
	},
	vendor(frm) {  // 2026-12-17: another vendor - its nodes, not the earlier vendor's
		if ((frm.doc.lines || []).length) frm.clear_table("lines"), frm.refresh_field("lines");
		frm.trigger("refresh");  // 2026-12-17: shows Add Nodes as soon as the vendor is picked
	},
	refresh(frm) {
		const roles = frappe.boot.ug_roles || {};  // 2026-12-16: UG Settings -> Who Can Do What
		const d = frm.doc;
		if (!frm.is_new() && d.docstatus === 0) frm.page.clear_primary_action();  // 2026-12-16: submitted only by the COO's approval
		const editable = d.docstatus === 0 && ["Draft", "Rejected"].includes(d.status || "Draft");  // 2026-12-16: PM may change it
		frm.toggle_enable(["vendor", "vendor_address", "vendor_gstin", "wo_date", "period_from", "period_to", "lines",
			"gst_percent", "terms", "standard_terms"], editable);  // 2026-12-17: the Nodes table instead of the site fields
		// 2026-12-17: user - "select nodes from there": tick the vendor's nodes that have an approved rate
		if (editable && d.vendor) frm.add_custom_button(__("Add Nodes"), () => ug_wo_add_nodes(frm));
		if (!editable && d.docstatus === 0) frm.disable_save();  // 2026-12-16: with the COO - no Save
		if (frm.is_new() || frm.is_dirty()) return;
		if (d.docstatus === 0 && ["Draft", "Rejected"].includes(d.status) && frappe.user.has_role(roles.roles_vendor_wo_create || [])) {
			frm.add_custom_button(__("Send for Approval"), () =>
				frappe.call({ method: `${UG_WO}.send_for_approval`, args: { name: d.name }, freeze: true }).then(() => frm.reload_doc()))
				.addClass("btn-primary");
		}
		if (d.status === "Pending COO" && frappe.user.has_role(roles.roles_vendor_wo_approve || [])) {
			frm.add_custom_button(__("Reject"), () => frappe.prompt(
				{ fieldname: "remarks", fieldtype: "Small Text", label: __("Reason"), reqd: 1 },
				({ remarks }) => frappe.call({ method: `${UG_WO}.decide`, args: { name: d.name, ok: 0, remarks }, freeze: true })
					.then(() => frm.reload_doc()), __("Reject Work Order"), __("Reject")));
			frm.add_custom_button(__("Approve"), () =>
				frappe.call({ method: `${UG_WO}.decide`, args: { name: d.name, ok: 1 }, freeze: true }).then(() => frm.reload_doc()))
				.addClass("btn-primary");
		}
		if (d.wo_pdf) frm.add_custom_button(__("Work Order PDF"), () => window.open(d.wo_pdf));  // 2026-12-16: the issued copy
		// 2026-12-16: status line - who has it now
		const tone = { Draft: "orange", "Pending COO": "blue", Approved: "green", Rejected: "red" }[d.status] || "grey";
		frm.dashboard.set_headline_alert(`<span class="indicator-pill ${tone}">${__(d.status)}</span> ${
			d.status === "Pending COO" ? __("Waiting for the COO") : d.status === "Approved" ? __("Issued to the vendor (in the app)")
				: d.status === "Rejected" ? __("Rejected: {0}", [frappe.utils.escape_html(d.coo_remarks || "")]) : __("Send it for approval")}`);
	},
});

// 2026-12-17: Add Nodes - the vendor's nodes with an approved vendor rate, not in another Work Order; ticked ones are added
function ug_wo_add_nodes(frm) {
	frappe.call({ method: `${UG_WO}.eligible_sites`, args: { vendor: frm.doc.vendor, name: frm.is_new() ? null : frm.doc.name } }).then(({ message }) => {
		const have = new Set((frm.doc.lines || []).map((r) => r.ug_site));  // 2026-12-17: already in the table
		const rows = (message || []).filter((s) => !have.has(s.name));
		if (!rows.length) return frappe.msgprint(__("No more nodes of {0} with an approved vendor rate.", [frm.doc.vendor]));
		const m = (v) => format_currency(v, "INR", 0);
		const dlg = new frappe.ui.Dialog({
			title: __("Add Nodes of {0}", [frm.doc.vendor]),
			fields: [{ fieldname: "sites", fieldtype: "MultiCheck", columns: 1, options: rows.map((s) => ({
				value: s.name, label: `${s.node_id || s.name} · ${__("Job ID")} ${s.job_id || "-"} · ${s.length_m} m × ${m(s.rate_per_m)}` })) }],
			primary_action_label: __("Add"),
			primary_action({ sites }) {
				(sites || []).forEach((name) => frm.add_child("lines", { ug_site: name }));  // 2026-12-17: the server fills the rest on save
				frm.refresh_field("lines");
				dlg.hide();
				if ((sites || []).length) frm.save();  // 2026-12-17: saving fills node, Job ID, rate, length and totals
			},
		});
		dlg.show();
	});
}
