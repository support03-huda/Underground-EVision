// Last edited: 2026-11-24
// Copyright (c) 2026, huda and contributors
// 2026-11-24: Material Control: the client's eight questions answered from ERPNext stock, one card each.
// Outward is a transfer of custody: material stays traceable in a store, a PM's warehouse or a site until it
// is used, returned or booked as wastage. Data: underground.material_control.get_data.

frappe.pages["ug-material-control"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Material Control"), single_column: true });
	wrapper.ugmc = new UGMaterialControl(page);
};

frappe.pages["ug-material-control"].on_page_show = function (wrapper) {
	if (wrapper.ugmc && wrapper.ugmc.loaded) wrapper.ugmc.refresh();
};

class UGMaterialControl {
	constructor(page) {
		this.page = page;
		this.filters = {};
		[["item", __("Material"), "UG Material Item"], ["project_manager", __("Project Manager"), "Employee"], ["zone", __("Area"), "UG Zone"]]
			.forEach(([fieldname, label, options]) => this.page.add_field({
				fieldname, label, fieldtype: "Link", options,
				get_query: options === "Employee" ? () => ({ query: "underground.employee.pick_employee" }) : null, // 2026-12-14: active employees
				change: () => {
					const v = this.page.fields_dict[fieldname].get_value();
					if ((this.filters[fieldname] || "") === (v || "")) return;
					this.filters[fieldname] = v;
					this.refresh();
				},
			}));
		this.page.set_primary_action(__("Refresh"), () => this.refresh(), "refresh");
		// 2026-11-24: the same answers as an Excel file (Summary + one sheet per question), with the page's filters
		this.page.add_inner_button(__("Download Excel"), () => {
			const q = Object.entries(this.filters).filter(([, v]) => v).map(([k, v]) => `${k}=${encodeURIComponent(v)}`).join("&");
			window.open(`/api/method/underground.material_control.download_excel${q ? "?" + q : ""}`);
		});
		this.page.add_inner_button(__("Stock Balance"), () => frappe.set_route("query-report", "Stock Balance"), __("Reports"));
		this.page.add_inner_button(__("PM Material Ledger"), () => frappe.set_route("query-report", "PM Material Ledger"), __("Reports"));
		this.page.add_inner_button(__("Airtel Dump Reconciliation"), () => frappe.set_route("query-report", "Airtel Material Dump Reconciliation"), __("Reports"));
		this.$body = $('<div class="ugmc"></div>').appendTo(this.page.main);
		this.refresh();
	}

	refresh() {
		this.$body.html(`<div class="ugmc-loading">${__("Loading...")}</div>`);
		return frappe.call({ method: "underground.material_control.get_data", args: this.filters }).then(({ message }) => {
			this.loaded = true;
			this.d = message;
			this.render();
		});
	}

	esc(v) { return frappe.utils.escape_html(v == null ? "" : String(v)); }
	num(v) { return v ? format_number(v, null, Math.abs(v) < 10 && v % 1 ? 2 : 0) : `<span class="ugmc-zero">0</span>`; }
	link(doctype, name) { return name ? `<a href="/app/${frappe.router.slug(doctype)}/${encodeURIComponent(name)}">${this.esc(name)}</a>` : ""; }

	card(no, question, body, note) {
		return `<div class="ugmc-card"><div class="ugmc-q"><span class="ugmc-no">${no}</span><span>${this.esc(question)}</span>
			${note ? `<span class="ugmc-note">${this.esc(note)}</span>` : ""}</div>${body}</div>`;
	}

	table(head, rows, empty) {
		if (!rows.length) return `<div class="ugmc-empty">${this.esc(empty || __("Nothing yet."))}</div>`;
		return `<div class="ugmc-tw"><table class="ugmc-t"><thead><tr>${head.map(([h, num]) => `<th class="${num ? "n" : ""}">${this.esc(h)}</th>`).join("")}</tr></thead>
			<tbody>${rows.join("")}</tbody></table></div>`;
	}

	render() {
		const d = this.d;
		const it = (r) => `<b>${this.esc(r.item)}</b> <span class="ugmc-uom">${this.esc(r.uom || "")}</span>`;

		// summary strip: one line per item, every level
		const strip = this.table(
			[[__("Material")], [__("Received from Airtel"), 1], [__("Opening"), 1], [__("In Warehouses"), 1], [__("With PMs (reuse)"), 1],
				[__("Allocated at Sites"), 1], [__("Consumed"), 1], [__("Wastage"), 1], [__("To Issue"), 1]],
			d.items.map((r) => `<tr><td>${it(r)}</td><td class="n">${this.num(r.received)}</td><td class="n">${this.num(r.opening)}</td>
				<td class="n"><b>${this.num(r.stores)}</b></td><td class="n g">${this.num(r.with_pm)}</td><td class="n o">${this.num(r.at_sites)}</td>
				<td class="n">${this.num(r.consumed)}</td><td class="n r">${this.num(r.wastage)}</td><td class="n b">${this.num(r.to_issue)}</td></tr>`));

		const stores = d.stores.names;
		const q2 = this.table([[__("Material")], ...stores.map((w) => [w.replace(/ - [A-Z]+$/, ""), 1]), [__("Total (all)"), 1]],
			d.stores.rows.map((r) => `<tr><td>${it(r)}</td>${stores.map((w) => `<td class="n">${this.num(r[w])}</td>`).join("")}
				<td class="n"><b>${this.num(r.total)}</b></td></tr>`), __("No stock in the warehouses."));

		const q3 = d.pms.length ? d.pms.map((p) => `<div class="ugmc-pm"><div class="ugmc-pm-h">${this.link("Employee", p.project_manager)}</div>
			${this.table([[__("Material")], [__("Free with PM"), 1], [__("At his Sites"), 1], [__("Total held"), 1]],
				p.items.map((r) => `<tr><td>${it(r)}</td><td class="n g">${this.num(r.free)}</td><td class="n o">${this.num(r.at_site)}</td>
					<td class="n"><b>${this.num(r.total)}</b></td></tr>`))}</div>`).join("")
			: `<div class="ugmc-empty">${__("No Project Manager holds material.")}</div>`;

		const siteRows = [];
		d.sites.forEach((s) => s.items.forEach((r, i) => siteRows.push(`<tr>${i === 0 ? `<td rowspan="${s.items.length}">${this.link("UG Site", s.ug_site)}
			<div class="ugmc-sub">${this.esc(s.job_id || "")} ${this.esc(s.node_name || "")}</div><div class="ugmc-sub">${this.esc(s.project_manager || "")} · ${this.esc(__(s.status || ""))}</div></td>` : ""}
			<td>${it(r)}</td><td class="n">${this.num(r.sent)}</td><td class="n">${this.num(r.consumed)}</td><td class="n r">${this.num(r.wastage)}</td>
			<td class="n">${this.num(r.back)}</td><td class="n o"><b>${this.num(r.at_site)}</b></td></tr>`)));
		const q4 = this.table([[__("Site")], [__("Material")], [__("Allocated"), 1], [__("Consumed"), 1], [__("Wastage"), 1],
			[__("Returned / Released"), 1], [__("Still at Site"), 1]], siteRows, __("No material sent to sites yet."));

		const q5 = this.table([[__("Material")], [__("Consumed"), 1], [__("Wastage"), 1], [__("Consumed + Wastage"), 1]],
			d.items.filter((r) => r.consumed || r.wastage).map((r) => `<tr><td>${it(r)}</td><td class="n"><b>${this.num(r.consumed)}</b></td>
				<td class="n r">${this.num(r.wastage)}</td><td class="n">${this.num(r.consumed + r.wastage)}</td></tr>`), __("Nothing consumed yet."));

		const q6 = this.table([[__("Material")], [__("Free with PMs"), 1], [__("In Warehouses"), 1]],
			d.items.filter((r) => r.with_pm || r.stores).map((r) => `<tr><td>${it(r)}</td><td class="n g"><b>${this.num(r.with_pm)}</b></td>
				<td class="n">${this.num(r.stores)}</td></tr>`), __("Nothing available."));

		const q7 = this.table([[__("Site")], [__("Project Manager")], [__("Material")], [__("Required"), 1], [__("From PM Stock"), 1], [__("To Issue from Store"), 1]],
			d.additional.map((r) => `<tr><td>${this.link("UG Site", r.ug_site)} <span class="ugmc-sub">${this.esc(r.job_id || "")}</span></td>
				<td>${this.esc(r.project_manager || "")}</td><td>${it(r)}</td><td class="n">${this.num(r.required)}</td>
				<td class="n g">${this.num(r.from_pm)}</td><td class="n b"><b>${this.num(r.from_store)}</b></td></tr>`), __("No open material requests."));

		const q8 = this.table([[__("Site")], [__("Project Manager")], [__("Site Status")], [__("Reco Status")], [__("Items still at site"), 1]],
			d.pending_reco.map((r) => `<tr><td>${this.link("UG Site", r.ug_site)} <span class="ugmc-sub">${this.esc(r.job_id || "")} ${this.esc(r.node_name || "")}</span></td>
				<td>${this.esc(r.project_manager || "")}</td><td>${this.esc(__(r.status || ""))}</td>
				<td><span class="indicator-pill ${r.reco === "Rework" ? "red" : r.reco === "Submitted" ? "blue" : "orange"}">${this.esc(__(r.reco))}</span></td>
				<td class="n">${r.at_site}</td></tr>`), __("No reconciliation pending."));

		this.$body.html(`
			<div class="ugmc-banner">${__("Outward is a transfer of custody, not consumption: material stays against its warehouse, Project Manager or site until it is used, returned or booked as wastage.")}</div>
			${this.card("∑", __("Material position at a glance"), strip)}
			<div class="ugmc-grid">
				${this.card(1, __("How much material has been received from Airtel?"), this.table([[__("Material")], [__("Received"), 1], [__("Opening"), 1]],
					d.items.filter((r) => r.received || r.opening).map((r) => `<tr><td>${it(r)}</td><td class="n"><b>${this.num(r.received)}</b></td>
						<td class="n">${this.num(r.opening)}</td></tr>`), __("No Inward yet.")), __("Inward against Airtel challans"))}
				${this.card(2, __("How much material is available in each warehouse? Total from both"), q2)}
			</div>
			${this.card(3, __("Which PM holds which material and in what quantity?"), q3, __("free in his warehouse + lying at his sites"))}
			${this.card(4, __("How much material has been allocated to each site?"), q4)}
			<div class="ugmc-grid">
				${this.card(5, __("How much material has actually been consumed?"), q5, __("Cable Laid + Consumption"))}
				${this.card(6, __("How much material is available for reuse?"), q6, __("released by PMs from finished sites"))}
			</div>
			${this.card(7, __("How much additional material needs to be issued?"), q7, __("open requests − PM's free stock"))}
			${this.card(8, __("Which sites have pending material reconciliation?"), q8)}`);
	}
}
