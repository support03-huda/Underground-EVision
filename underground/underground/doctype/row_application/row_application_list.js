// Last edited: 2026-12-10  (dashboard above the list made a compact strip of chips - the records are no longer pushed down)
// Copyright (c) 2026, huda and contributors
// ROW Applications list: a dashboard above the list (stage cards, past SLA, work window,
// restoration, cost). It follows the list's filters; a card click filters the list.

const ROW_STAGE_STYLE = {
	"Not Applied": ["gray", "#7C7C7C"],
	Applied: ["blue", "#0289F7"],
	"Demand Note Received": ["cyan", "#32A4C7"],
	// 2026-11-24: "Fee Paid" renamed "DN Paid"
	"DN Paid": ["purple", "#6846E3"],
	"Permission Received": ["green", "#30A66D"],
	Rejected: ["red", "#E03636"],
};

frappe.listview_settings["ROW Application"] = {
	add_fields: ["row_stage", "sla_breached"],

	get_indicator(doc) {
		const stage = doc.row_stage || "Not Applied";
		const color = doc.sla_breached && !["Permission Received", "Rejected"].includes(stage)
			? "red" : (ROW_STAGE_STYLE[stage] || ["gray"])[0];
		return [__(stage), color, `row_stage,=,${stage}`];
	},

	onload(list) {
		// 2026-12-01: the Airtel ROW payment sheet (Evision - Payment dashboard_ROW.xlsx) into ROW Applications
		if (frappe.user.has_role(["UG FF1 ATC", "UG MIS", "UG Admin", "System Manager"])) {
			list.page.add_inner_button(__("Import Airtel ROW Payment Sheet"), () => new frappe.ui.FileUploader({
				restrictions: { allowed_file_types: [".xlsx"] },
				on_success: (file) => frappe.call({ method: "underground.row_payment.import_airtel_row_payment",
					args: { file_url: file.file_url }, freeze: true, freeze_message: __("Reading the sheet...") })
					.then(({ message: r }) => {
						const list_of = (rows) => rows.length ? "<ul>" + rows.map((x) => `<li>${frappe.utils.escape_html(x)}</li>`).join("") + "</ul>" : "";
						frappe.msgprint({ title: __("ROW Payment Sheet"), indicator: r.skipped.length ? "orange" : "green",
							message: __("Updated: {0}, Created: {1}, Skipped: {2}", [r.updated.length, r.created.length, r.skipped.length])
								+ list_of(r.skipped) });
						list.refresh();
					}),
			}));
			list.page.add_inner_button(__("ROW Payment Dashboard"), () => frappe.set_route("query-report", "ROW Payment Dashboard"));
		}
		if (!document.getElementById("ug-row-dash-css")) {
			$(`<style id="ug-row-dash-css">
				/* 2026-12-10: client - too much above the list; the cards are one compact strip of chips */
				.ug-row-dash { padding: 8px 15px 2px; display: flex; flex-direction: column; gap: 6px; }
				.ug-row-dash .rd-grid { display: flex; flex-wrap: wrap; gap: 6px; }
				.ug-row-dash .rd-card { display: inline-flex; align-items: baseline; gap: 6px; border: 1px solid var(--border-color);
					border-radius: 999px; padding: 3px 10px; background: var(--card-bg); cursor: pointer;
					border-left: 4px solid var(--rd, var(--gray-400)); font-size: 12px; line-height: 18px; }
				.ug-row-dash .rd-card:hover { box-shadow: var(--shadow-sm); }
				.ug-row-dash .rd-card.zero { display: none; }
				.ug-row-dash .rd-label { color: var(--text-muted); order: 1; }
				.ug-row-dash .rd-value { font-weight: 600; order: 2; }
				.ug-row-dash .rd-sub { display: none; }
				.ug-row-dash .rd-bar { display: none; }
			</style>`).appendTo("head");
		}
		list.$row_dash = $('<div class="ug-row-dash"></div>');
		list.$frappe_list.prepend(list.$row_dash);
	},

	refresh(list) {
		if (!list.$row_dash) return;
		frappe.xcall("underground.underground.doctype.row_application.row_application.list_summary",
			{ filters: list.get_filters_for_args() })
			.then((d) => render_row_dash(list, d));
	},
};

function render_row_dash(list, d) {
	const esc = frappe.utils.escape_html;
	const money = (v) => format_currency(v || 0, "INR", 0);
	const filter = (pairs) => {
		list.filter_area.clear(false).then(() =>
			list.filter_area.add(pairs.map(([f, op, v]) => ["ROW Application", f, op, v])));
	};
	const total = d.stages.reduce((a, s) => a + s.count, 0);
	const card = (label, value, sub, color, onclick, zero) => $(`<div class="rd-card ${zero ? "zero" : ""}" style="--rd:${color}">
		<div class="rd-label">${esc(label)}</div><div class="rd-value">${value}</div>
		${sub ? `<div class="rd-sub">${esc(sub)}</div>` : ""}</div>`).on("click", onclick);

	const $dash = list.$row_dash.empty();
	const $stages = $('<div class="rd-grid"></div>').appendTo($dash);
	d.stages.forEach((s) => {
		const color = (ROW_STAGE_STYLE[s.stage] || [, "#7C7C7C"])[1];
		card(__(s.stage), s.count, total ? `${Math.round((s.count / total) * 100)}%` : "", color,
			() => filter([["row_stage", "=", s.stage]]), !s.count).appendTo($stages);
	});
	if (total) {
		$(`<div class="rd-bar">${d.stages.filter((s) => s.count).map((s) =>
			`<span title="${esc(__(s.stage))}: ${s.count}" style="width:${(s.count / total) * 100}%;background:${(ROW_STAGE_STYLE[s.stage] || [, "#999"])[1]}"></span>`
		).join("")}</div>`).appendTo($dash);
	}
	const $alerts = $('<div class="rd-grid"></div>').appendTo($dash);
	card(__("Past SLA"), d.breached, __("permission awaited"), "#E03636",
		() => filter([["sla_breached", "=", 1], ["permission_status", "!=", "Received"]]), !d.breached).appendTo($alerts);
	card(__("Follow-up Due"), d.followup_due, __("today or earlier"), "#E79913",
		() => filter([["next_followup_date", "<=", frappe.datetime.get_today()], ["permission_status", "!=", "Received"]]),
		!d.followup_due).appendTo($alerts);
	card(__("Work Window Ending"), d.window_due, __("within 15 days / over"), "#E79913",
		() => filter([["work_due_date", "<=", frappe.datetime.add_days(frappe.datetime.get_today(), 15)],
			["work_completed_date", "is", "not set"]]), !d.window_due).appendTo($alerts);
	card(__("Restoration Pending"), d.restoration_pending, __("road to restore"), "#E34AA6",
		() => filter([["restoration_status", "=", "Pending"]]), !d.restoration_pending).appendTo($alerts);
	card(__("BG Expiring"), d.bg_expiring, __("expiring / expired"), "#E03636",
		() => filter([["bg_status", "in", ["Expiring", "Expired"]]]), !d.bg_expiring).appendTo($alerts);
	card(__("ROW Cost Paid"), money(d.cost), __("Airtel {0}", [money(d.cost_airtel)]), "#0F9D8A",
		() => frappe.set_route("query-report", "ROW Tracker"), !d.cost).appendTo($alerts);
	card(__("SD Outstanding"), money(d.sd_outstanding), __("with authorities"), "#6846E3",
		() => filter([["sd_status", "in", ["Deposited", "Refund Applied"]]]), !d.sd_outstanding).appendTo($alerts);
}
