// Last edited: 2026-12-26  (every slab row in its part's colour - Execution parts share one; the Execution slab's parts highlighted in the slab table; 2026-12-24: PO Length from the site's LA PO / PO civil length; 2026-12-02)
// 2026-11-25: Site Commercial - quick button to raise a payment request.
// 2026-11-25: PM sends the rate to Finance; Finance approves / rejects; approved rate locked (Revise Rate reopens).
const ug_can = (key, fallback) => frappe.user.has_role(((frappe.boot.ug_roles || {})[key]) || fallback);  // 2026-11-28: UG Settings -> Who Can Do What
const VB = "underground.vendor_billing.";

// 2026-12-26: user - "highlight which parts are divided in the 55% (Execution), with the same colour": the slab rows that
// are parts of the Execution slab (UG Settings) get the highlight colour (UG Settings -> Highlight Colour)
function ug_highlight_execution_slabs(frm) {
	const grid = frm.fields_dict.slabs && frm.fields_dict.slabs.grid;
	const parts = frappe.boot.ug_execution_slabs || [];
	const colours = frappe.boot.ug_slab_colours || {};  // 2026-12-26: user - "highlight the rest also, with different colours"
	if (!grid) return;
	(grid.grid_rows || []).forEach((row) => {
		// 2026-12-26: on the row and its cells - each cell paints its own background over the row's; Execution parts bold
		$(row.wrapper).find(".data-row, .data-row .col, .data-row .static-area, .data-row .row-index")
			.css({ background: colours[row.doc.slab] || "", "font-weight": parts.includes(row.doc.slab) ? 600 : "" });
	});
}

frappe.ui.form.on("UG Vendor Commercial", {
	refresh(frm) {
		setTimeout(() => ug_highlight_execution_slabs(frm), 300);  // 2026-12-26: after the slab table has drawn its rows
		frm.set_query("site", () => ({ filters: { execution_vendor: ["is", "set"] } }));
		if (frm.is_new()) return;
		const status = frm.doc.approval_status || "Draft";
		const pm = ug_can("roles_vendor_rate_send", ["UG Project Manager", "UG Admin", "System Manager"]);
		const finance = ug_can("roles_vendor_rate_approve", ["UG Billing Invoicing", "UG CFO", "UG Admin", "System Manager"]);
		const call = (method, args) => frappe.call({ method: VB + method, args: Object.assign({ name: frm.doc.name }, args || {}), freeze: true })
			.then(() => frm.reload_doc());

		const colour = { Draft: "gray", "Pending Approval": "orange", Approved: "green", Rejected: "red" }[status];
		frm.page.set_indicator(__(status), colour);

		if (["Draft", "Rejected"].includes(status) && pm) {
			frm.add_custom_button(__("Send for Approval"), () => {
				if (frm.is_dirty()) return frappe.msgprint(__("Save first."));
				frappe.confirm(__("Send vendor rate {0}/m (projected {1}) to Finance?",
					[format_currency(frm.doc.vendor_rate, "INR"), format_currency(frm.doc.projected_cost, "INR")]),
					() => call("send_for_approval"));
			}).addClass("btn-primary");
		}
		if (status === "Pending Approval" && finance) {
			frm.add_custom_button(__("Approve Rate"), () => call("approve_rate"), __("Finance"));
			frm.add_custom_button(__("Reject"), () => {
				frappe.prompt({ fieldname: "reason", fieldtype: "Small Text", label: __("Reason"), reqd: 1 },
					(v) => call("reject_rate", v), __("Reject Rate"));
			}, __("Finance"));
		}
		if (status === "Approved") {
			frm.add_custom_button(__("Raise Payment Request"), () => {
				frappe.new_doc("UG Vendor Payment", { site: frm.doc.site });
			}).addClass("btn-primary");
			if (pm || finance) {
				frm.add_custom_button(__("Revise Rate"), () => {
					frappe.confirm(__("Reopen the rate? Payment requests stop until Finance approves it again."), () => call("revise_rate"));
				});
			}
		}
		// 2026-11-25: set_intro (one message, replaced on each refresh)
		if (status === "Rejected" && frm.doc.rejection_reason) {
			frm.set_intro(`${__("Rejected by Finance")}: ${frappe.utils.escape_html(frm.doc.rejection_reason)}`, "red");
		} else if (status === "Pending Approval") {
			frm.set_intro(__("Waiting for Finance approval"), "orange");
		} else {
			frm.set_intro("");
		}
		frm.add_custom_button(__("Payment Requests"), () => {
			frappe.set_route("List", "UG Vendor Payment", { site: frm.doc.site });
		});
	},
	site(frm) {
		if (!frm.doc.site) return;
		frappe.db.get_value("UG Site", frm.doc.site, ["execution_vendor", "le_length_m", "po_civil_length"]).then((r) => {
			const v = r.message || {};
			if (v.execution_vendor) frm.set_value("vendor", v.execution_vendor);
			frm.set_value("survey_length", flt(v.le_length_m) || flt(v.po_civil_length));  // 2026-12-24: LA PO length, else PO length
		});
	},
	survey_length: calc,
	extn_length: calc,
	vendor_rate: calc,
});

function calc(frm) {
	const len = flt(frm.doc.survey_length) + flt(frm.doc.extn_length);
	frm.set_value("total_length", len);
	if (frm.doc.approval_status !== "Approved") frm.set_value("projected_cost", len * flt(frm.doc.vendor_rate));
}

// 2026-12-02: review box - rate approval by Finance (CFO), with the reason; PM edits and sends again
frappe.ui.form.on("UG Vendor Commercial", {
	refresh(frm) {
		const d = frm.doc;
		if (frm.is_new() || !d.approval_status || d.approval_status === "Draft") return ug_review_box(frm, []);
		const rejected = d.approval_status === "Rejected";
		const pm = frappe.user.has_role(((frappe.boot.ug_roles || {}).roles_vendor_rate_send) || ["UG Project Manager", "UG Admin"]);
		ug_review_box(frm, [{
			title: __("Vendor rate approval (Finance)"), status: __(d.approval_status),
			state: rejected ? "rejected" : d.approval_status === "Approved" ? "approved" : "pending",
			text: d.approval_status === "Pending Approval" ? __("Waiting for the CFO") : "",
			reason: d.rejection_reason, by: d.approved_by || d.sent_by, on: d.approved_on || d.sent_on,
			actions: rejected && pm ? [
				{ label: __("Edit the Rate"), primary: 1, click: () => ug_goto_field(frm, "vendor_rate") },
				{ label: __("Send for Approval Again"), click: () => {
					if (frm.is_dirty()) return frappe.msgprint(__("Save first."));
					frappe.call({ method: "underground.vendor_billing.send_for_approval", args: { name: d.name }, freeze: true })
						.then(() => frm.reload_doc());
				} },
			] : [],
		}]);
	},
});
