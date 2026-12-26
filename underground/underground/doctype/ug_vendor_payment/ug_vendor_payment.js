// Last edited: 2026-12-26  (slab in its part's colour; slab highlighted when it is a part of the Execution slab; 2026-11-28)
// 2026-11-25: Vendor Payment Request - shows the slab check live; red when the amount is more than allowed.
// 2026-11-25: one message only (set_intro replaces; set_headline stacked a new line on every change).
const ug_can = (key, fallback) => frappe.user.has_role(((frappe.boot.ug_roles || {})[key]) || fallback);  // 2026-11-28: UG Settings -> Who Can Do What
frappe.ui.form.on("UG Vendor Payment", {
	refresh(frm) {
		show_check(frm);
		ug_highlight_slab(frm);  // 2026-12-26: a part of the Execution slab - highlighted
		const accounts = ug_can("roles_vendor_payment", ["System Manager", "UG Admin", "UG Billing Invoicing"]);
		if (frm.doc.docstatus === 1 && frm.doc.payment_status !== "Paid" && accounts) {
			frm.add_custom_button(__("Mark Paid"), () => {
				const d = new frappe.ui.Dialog({
					title: __("Mark Paid"),
					fields: [
						{ fieldname: "paid_on", fieldtype: "Date", label: __("Paid On"), default: frappe.datetime.get_today(), reqd: 1 },
						// 2026-11-28: ERPNext Mode of Payment (its account is where the money goes out from)
						{ fieldname: "payment_mode", fieldtype: "Link", label: __("Mode of Payment"), options: "Mode of Payment", reqd: 1 },
						{ fieldname: "payment_ref", fieldtype: "Data", label: __("UTR / Reference") },
					],
					primary_action_label: __("Mark Paid"),
					primary_action(v) {
						frappe.call({
							method: "underground.underground.doctype.ug_vendor_payment.ug_vendor_payment.mark_paid",
							args: Object.assign({ name: frm.doc.name }, v),
						}).then(() => { d.hide(); frm.reload_doc(); });
					},
				});
				d.show();
			}).addClass("btn-primary");
		}
	},
	site: load_check,
	slab(frm) {  // 2026-12-26: + highlight
		load_check(frm);
		ug_highlight_slab(frm);
	},
	amount: show_check,
});

function load_check(frm) {
	if (!frm.doc.site || !frm.doc.slab) return show_check(frm);
	frappe.db.get_value("UG Vendor Commercial", { site: frm.doc.site }, "name").then((r) => {
		const c = r.message && r.message.name;
		if (!c) {
			frm.set_intro(__("No Site Commercial for this site yet. Make it first."), "red");
			return;
		}
		frappe.call({
			method: "underground.vendor_billing.check_request",
			args: { commercial: c, slab: frm.doc.slab, payment: frm.is_new() ? null : frm.doc.name },
		}).then((res) => {
			const v = res.message || {};
			frm.set_value({
				commercial: c, slab_amount: v.amount, eligible: v.eligible,
				already_requested: v.requested, can_request: v.can_request, condition: v.condition,
			});
			show_check(frm);
		});
	});
}

function show_check(frm) {
	if (frm.doc.docstatus !== 0 || !frm.doc.slab || frm.doc.can_request == null) return frm.set_intro("");
	const fmt = (v) => format_currency(v || 0, "INR");
	const over = flt(frm.doc.amount) > flt(frm.doc.can_request) + 0.5;
	frm.set_intro(over
		? `<b>${__("Not allowed")}:</b> ${__("can request only")} ${fmt(frm.doc.can_request)} (${frappe.utils.escape_html(frm.doc.condition || "")})`
		: `${__("OK")}: ${__("can request up to")} ${fmt(frm.doc.can_request)} (${frappe.utils.escape_html(frm.doc.condition || "")})`,
		over ? "red" : "green");
}

// 2026-12-26: user - the parts of the Execution (55%) slab in the same highlight colour as on the Site Commercial
// (UG Settings -> Highlight Colour; the parts from UG Settings, sent in boot)
function ug_highlight_slab(frm) {
	const f = frm.get_field("slab");
	if (!f) return;
	const on = (frappe.boot.ug_execution_slabs || []).includes(frm.doc.slab);
	const colour = (frappe.boot.ug_slab_colours || {})[frm.doc.slab] || "";  // 2026-12-26: each part its own colour
	$(f.wrapper).find("input, select, .control-value, .like-disabled-input")
		.css({ background: colour, "font-weight": on ? 600 : "" });
}
