// Last edited: 2026-12-16  (new: Vendor Work Order - Send for Approval (PM), Approve / Reject (COO), open the PDF)
// Copyright (c) 2026, huda and contributors

const UG_WO = "underground.underground.doctype.ug_vendor_work_order.ug_vendor_work_order";  // 2026-12-16: server methods

frappe.ui.form.on("UG Vendor Work Order", {
	setup(frm) {
		frm.set_query("ug_site", () => ({ filters: { execution_vendor: ["is", "set"] } }));  // 2026-12-16: sites with a vendor
	},
	refresh(frm) {
		const roles = frappe.boot.ug_roles || {};  // 2026-12-16: UG Settings -> Who Can Do What
		const d = frm.doc;
		if (!frm.is_new() && d.docstatus === 0) frm.page.clear_primary_action();  // 2026-12-16: submitted only by the COO's approval
		const editable = d.docstatus === 0 && ["Draft", "Rejected"].includes(d.status || "Draft");  // 2026-12-16: PM may change it
		frm.toggle_enable(["ug_site", "vendor", "location", "vendor_address", "vendor_gstin", "wo_date", "period_from", "period_to",
			"length_m", "rate_per_m", "gst_percent", "terms", "standard_terms"], editable);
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
