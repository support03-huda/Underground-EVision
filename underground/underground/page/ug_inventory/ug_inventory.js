// Last edited: 2026-11-24
// Copyright (c) 2026, huda and contributors
// Inventory: stock in each warehouse, material lying at sites and with vendors, what is on order,
// open material requests and the latest movements. Data: underground.inventory.get_dashboard.

const UGI_COLORS = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"];

frappe.pages["ug-inventory"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Inventory"), single_column: true });
	wrapper.ug_inventory = new UGInventory(page);
};

frappe.pages["ug-inventory"].on_page_show = function (wrapper) {
	if (wrapper.ug_inventory && wrapper.ug_inventory.loaded) wrapper.ug_inventory.refresh();
};

class UGInventory {
	constructor(page) {
		this.page = page;
		this.filters = {};
		// 2026-11-23: the Warehouse filter picks ERPNext warehouses once material runs on ERPNext Stock
		[["zone", __("Area"), "UG Zone"], ["item", __("Material"), "UG Material Item"], ["warehouse", __("Warehouse"), frappe.boot.ug_erp_stock ? "Warehouse" : "UG Warehouse"]]
			.forEach(([fieldname, label, options]) => this.page.add_field({
				fieldname, label, fieldtype: "Link", options,
				change: () => {
					const value = this.page.fields_dict[fieldname].get_value();
					if ((this.filters[fieldname] || "") === (value || "")) return;
					this.filters[fieldname] = value;
					this.refresh();
				},
			}));
		this.page.set_primary_action(__("Refresh"), () => this.refresh(), "refresh");
		this.page.add_inner_button(__("Stock Ledger"), () => frappe.set_route("query-report", "Material Inventory", { view: "Stock Ledger" }), __("Reports"));
		this.page.add_inner_button(__("Drum Balance"), () => frappe.set_route("query-report", "Material Inventory", { view: "Drum Balance" }), __("Reports"));
		this.page.add_inner_button(__("Vendor Material Reconciliation"), () => frappe.set_route("query-report", "Vendor Material Reconciliation"), __("Reports"));
		// 2026-11-23: on ERPNext Stock the New buttons open ERPNext's Stock Entry / Material Request
		if (frappe.boot.ug_erp_stock) {
			const entry = (type) => () => frappe.new_doc("Stock Entry", { stock_entry_type: type });
			this.page.add_inner_button(__("Inward (Material Receipt)"), entry("Material Receipt"), __("New"));
			this.page.add_inner_button(__("Outward (Challan)"), entry("Material Transfer"), __("New"));
			this.page.add_inner_button(__("Consumption / Damage"), entry("Material Issue"), __("New"));
			this.page.add_inner_button(__("Material Request"), () => frappe.new_doc("Material Request", { material_request_type: "Material Transfer" }), __("New"));
			this.page.add_inner_button(__("Stock Balance (ERPNext)"), () => frappe.set_route("query-report", "Stock Balance"), __("Reports"));
			// 2026-11-24: PM-wise material, Airtel dump milaan, and the uploads (opening stock, Airtel dump)
			this.page.add_inner_button(__("PM Material Ledger"), () => frappe.set_route("query-report", "PM Material Ledger"), __("Reports"));
			this.page.add_inner_button(__("Airtel Dump Reconciliation"), () => frappe.set_route("query-report", "Airtel Material Dump Reconciliation"), __("Reports"));
			// 2026-11-24: upload dialogs kept in this page itself (no dependency on a cached underground.js)
			this.page.add_inner_button(__("Opening Stock"), () => ugi_import_opening(() => this.refresh()), __("Import"));
			this.page.add_inner_button(__("Airtel Material Dump"), () => ugi_import_airtel_dump(), __("Import"));
		} else {
			this.page.add_inner_button(__("Stock Entry"), () => frappe.new_doc("UG Stock Entry"), __("New"));
			this.page.add_inner_button(__("Material Dispatch"), () => frappe.new_doc("UG Material Dispatch"), __("New"));
			this.page.add_inner_button(__("Material Order"), () => frappe.new_doc("UG Material Order"), __("New"));
		}
		this.$body = $('<div class="ugi"></div>').appendTo(this.page.main);
		this.refresh();
	}

	refresh() {
		return frappe.call({ method: "underground.inventory.get_dashboard", args: this.filters }).then(({ message }) => {
			this.data = message;
			this.loaded = true;
			this.render();
		});
	}

	esc(v) {
		return frappe.utils.escape_html(v == null ? "" : String(v));
	}

	num(v) {
		return flt(v || 0, 3).toLocaleString("en-IN", { maximumFractionDigits: 3 });
	}

	inr(v) {
		return format_currency(v || 0, "INR", 0);
	}

	card(title, body, note = "") {
		return `<div class="ugi-card"><div class="ugi-card-head"><div class="ugi-card-title">${this.esc(title)}</div>
			${note ? `<div class="ugi-card-note">${this.esc(note)}</div>` : ""}</div>${body}</div>`;
	}

	table(headers, rows, numeric = []) {
		if (!rows.length) return `<div class="ugi-empty">${__("Nothing to show.")}</div>`;
		return `<div class="ugi-table-wrap"><table class="ugi-table"><thead><tr>${headers.map((h, i) =>
			`<th class="${numeric.includes(i) ? "num" : ""}">${this.esc(h)}</th>`).join("")}</tr></thead>
			<tbody>${rows.map((r) => `<tr>${r.map((c, i) => `<td class="${numeric.includes(i) ? "num" : ""}">${c}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
	}

	link(doctype, name, label) {
		return `<a href="/app/${frappe.router.slug(doctype)}/${encodeURIComponent(name)}">${this.esc(label || name)}</a>`;
	}

	render() {
		const d = this.data;
		const items = d.items || [];
		const stats = [
			[__("Materials in stock"), items.filter((i) => i.warehouse > 0).length, __("items with warehouse stock")],
			[__("Sites holding material"), d.site_count || 0, __("sent and not yet used")],
			[__("Open requests"), (d.requests || []).length, __("requested / ordered")],
			[__("Negative stock"), (d.negative || []).length, __("check entries"), (d.negative || []).length ? "red" : ""],
			[__("Stock value in warehouses"), this.inr(d.value_warehouse), __("at material rates")],
			[__("Value lying at sites"), this.inr(d.value_sites), __("sent, not yet used")],
			[__("Low stock"), (d.low_stock || []).length, __("below minimum stock"), (d.low_stock || []).length ? "red" : ""],
			[__("To return"), (d.return_due || []).filter((r) => r.overdue).length, __("done sites still holding material"),
				(d.return_due || []).some((r) => r.overdue) ? "red" : ""],
		];
		this.$body.html(`
			<div class="ugi-grid">${stats.map(([label, value, sub, cls]) => `<div class="ugi-card ugi-stat ${cls || ""}">
				<div class="ugi-stat-label">${this.esc(label)}</div><div class="ugi-stat-value">${typeof value === "number" ? this.num(value) : value}</div>
				<div class="ugi-stat-sub">${this.esc(sub)}</div></div>`).join("")}</div>
			<div class="ugi-row">
				${this.card(__("Stock by material"), '<div class="ugi-chart" data-c="stock"></div>', __("warehouse / at sites / on order"))}
				${this.card(__("This month"), '<div class="ugi-chart" data-c="month"></div>', __("received / dispatched / used"))}
			</div>
			<div class="ugi-sites-chart"></div>
			${this.card(__("Material summary"), this.table(
				[__("Material"), __("Unit"), __("In Warehouses"), __("At Sites"), __("Total"), __("On Order"), __("Rate"), __("Value")],
				items.map((i) => [this.link("UG Material Item", i.item), this.esc(i.uom), this.num(i.warehouse), this.num(i.sites),
					`<b>${this.num(i.warehouse + i.sites)}</b>`, this.num(i.on_order), i.rate ? this.inr(i.rate) : "",
					i.value ? this.inr(i.value) : ""]),
				[2, 3, 4, 5, 6, 7]))}
			${(d.return_due || []).length || (d.low_stock || []).length ? `<div class="ugi-row">
				${this.card(__("Material to return"), this.table(
					[__("Site"), __("Vendor / Team"), __("Material"), __("Qty"), __("Value"), __("Done On"), __("Days")],
					(d.return_due || []).map((r) => [this.link("UG Site", r.site, r.node_id || r.site), this.esc(r.vendor || ""),
						this.esc(r.item), `${this.num(r.qty)} ${this.esc(r.uom || "")}`, r.value ? this.inr(r.value) : "",
						this.esc(frappe.datetime.str_to_user(r.done_on)),
						r.overdue ? `<span class="ugi-badge red">${r.days}</span>` : r.days]), [3, 4, 6]),
					__("sites completed / handed over, material not yet returned"))}
				${this.card(__("Low stock"), this.table([__("Material"), __("In Warehouses"), __("Minimum"), __("Short")],
					(d.low_stock || []).map((r) => [this.link("UG Material Item", r.item), `${this.num(r.stock)} ${this.esc(r.uom || "")}`,
						this.num(r.min_stock), `<span class="ugi-neg">${this.num(r.short)}</span>`]), [1, 2, 3]),
					__("set Minimum Stock on the Material"))}
			</div>` : ""}
			<div class="ugi-row">
				${this.card(__("Warehouse stock"), this.table([__("Warehouse"), __("Material"), __("Qty"), __("Unit")],
					(d.warehouses || []).map((r) => [this.esc(r.warehouse), this.esc(r.item),
						r.qty < 0 ? `<span class="ugi-neg">${this.num(r.qty)}</span>` : this.num(r.qty), this.esc(r.uom)]), [2]))}
				${this.card(__("With vendors"), this.table([__("Vendor / Team"), __("Material"), __("Qty"), __("Unit")],
					(d.vendors || []).map((r) => [this.esc(r.vendor), this.esc(r.item), this.num(r.qty), this.esc(r.uom)]), [2]),
					__("sent to their sites, not yet used"))}
			</div>
			${this.card(__("Material at sites"), this.table(
				[__("Site"), __("Node"), __("Vendor / Team"), __("Area"), __("Material"), __("Qty"), __("Unit"), ""],
				(d.sites || []).map((r) => [this.link("UG Site", r.site), this.esc(r.node_id || ""), this.esc(r.vendor || ""),
					this.esc(r.zone || ""), this.esc(r.item), r.qty < 0 ? `<span class="ugi-neg">${this.num(r.qty)}</span>` : this.num(r.qty),
					this.esc(r.uom), ["Completed", "Truncated"].includes(r.status) && r.qty > 0
						? `<span class="ugi-badge red">${__("Return due")}</span>` : ""]), [5]),
				__("largest first; a negative qty means more used than sent"))}
			${this.card(__("Cable drums"), this.table(
				[__("Drum No"), __("Material"), __("Received"), __("Laid"), __("Left on Drum"), __("Now At")],
				(d.drums || []).map((r) => [this.esc(r.cable_id), this.esc(r.item), this.num(r.received), this.num(r.laid),
					`<b>${this.num(r.balance)}</b>`, this.esc(r.location)]), [2, 3, 4]),
				__("drums with cable left; full list in Material Inventory Report > Drum Balance"))}
			<div class="ugi-row">
				${this.card(__("Open material requests"), this.table([__("Request"), __("Site"), __("Status"), __("Required By")],
					(d.requests || []).map((r) => [this.link(r.doctype || "UG Material Request", r.name), this.esc(r.node_id || r.ug_site),
						this.esc(__(r.status)), this.esc(r.required_by ? frappe.datetime.str_to_user(r.required_by) : "")])))}
				${this.card(__("Latest movements"), this.table([__("Date"), __("Type"), __("Material"), __("Qty"), __("Where"), __("Record")],
					(d.latest || []).map((r) => [this.esc(r.date ? frappe.datetime.str_to_user(r.date) : ""), this.esc(__(r.kind)),
						this.esc(r.item), this.num(r.qty), this.esc(r.where || ""), this.link(r.voucher_type, r.voucher_no)]), [3]))}
			</div>
			${(d.negative || []).length ? this.card(__("Negative stock"), this.table([__("Warehouse"), __("Material"), __("Qty"), __("Unit")],
				d.negative.map((r) => [this.esc(r.warehouse), this.esc(r.item), `<span class="ugi-neg">${this.num(r.qty)}</span>`, this.esc(r.uom)]), [2]),
				__("more sent out than came in: enter the Opening Stock or fix the entries")) : ""}
		`);
		this.render_charts();
	}

	render_charts() {
		const d = this.data;
		const items = d.items || [];
		const $c = (n) => this.$body.find(`.ugi-chart[data-c="${n}"]`);
		if (items.length) {
			this.chart($c("stock"), {
				type: "bar",
				data: { labels: items.map((i) => i.item), datasets: [
					{ name: __("In Warehouses"), values: items.map((i) => Math.max(i.warehouse, 0)) },
					{ name: __("At Sites"), values: items.map((i) => Math.max(i.sites, 0)) },
					{ name: __("On Order"), values: items.map((i) => i.on_order || 0) },
				] },
				colors: UGI_COLORS.slice(0, 3),
				barOptions: { stacked: 1, spaceRatio: 0.45 },
				axisOptions: { xAxisMode: "tick" },
			});
		} else $c("stock").html(`<div class="ugi-empty">${__("No stock yet.")}</div>`);

		const m = d.month || {};
		const names = [...new Set(Object.keys(m.received || {}).concat(Object.keys(m.dispatched || {}), Object.keys(m.consumed || {})))].sort();
		if (names.length) {
			this.chart($c("month"), {
				type: "bar",
				data: { labels: names, datasets: [
					{ name: __("Received"), values: names.map((n) => (m.received || {})[n] || 0) },
					{ name: __("Dispatched"), values: names.map((n) => (m.dispatched || {})[n] || 0) },
					{ name: __("Used"), values: names.map((n) => (m.consumed || {})[n] || 0) },
				] },
				colors: [UGI_COLORS[2], UGI_COLORS[0], UGI_COLORS[1]],
				barOptions: { spaceRatio: 0.4 },
				axisOptions: { xAxisMode: "tick" },
			});
		} else $c("month").html(`<div class="ugi-empty">${__("No movement this month.")}</div>`);

		// One material picked: which sites hold the most of it.
		const $sites = this.$body.find(".ugi-sites-chart");
		const rows = (d.sites || []).filter((r) => r.qty > 0).slice(0, 15);
		if (this.filters.item && rows.length) {
			$sites.html(this.card(__("Sites holding {0}", [this.filters.item]), '<div class="ugi-chart" data-c="sites"></div>', __("top 15")));
			this.chart($sites.find(".ugi-chart"), {
				type: "bar",
				data: { labels: rows.map((r) => r.node_id || r.site), datasets: [{ name: `${this.filters.item} (${rows[0].uom || ""})`, values: rows.map((r) => r.qty) }] },
				colors: [UGI_COLORS[0]],
				barOptions: { spaceRatio: 0.4 },
				axisOptions: { xAxisMode: "tick" },
			});
		} else $sites.empty();
	}

	chart($el, options) {
		if (!$el.length || !frappe.Chart) return;
		try {
			new frappe.Chart($el[0], Object.assign({ height: 240, animate: 1, truncateLegends: 1 }, options));
			this.add_download($el, options);
		} catch (e) {
			$el.html(`<div class="ugi-empty">${__("No data.")}</div>`);
		}
	}

	add_download($el, options) {
		if (!window.ug_can_download) return;
		const $head = $el.closest(".ugi-card").find(".ugi-card-head").first();
		const title = $head.find(".ugi-card-title").text().trim();
		const data = options.data || {};
		const kind = options.type === "bar" && options.barOptions && options.barOptions.stacked ? "stacked" : (options.type === "line" ? "line" : "bar");
		const series = (data.datasets || []).map((ds) => ({ name: ds.name || title, values: ds.values || [] }));
		window.ug_can_download().then((allowed) => {
			if (!allowed) return;
			const $menu = $(`<div class="dropdown ugi-dl">
				<button class="btn btn-xs btn-default dropdown-toggle" data-toggle="dropdown" title="${this.esc(__("Download chart"))}">
					${frappe.utils.icon("download", "xs", "", "", "", true)}</button>
				<div class="dropdown-menu dropdown-menu-right">
					<a class="dropdown-item" data-fmt="png">${__("Image (PNG)")}</a>
					<a class="dropdown-item" data-fmt="pdf">${__("PDF")}</a>
					<a class="dropdown-item" data-fmt="xlsx">${__("Excel (with chart)")}</a>
				</div></div>`).appendTo($head);
			$menu.on("click", "[data-fmt]", (e) => {
				e.preventDefault();
				const scope = Object.values(this.filters).filter(Boolean).join(", ");
				window.ug_download({ title, chart_type: kind, labels: data.labels || [], series, scope: scope || null },
					e.currentTarget.dataset.fmt, "underground.report_maker.chart_download");
			});
		});
	}
}

// 2026-11-24: Import dialogs (Airtel material dump, opening stock) - same as in underground.js, kept here so the
// buttons work even when the browser still holds an old underground.js
function ugi_import_airtel_dump (done) {
	const d = new frappe.ui.Dialog({
		title: __("Import Airtel Material Dump"),
		fields: [{ fieldname: "file", fieldtype: "Attach", label: __("Airtel dump (Excel)"), reqd: 1 }],
		primary_action_label: __("Import"),
		primary_action({ file }) {
			frappe.call({ method: "underground.challan.import_airtel_dump", args: { file_url: file }, freeze: true,
				freeze_message: __("Reading the Airtel dump...") }).then(({ message: r }) => {
				d.hide();
				frappe.msgprint({ title: __("Airtel Dump"), indicator: "green", message:
					__("Sheet {0}: {1} rows added, {2} already there.", [r.sheet, r.added, r.skipped])
					+ (r.unknown_items ? "<br>" + __("{0} rows have an Airtel item code that is on no material (set it as Material Code).", [r.unknown_items]) : "") });
				done && done(r);
			});
		},
	});
	d.show();
}

function ugi_import_opening (done) {
	const d = new frappe.ui.Dialog({
		title: __("Import Opening Stock"),
		fields: [
			{ fieldname: "file", fieldtype: "Attach", label: __("File (CSV / Excel): Warehouse, Item, Qty, Drum / Cable ID, VLC"), reqd: 1 },
			{ fieldname: "posting_date", fieldtype: "Date", label: __("Stock As On"), default: frappe.datetime.get_today(), reqd: 1 },
		],
		primary_action_label: __("Import"),
		primary_action({ file, posting_date }) {
			frappe.call({ method: "underground.challan.import_opening", args: { file_url: file, posting_date }, freeze: true,
				freeze_message: __("Making opening stock entries...") }).then(({ message: r }) => {
				d.hide();
				frappe.msgprint({ title: __("Opening Stock"), indicator: r.problems.length ? "orange" : "green", message:
					r.made.map((m) => `<a href="/app/stock-entry/${encodeURIComponent(m.name)}">${frappe.utils.escape_html(m.name)}</a>: `
						+ `${frappe.utils.escape_html(m.warehouse)} (${__("{0} rows", [m.rows])})`).join("<br>")
					+ (r.problems.length ? "<br><br><b>" + __("Skipped") + "</b><br>" + r.problems.map(frappe.utils.escape_html).join("<br>") : "") });
				done && done(r);
			});
		},
	});
	d.show();
}
