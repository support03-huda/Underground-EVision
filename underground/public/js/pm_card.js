// Last edited: 2026-11-24
// Copyright (c) 2026, huda and contributors
// 2026-11-24: Project Manager material on the Material Request / Outward forms (loaded with those forms through
// hooks.doctype_js, so it is always the current copy):
//  - "Already with the Project Manager": what the site's PM took on all his sites (issued, used, damaged,
//    returned / released), what still lies at his sites and what is free in his own warehouse;
//  - "Net Material Requirement" (Material Request): required - available with the PM = net from the store, and
//    "Allocate from PM Stock" (PM warehouse -> site, its own D.C.), so the store Outward fills only the shortfall.

window.ug_show_pm_material = function (frm) {
	(frm._ug_pm_sections || []).forEach(($b) => $b.closest(".form-dashboard-section, .form-section").remove());
	frm._ug_pm_sections = [];
	const site = frm.doc.ug_site;
	if (!site || frm.doc.docstatus === 2) return;
	const esc = (v) => frappe.utils.escape_html(v == null ? "" : String(v));
	const num = (v) => format_number(Number(v) || 0, null, 0);
	const add = (html, title) => {
		frm._ug_pm_sections.push(frm.dashboard.add_section(html, title));
		frm.dashboard.show();
	};

	// net requirement first (Material Request only)
	if (frm.doctype === "Material Request" && !frm.is_new()) {
		frappe.call({ method: "underground.pm_stock.net_requirement", args: { material_request: frm.doc.name } }).then(({ message: n }) => {
			if (!n || !n.project_manager || frm.doc.ug_site !== site) return;
			const rows = n.rows || [];
			const canUse = rows.some((r) => r.use_from_pm > 0);
			const html = `<div style="overflow-x:auto"><table class="table table-bordered table-sm" style="margin:0;font-size:13px">
				<thead><tr style="background:var(--subtle-fg)"><th>${__("Item")}</th><th class="text-right">${__("New Requirement")}</th>
					<th class="text-right">${__("Available with PM")}</th><th class="text-right">${__("Existing Stock to be Utilized")}</th>
					<th class="text-right">${__("Net Additional Requirement")}</th></tr></thead>
				<tbody>${rows.length ? rows.map((r) => `<tr><td><b>${esc(r.item)}</b> <span class="text-muted">${esc(r.uom || "")}</span></td>
					<td class="text-right">${num(r.required)}</td>
					<td class="text-right">${r.available ? `<b style="color:var(--green-600)">${num(r.available)}</b>` : "0"}</td>
					<td class="text-right">${num(r.use_from_pm)}</td>
					<td class="text-right"><b style="color:var(--blue-600)">${num(r.net)}</b></td></tr>`).join("")
					: `<tr><td colspan="5" class="text-muted">${__("Nothing left to send on this request.")}</td></tr>`}</tbody></table></div>
				${(n.other_free || []).length ? `<div class="text-muted" style="margin-top:6px">${__("Also free with {0}", [esc(n.project_manager)])}: `
					+ n.other_free.map((o) => `${esc(o.item)} <b>${num(o.qty)}</b>`).join(", ") + "</div>" : ""}
				<div style="margin-top:10px" class="ug-net-actions"></div>`;
			add(html, __("Net Material Requirement · {0}", [n.project_manager]));
			const $act = frm._ug_pm_sections[frm._ug_pm_sections.length - 1].find(".ug-net-actions");
			if (canUse && n.docstatus === 1) {
				$(`<button class="btn btn-sm btn-primary">${__("Allocate from PM Stock")}</button>`).appendTo($act).on("click", () =>
					frappe.confirm(__("Move the existing stock of {0} to site {1}? Only the net additional requirement will then go from the store.",
						[esc(n.project_manager), esc(site)]), () => frappe.call({
						method: "underground.pm_stock.allocate_from_pm", args: { material_request: frm.doc.name }, freeze: true,
					}).then(({ message }) => {
						frappe.show_alert({ message: __("Allocated: {0}", [message]), indicator: "green" });
						frm.reload_doc();
					})));
			} else if (canUse) {
				$act.html(`<span class="text-muted">${__("Submit the request to allocate the PM's stock to this site.")}</span>`);
			}
		});
	}

	frappe.call({ method: "underground.inventory.pm_material", args: { site } }).then(({ message: d }) => {
		if (!d || frm.doc.ug_site !== site) return;
		let body;
		if (!d.project_manager) {
			body = `<div class="text-muted">${__("No Project Manager on site {0}.", [esc(site)])}</div>`;
		} else {
			const items = d.items || [];
			const hand = items.reduce((s, r) => s + Math.max(r.with_pm || r.in_hand || 0, 0), 0);
			const head = `<div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:10px">
				<b style="font-size:14px">${esc(d.project_manager)}</b>
				<span class="indicator-pill blue">${__("{0} sites", [d.site_count])}</span>
				<span class="indicator-pill green">${__("{0} active", [d.active_sites])}</span>
				${hand > 0 ? `<span class="indicator-pill orange">${__("Material still with him")}</span>`
					: `<span class="indicator-pill gray">${__("Nothing in hand")}</span>`}</div>`;
			const table = items.length ? `<div style="overflow-x:auto"><table class="table table-bordered table-sm" style="margin:0;font-size:12.5px">
				<thead><tr style="background:var(--subtle-fg)"><th>${__("Item")}</th><th class="text-right">${__("Issued")}</th>
					<th class="text-right">${__("Used")}</th><th class="text-right">${__("Damaged")}</th>
					<th class="text-right">${__("Returned / Released")}</th><th class="text-right">${__("At His Sites")}</th>
					<th class="text-right">${__("Free with PM")}</th><th>${__("Last Issued")}</th></tr></thead>
				<tbody>${items.map((r) => `<tr><td><b>${esc(r.item)}</b> <span class="text-muted">${esc(r.uom || "")}</span></td>
					<td class="text-right">${num(r.issued)}</td><td class="text-right">${num(r.consumed)}</td>
					<td class="text-right">${r.damaged ? `<span style="color:var(--red-600)">${num(r.damaged)}</span>` : "-"}</td>
					<td class="text-right">${num(r.returned)}</td>
					<td class="text-right">${r.in_hand > 0 ? `<b style="color:var(--orange-600)">${num(r.in_hand)}</b>` : "0"}</td>
					<td class="text-right">${r.free > 0 ? `<b style="color:var(--green-600)">${num(r.free)}</b>` : "0"}</td>
					<td>${r.last_issue ? frappe.datetime.str_to_user(r.last_issue) : "-"}</td></tr>`).join("")}</tbody></table></div>`
				: `<div class="text-muted">${__("Nothing issued to this Project Manager yet.")}</div>`;
			const holding = (d.holding || []).length ? `<div style="margin-top:10px"><div class="text-muted" style="margin-bottom:4px">${__("Lying at sites")}</div>
				${d.holding.map((b) => `<div style="margin-bottom:3px"><a href="/app/ug-site/${encodeURIComponent(b.ug_site)}">${esc(b.ug_site)}</a>
					${b.ug_site === d.current ? `<span class="indicator-pill blue">${__("this site")}</span>` : ""}
					<span class="text-muted">${esc(b.job_id || "")} ${esc(b.node_name || "")} · ${esc(__(b.status || ""))}</span>:
					${b.items.map((i) => `${esc(i.item)} <b>${num(i.qty)}</b>`).join(", ")}</div>`).join("")}</div>` : "";
			const link = `<div style="margin-top:8px"><a href="/app/query-report/PM Material Ledger?project_manager=${encodeURIComponent(d.project_manager)}">
				${__("Open PM Material Ledger")} →</a></div>`;
			body = head + table + holding + link;
		}
		add(body, __("Already with the Project Manager"));
	});
};
