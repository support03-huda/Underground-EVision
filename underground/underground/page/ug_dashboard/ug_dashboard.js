// Last edited: 2026-12-28  (Supervisor filter removed - no supervisor in UG; 2026-12-19: tabs by role from the server (show.tabs); ?tab= opens a tab - role home pages; money / ROW money / Finance tab only for the dashboard money roles; Finance chart crash fixed; 2026-12-15: ROW tab money cards: budget / paid / pending / available / approvals; 2026-12-14: PM / supervisor filters by the Employee's UG Designation; Project Manager links to Employee; ROW tab and To do from the sites' ROW tables - ROW Application removed; 2026-12-11: map loads Leaflet first (live fix); "Welcome, <user name>" in the hero (user); built to the user's dashboard design: hero with route line and T&D ring, pill tabs, labelled
// filters, tinted KPI / attention cards, empty panels, SVG weekly progress, compact To do; colours from UG Settings ->
// Dashboard Look; no day limits in code; 2026-12-01: satellite labels from Esri)
// Copyright (c) 2026, huda and contributors
// UG Dashboard in a Frappe UI look: tabs (Overview / Map / ROW / Finance / Areas), stat cards, charts,
// lists of what needs attention, a map of every site coloured by health and an area-wise table.
// Data: underground.dashboard.get_data. Each tab renders the first time it is shown, so charts and
// the map always get a real width.

// 2026-12-11: chart colours by name from UG Settings -> Dashboard Look (none in code; unset = the chart's own)
const UGD_COLORS = new Proxy({}, { get: (_t, name) => (window.ug_theme_colour && window.ug_theme_colour(name)) || undefined });
const UGD_TABS = [
	["overview", __("Overview"), "layout-dashboard"],
	["map", __("Map"), "map"],
	["row", __("ROW"), "file-check"],
	["finance", __("Finance"), "wallet"],
	["areas", __("Areas"), "layers"],
];
const UGD_TAB_KEY = "ugd_tab";

frappe.pages["ug-dashboard"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("UG Dashboard"), single_column: true });
	wrapper.ug_dashboard = new UGDashboard(page);
};

frappe.pages["ug-dashboard"].on_page_show = function (wrapper) {
	if (wrapper.ug_dashboard && wrapper.ug_dashboard.loaded) {
		wrapper.ug_dashboard.take_route_tab();  // 2026-12-19: a link with ?tab= opens that tab
		wrapper.ug_dashboard.refresh();
	}
};

class UGDashboard {
	constructor(page) {
		this.page = page;
		this.filters = {};
		this.rendered = {};
		this.tab = this.saved_tab();
		this.take_route_tab();  // 2026-12-19: ?tab=finance (role home page) wins over the last tab used
		// 2026-12-11: design - New UG Site is the main button; Report Maker and Refresh beside it
		this.page.set_primary_action(__("New UG Site"), () => frappe.new_doc("UG Site"), "add");
		this.page.add_inner_button(__("Report Maker"), () => frappe.set_route("ug-report-maker"));
		this.page.set_secondary_action(__("Refresh"), () => this.refresh(), "refresh");
		this.$body = $(`<div class="ugd">
			<section class="ugd-hero"></section>
			<nav class="ugd-tabs" aria-label="${__("Sections")}">${UGD_TABS.map(([key, label, icon]) =>
				`<button type="button" class="ugd-tab-btn" data-tab="${key}">${this.icon(icon)}<span>${label}</span></button>`).join("")}</nav>
			<section class="ugd-filters" aria-label="${__("Filters")}"></section>
			<div class="ugd-scope"></div>
			${UGD_TABS.map(([key]) => `<div class="ugd-tab" data-tab="${key}"></div>`).join("")}
		</div>`).appendTo(this.page.main);
		this.make_filters();
		this.$body.find(".ugd-tab-btn").on("click", (e) => this.show_tab($(e.currentTarget).data("tab")));
		this.$body.find(`.ugd-tab[data-tab="${this.tab}"]`).html(this.skeleton());
		this.mark_tab();
		this.refresh();
	}

	make_filters() {
		[
			["zone", __("Area"), "UG Zone", null, __("All areas")],
			["work_type", __("Work type"), "UG Work Type", null, __("All work types")],
			["project_manager", __("Project manager"), "Employee", "Project Manager", __("All managers")],
			// 2026-12-28: user - "there is no supervisor in UG": Supervisor filter removed
		].forEach(([fieldname, label, options, designation, placeholder]) => {
			// 2026-12-11: design - the filters sit in the page as labelled fields, not in the toolbar
			const $cell = $(`<div class="ugd-filter"></div>`).appendTo(this.$body.find(".ugd-filters"));
			const control = frappe.ui.form.make_control({
				parent: $cell,
				df: {
					fieldname, label, fieldtype: "Link", options, placeholder,
					get_query: designation ? () => ({ query: "underground.employee.pick_employee", filters: { ug_designation: designation } }) : null, // 2026-12-14: Employee's UG Designation (UG roles have no Employee read)
					change: () => {
						const value = control.get_value();
						if ((this.filters[fieldname] || "") === (value || "")) return;
						this.filters[fieldname] = value;
						this.refresh();
					},
				},
				render_input: true,
			});
		});
	}

	refresh() {
		return frappe.call({ method: "underground.dashboard.get_data", args: this.filters }).then(({ message }) => {
			this.data = message;
			this.loaded = true;
			this.rendered = {};
			// 2026-12-19: role-based dashboard - only the tabs the server allows (UG Settings -> Dashboard: See ... Tab)
			const show = message.show || {};
			const tabs = show.tabs || ["overview"];  // 2026-12-19: allowed tab keys, in order
			this.$body.find(".ugd-tab-btn").each((_i, el) => $(el).toggle(tabs.includes($(el).data("tab"))));
			if (!tabs.includes(this.tab)) this.tab = tabs[0];  // 2026-12-19: a saved / linked tab not allowed falls back
			this.render_head();
			this.show_tab(this.tab);
		});
	}

	// ------------------------------------------------------------ tabs
	take_route_tab() {
		// 2026-12-19: /app/ug-dashboard?tab=finance -> Frappe puts ?tab= in route_options; used once, then cleared
		const tab = (frappe.route_options || {}).tab;
		if (tab && UGD_TABS.some(([key]) => key === tab)) this.tab = tab;
		if (tab) frappe.route_options = null;
	}

	saved_tab() {
		try {
			const t = localStorage.getItem(UGD_TAB_KEY);
			if (UGD_TABS.some(([key]) => key === t)) return t;
		} catch (e) {
			// storage blocked: fall back to Overview
		}
		return "overview";
	}

	mark_tab() {
		this.$body.find(".ugd-tab-btn").each((_i, el) => $(el).toggleClass("active", $(el).data("tab") === this.tab));
		this.$body.find(".ugd-tab").each((_i, el) => $(el).toggle($(el).data("tab") === this.tab));
	}

	show_tab(tab) {
		this.tab = tab;
		try {
			localStorage.setItem(UGD_TAB_KEY, tab);
		} catch (e) {
			// ignore
		}
		this.mark_tab();
		if (!this.data || this.rendered[tab]) {
			if (tab === "map" && this.map) setTimeout(() => this.map.invalidateSize(), 50);
			return;
		}
		this.rendered[tab] = true;
		const $tab = this.$body.find(`.ugd-tab[data-tab="${tab}"]`);
		this[`render_${tab}`]($tab, this.data);
	}

	// ------------------------------------------------------------ helpers
	esc(v) {
		return frappe.utils.escape_html(v == null ? "" : String(v));
	}

	icon(name, size = "sm") {
		return frappe.utils.icon(name, size, "", "", "", true);
	}

	inr(value) {
		const v = Number(value) || 0;
		const abs = Math.abs(v);
		if (abs >= 1e7) return `₹${(v / 1e7).toFixed(2)} Cr`;
		if (abs >= 1e5) return `₹${(v / 1e5).toFixed(2)} L`;
		return `₹${format_number(v, null, 0)}`;
	}

	num(v, decimals = 0) {
		return format_number(Number(v) || 0, null, decimals);
	}

	pct(part, whole) {
		return whole ? Math.min(100, Math.round((part / whole) * 100)) : 0;
	}

	site_list(filters) {
		frappe.set_route("List", "UG Site", Object.assign({}, this.data.filters, filters));
	}

	skeleton() {
		return `<div class="ugd-grid">${'<div class="ugd-card ugd-skel"></div>'.repeat(4)}</div>`;
	}

	card(title, body, note = "", cls = "") {
		return `<div class="ugd-card ${cls}">
			<div class="ugd-card-head"><div class="ugd-card-title">${this.esc(title)}</div>
				${note ? `<div class="ugd-card-note">${this.esc(note)}</div>` : ""}</div>
			${body}</div>`;
	}

	badge(text, color = "gray") {
		return `<span class="ugd-badge ${color}">${this.esc(text)}</span>`;
	}

	empty(text) {
		return `<div class="ugd-empty">${this.icon("inbox", "md")}<span>${this.esc(text || __("No data yet."))}</span></div>`;
	}

	// 2026-12-11: user's design - hero card: date tag, T&D headline, attention line, chips, a route line and the T&D ring
	attention_count(k) {
		return ["stage_overdue", "past_limit", "row_pending", "open_pp"].reduce((a, f) => a + (Number(k[f]) || 0), 0);
	}

	render_head() {
		const k = this.data.kpis;
		const today = moment(frappe.datetime.get_today()).format("ddd, D MMM YYYY");
		const done = this.pct(k.td_done_km, k.td_scope_km);
		const left = Math.max(0, (Number(k.td_scope_km) || 0) - (Number(k.td_done_km) || 0));
		const need = this.attention_count(k);
		const lim = this.data.limit_day;
		const near = Number(k.past_overdue) || 0;
		const r = 56, len = 2 * Math.PI * r;
		const title = !k.td_scope_km ? __("No trenching scope yet")
			: done >= 100 ? __("Trenching is done") : __("Trenching is {0}% done", [done]);
		const sub = [
			k.td_scope_km ? __("{0} of {1} km is trenched and ducted.", [this.num(k.td_done_km, 2), this.num(k.td_scope_km, 2)]) : "",
			need ? __("{0} items need attention", [need]) : __("Nothing needs attention today"),
			near ? __("and {0} sites are close to the {1}-day PO-to-handover limit.", [near, lim])
				: __("and no site is close to the {0}-day PO-to-handover limit.", [lim]),
		];
		this.$body.find(".ugd-hero").html(`
			<svg class="ugd-route" viewBox="0 0 1200 90" preserveAspectRatio="none" aria-hidden="true">
				<path class="ugd-route-all" d="M0 70 C 200 40, 380 85, 600 55 S 1000 30, 1200 50"></path>
				<path class="ugd-route-done" pathLength="100" stroke-dasharray="${done} 100" d="M0 70 C 200 40, 380 85, 600 55 S 1000 30, 1200 50"></path>
				<circle class="ugd-route-dot" r="5" cx="0" cy="70"></circle>
			</svg>
			<div class="ugd-hero-text">
				<div class="ugd-hero-tag"><i></i>${this.esc(__("Underground cabling"))} · ${this.esc(today)}</div>
				<div class="ugd-hero-welcome">${__("Welcome, {0}", [this.esc(frappe.session.user_fullname || frappe.session.user)])}</div>
				<h1 class="ugd-hero-title">${this.esc(title)}</h1>
				<p class="ugd-hero-sub">${this.esc(sub[0])} ${this.esc(sub[1])}, ${this.esc(sub[2])}</p>
				<div class="ugd-hero-chips">
					<span class="ugd-hero-chip">${__("PO to handover: {0} days", [lim])}</span>
					<span class="ugd-hero-chip ${need ? "warn" : "good"}">${__("{0} items need attention", [need])}</span>
				</div>
			</div>
			<div class="ugd-ring-card">
				<svg width="140" height="140" viewBox="0 0 140 140" role="img" aria-label="${this.esc(__("Trenching {0}% complete", [done]))}">
					<defs><linearGradient id="ugd-ring-grad" x1="0" y1="0" x2="1" y2="1">
						<stop offset="0" class="ugd-ring-s1"></stop><stop offset="1" class="ugd-ring-s2"></stop></linearGradient></defs>
					<circle class="ugd-ring-bg" cx="70" cy="70" r="${r}"></circle>
					<circle class="ugd-ring-fg" cx="70" cy="70" r="${r}" stroke-dasharray="${(len * done) / 100} ${len}" transform="rotate(-90 70 70)"></circle>
					<text x="70" y="78" text-anchor="middle" class="ugd-ring-txt">${done}%</text>
				</svg>
				<div>
					<div class="ugd-ring-label">${__("Trenching & Ducting")}</div>
					<div class="ugd-ring-val">${this.num(k.td_done_km, 2)} <span>/ ${this.num(k.td_scope_km, 2)} km</span></div>
					${left > 0 ? `<div class="ugd-ring-left">${__("{0} km to go", [this.num(left, 2)])}</div>` : ""}
				</div>
			</div>`);
		// the amber dot sits where the done part of the route line ends
		const path = this.$body.find(".ugd-route-done")[0];
		if (path && path.getTotalLength) {
			const p = path.getPointAtLength((path.getTotalLength() * done) / 100);
			$(this.$body.find(".ugd-route-dot")[0]).attr({ cx: p.x, cy: p.y });
		}
		const scope = Object.values(this.data.filters).filter(Boolean);
		this.$body.find(".ugd-scope").html(scope.length
			? `<span>${__("Filtered by")}</span> ${scope.map((s) => this.badge(s, "blue")).join(" ")}` : "");
	}

	// 2026-12-11: user's design - an empty panel: icon box, bold line and a hint (or an empty ring for the donut)
	empty_panel(title, hint, icon, ring) {
		return `<div class="ugd-empty-panel">
			${ring ? `<svg width="96" height="96" viewBox="0 0 96 96" aria-hidden="true"><circle class="ugd-empty-ring" cx="48" cy="48" r="36"></circle></svg>`
				: `<div class="ugd-empty-icon">${this.icon(icon, "md")}</div>`}
			<div class="ugd-empty-title">${this.esc(title)}</div>
			<div class="ugd-empty-hint">${this.esc(hint)}</div></div>`;
	}

	// ------------------------------------------------------------ overview
	render_overview($tab, d) {
		const k = d.kpis;
		const od = d.overdue_day;
		const lim = d.limit_day;
		// 2026-12-11: user's design - KPI colours teal / cyan / green / amber
		const stats = [
			[__("Total sites"), k.total, "map-pin", "teal", {}],
			[__("Active"), k.active, "play", "cyan", { final_ug_status: "Active" }],
			[__("Completed"), k.completed, "check", "green", { final_ug_status: "Completed" }],
			[__("Avg. ageing"), `${this.num(k.avg_ageing)}<small>${__("days")}</small>`, "hourglass", "amber", null],
		];
		const alerts = [
			[__("In execution"), k.in_execution, __("released to the field"), "arrow-right", "cyan",
				{ final_ug_status: "Active", execution_release_date: ["is", "set"] }],
			[__("Stage overdue"), k.stage_overdue, __("past the stage SLA"), "clock", "amber",
				{ final_ug_status: "Active", stage_overdue: 1 }],
			[__("Past {0} days", [od]), k.past_overdue, __("close to the limit"), "flame", "orange",
				{ final_ug_status: "Active", site_ageing: [">", od] }],
			[__("Past {0} days", [lim]), k.past_limit, __("over the limit"), "triangle-alert", "red",
				{ final_ug_status: "Active", site_ageing: [">", lim] }],
			[__("Waiting on ROW"), k.row_pending, __("pending / rejected"), "file-text", "violet",
				{ final_ug_status: "Active", row_overall_status: ["in", ["Pending", "Rejected"]] }],
			[__("Open punch points"), k.open_pp, __("on active sites"), "list", "pink", null,
				() => frappe.set_route("List", "UG Punch Point", { status: ["!=", "Closed"] })],
			[__("Billing ready"), k.billing_ready, __("not billed yet"), "receipt", "green",
				{ billing_ready: 1, billing_status: "Pending" }],
		];

		const need = this.attention_count(k);
		$tab.html(`
			<div class="ugd-kpis"></div>
			<div class="ugd-card ugd-attn">
				<div class="ugd-card-head"><div class="ugd-card-title big">${__("Needs attention")}</div>
					${this.badge(need ? __("{0} items", [need]) : __("All clear"), need ? "orange" : "green")}</div>
				<div class="ugd-alerts"></div>
			</div>
			<div class="ugd-row">
				${this.card(__("Active sites by stage"), '<div class="ugd-chart" data-c="stage"></div>', __("Red = stage overdue"))}
				${this.card(__("Site ageing"), '<div class="ugd-chart" data-c="ageing"></div>', __("Days since PO"))}
			</div>
			<div class="ugd-row wide">
				<div class="ugd-card ugd-progress-card">
					<div class="ugd-card-head"><div class="ugd-card-title big">${__("Weekly progress")} <span class="ugd-unit">km</span></div>
						<div class="ugd-legend-inline">
							<span><i class="ugd-key-bar"></i>${__("T&D")}</span>
							<span><i class="ugd-key-line"></i>${__("Cable blowing")}</span>
							<span class="ugd-card-note">${__("Last 12 weeks")}</span>
						</div></div>
					<div class="ugd-chart" data-c="progress"></div>
				</div>
				${this.card(__("Work type"), '<div class="ugd-chart" data-c="type"></div>', __("Active sites"))}
			</div>
			<div class="ugd-section-title">${__("To do")}</div>
			<div class="ugd-lists"></div>
		`);

		const $stats = $tab.find(".ugd-kpis");
		stats.forEach(([label, value, icon, color, filters]) => {
			$(`<div class="ugd-card ugd-stat tint ${color} ${filters ? "link" : ""}">
				<div class="ugd-stat-icon">${this.icon(icon, "md")}</div>
				<div><div class="ugd-stat-label">${this.esc(label)}</div>
				<div class="ugd-stat-value">${typeof value === "number" ? this.num(value) : value}</div></div>
			</div>`).on("click", () => filters && this.site_list(filters)).appendTo($stats);
		});

		const $alerts = $tab.find(".ugd-alerts");
		alerts.forEach(([label, value, sub, icon, color, filters, action]) => {
			$(`<div class="ugd-card ugd-alert tint top ${color} link">
				<div class="ugd-alert-top"><span class="ugd-alert-label">${this.esc(label)}</span>
					<span class="ugd-dot-icon">${this.icon(icon, "sm")}</span></div>
				<div class="ugd-alert-value">${this.num(value)}</div>
				<div class="ugd-alert-sub">${this.esc(sub)}</div>
			</div>`).on("click", () => (action ? action() : this.site_list(filters))).appendTo($alerts);
		});

		this.render_charts($tab, d);
		this.render_lists($tab.find(".ugd-lists"), d.attention, od);
	}

	chart($el, options) {
		if (!$el.length || !frappe.Chart) return;
		try {
			new frappe.Chart($el[0], Object.assign({ height: 240, animate: 1, truncateLegends: 1 }, options));
			this.add_chart_download($el, options);
		} catch (e) {
			$el.html(this.empty());
		}
	}

	// A download menu (PNG / PDF / Excel with a chart) in the chart card's header.
	add_chart_download($el, options) {
		const $head = $el.closest(".ugd-card").find(".ugd-card-head").first();
		if (!$head.length) return;
		const title = $head.find(".ugd-card-title").clone().children().remove().end().text().trim();
		const kind = { bar: options.barOptions && options.barOptions.stacked ? "stacked" : "bar", "axis-mixed": "bar",
			line: "line", pie: "pie", donut: "donut", percentage: "pie" }[options.type] || "bar";
		const data = options.data || {};
		const series = (data.datasets || []).map((ds) => ({ name: ds.name || title, values: ds.values || [] }));
		window.ug_can_download().then((allowed) => {
			if (!allowed) return;
			const $menu = $(`<div class="dropdown ugd-dl">
				<button class="btn btn-xs btn-default dropdown-toggle" data-toggle="dropdown" title="${this.esc(__("Download chart"))}">
					${this.icon("download", "xs")}</button>
				<div class="dropdown-menu dropdown-menu-right">
					<a class="dropdown-item" data-fmt="png">${__("Image (PNG)")}</a>
					<a class="dropdown-item" data-fmt="pdf">${__("PDF")}</a>
					<a class="dropdown-item" data-fmt="xlsx">${__("Excel (with chart)")}</a>
				</div></div>`).appendTo($head);
			$menu.on("click", "[data-fmt]", (e) => {
				e.preventDefault();
				const scope = Object.values(this.filters || {}).filter(Boolean).join(", ");
				window.ug_download({ title, chart_type: kind, labels: data.labels || [], series, scope: scope || null },
					e.currentTarget.dataset.fmt, "underground.report_maker.chart_download");
			});
		});
	}

	// 2026-12-11: user's design - weekly progress drawn as SVG: gradient T&D bars with the value on top, cable blowing
	// as a line with a light fill, the best week's date in bold. Colours are the --ug-* variables (UG Settings).
	progress_svg(p) {
		const W = 760, H = 230, x0 = 40, x1 = 740, y0 = 20, y1 = 190;
		const n = p.labels.length;
		const top = Math.max(...p.td.map(Number), ...p.blowing.map(Number), 0);
		const step = Math.pow(10, Math.floor(Math.log10(top || 1)));
		const nice = [1, 2, 2.5, 5, 10].map((m) => m * step).find((v) => v >= top) || top;
		const slot = (x1 - x0) / n;
		const bw = Math.min(44, slot * 0.75);
		const cx = (i) => x0 + slot * (i + 0.5);
		const cy = (v) => y1 - ((Number(v) || 0) / nice) * (y1 - y0);
		const fmt = (v) => String(Number(v.toFixed(2)));
		const best = p.td.map(Number).indexOf(Math.max(...p.td.map(Number)));
		const ticks = [0, 1, 2, 3, 4].map((i) => (nice * (4 - i)) / 4);
		const pts = p.blowing.map((v, i) => `${cx(i)},${cy(v)}`);
		return `<svg class="ugd-prog" viewBox="0 0 ${W} ${H}" width="100%" role="img"
				aria-label="${this.esc(__("Weekly progress, last 12 weeks"))}">
			<defs><linearGradient id="ugd-bar-grad" x1="0" y1="0" x2="0" y2="1">
				<stop offset="0" class="ugd-bar-s1"></stop><stop offset="1" class="ugd-bar-s2"></stop></linearGradient></defs>
			${ticks.map((t, i) => `<line class="ugd-grid-line ${i === 4 ? "base" : ""}" x1="${x0}" x2="${x1}" y1="${cy(t)}" y2="${cy(t)}"></line>
				<text class="ugd-axis" x="${x0 - 8}" y="${cy(t) + 4}" text-anchor="end">${fmt(t)}</text>`).join("")}
			${p.td.map((v, i) => (Number(v) ? `<rect class="ugd-bar-rect" x="${cx(i) - bw / 2}" y="${cy(v)}" width="${bw}"
				height="${y1 - cy(v)}" rx="${Math.min(10, bw / 4)}"><title>${this.esc(p.labels[i])}: ${fmt(Number(v))} km</title></rect>
				<text class="ugd-bar-val" x="${cx(i)}" y="${cy(v) - 8}" text-anchor="middle">${fmt(Number(v))}</text>` : "")).join("")}
			<path class="ugd-line-fill" d="M${cx(0)} ${y1} L${pts.join(" L")} L${cx(n - 1)} ${y1} Z"></path>
			<polyline class="ugd-line" points="${pts.join(" ")}"></polyline>
			${p.blowing.map((v, i) => (Number(v) ? `<circle class="ugd-line-dot" cx="${cx(i)}" cy="${cy(v)}" r="5">
				<title>${this.esc(p.labels[i])}: ${fmt(Number(v))} km</title></circle>` : "")).join("")}
			${p.labels.map((l, i) => `<text class="ugd-axis ${i === best && Number(p.td[i]) ? "best" : ""}" x="${cx(i)}" y="${H - 18}"
				text-anchor="middle">${this.esc(l)}</text>`).join("")}
		</svg>`;
	}

	render_charts($tab, d) {
		const short = (s) => (s || "").replace(/^\d+ - /, "");
		const $c = (name) => $tab.find(`.ugd-chart[data-c="${name}"]`);
		if (d.stages.on_time.concat(d.stages.overdue).some(Boolean)) {
			this.chart($c("stage"), {
				type: "bar",
				data: { labels: d.stages.labels.map(short), datasets: [
					{ name: __("On time"), values: d.stages.on_time },
					{ name: __("Overdue"), values: d.stages.overdue },
				] },
				colors: [UGD_COLORS.blue, UGD_COLORS.red],
				barOptions: { stacked: 1, spaceRatio: 0.45 },
				axisOptions: { xIsSeries: 0, xAxisMode: "tick" },
			});
		} else $c("stage").html(this.empty_panel(__("No active sites yet"),
			__("Each active site appears here under its current stage."), "chart-column"));

		if (d.ageing.values.some(Boolean)) {
			this.chart($c("ageing"), {
				type: "bar",
				data: { labels: d.ageing.labels, datasets: [{ name: __("Sites"), values: d.ageing.values }] },
				colors: [UGD_COLORS.violet],
				barOptions: { spaceRatio: 0.4 },
				axisOptions: { xAxisMode: "tick" },
			});
			$c("ageing").after(`<div class="ugd-chart-foot">${this.badge(__("Overdue after {0} days", [d.overdue_day]), "orange")}
				${this.badge(__("Limit {0} days", [d.limit_day]), "red")}</div>`);
		} else $c("ageing").html(this.empty_panel(__("No sites to age yet"),
			__("Sites are grouped by days since PO, against the {0}-day limit.", [d.limit_day]), "clock"));

		const prog = d.progress;
		if (prog.td.concat(prog.blowing).some((v) => Number(v))) {
			$c("progress").html(this.progress_svg(prog));
			this.add_chart_download($c("progress"), { type: "axis-mixed", data: { labels: prog.labels, datasets: [
				{ name: __("T&D"), values: prog.td }, { name: __("Cable blowing"), values: prog.blowing }] } });
		} else $c("progress").html(this.empty_panel(__("No progress yet"),
			__("Daily progress of the last 12 weeks shows here, week by week."), "trending-up"));

		if (d.work_types.values.length) {
			this.chart($c("type"), {
				type: "donut",
				data: { labels: d.work_types.labels, datasets: [{ values: d.work_types.values }] },
				colors: [UGD_COLORS.blue, UGD_COLORS.teal, UGD_COLORS.amber, UGD_COLORS.violet, UGD_COLORS.green, UGD_COLORS.pink, UGD_COLORS.gray],
			});
		} else $c("type").html(this.empty_panel(__("No active sites"),
			__("The split by work type appears once a site is active."), "", true));
	}

	list_html(rows, right) {
		// 2026-12-11: design - an empty list is one green "Nothing pending" line
		if (!rows || !rows.length) return `<div class="ugd-none">${this.icon("check", "sm")}${__("Nothing pending")}</div>`;
		return `<div class="ugd-list">${rows.map((r, i) => `
			<div class="ugd-list-row" data-i="${i}">
				<div class="ugd-avatar">${this.esc((r.label || "?").slice(0, 2).toUpperCase())}</div>
				<div class="ugd-list-main"><div class="ugd-list-title">${this.esc(r.label)}</div>
					<div class="ugd-list-sub">${this.esc(r.detail || "")}</div></div>
				${right(r)}
			</div>`).join("")}</div>`;
	}

	render_lists($wrap, a, od) {
		const date = (v) => (v ? frappe.datetime.str_to_user(v) : "");
		// 2026-12-11: user's design - five compact To do cards in a row, each with a tinted icon box
		const panels = [
			[__("My approvals"), a.my_approvals, (r) => this.badge(__(r.status), "orange"),
				(r) => frappe.set_route("Form", "UG Site", r.name), "", "shield-check", "blue"],
			[__("Longest-running sites"), a.late_sites,
				(r) => this.badge(`${r.days} ${__("days")}`, r.days > od ? "red" : "orange"),
				(r) => frappe.set_route("Form", "UG Site", r.name), "", "hourglass", "amber"],
			// 2026-12-12: ROW Application removed - demand notes received on the ROW tables, not paid yet
			[__("ROW demand notes to pay"), a.row_to_pay, (r) => this.badge(date(r.date), "orange"),
				(r) => frappe.set_route("Form", "UG Site", r.name), "", "file-text", "violet"],
			[__("Material requests waiting"), a.material_requests,
				(r) => this.badge(date(r.date) || __("Requested"), "blue"),
				(r) => frappe.set_route("Form", "UG Material Request", r.name), "", "package", "pink"],
		];
		panels.forEach(([title, rows, right, open, note, icon, tint]) => {
			rows = rows || [];
			const $card = $(`<div class="ugd-card ugd-todo">
				<div class="ugd-todo-head"><span class="ugd-dot-icon lg ${tint}">${this.icon(icon, "sm")}</span>
					<span class="ugd-todo-title">${this.esc(title)}</span>${rows.length ? this.badge(rows.length, "gray") : ""}</div>
				${note ? `<div class="ugd-card-note">${this.esc(note)}</div>` : ""}
				${this.list_html(rows, right)}</div>`).appendTo($wrap);
			$card.find(".ugd-list-row").on("click", (e) => open(rows[$(e.currentTarget).data("i")]));
		});
	}

	// ------------------------------------------------------------ map
	render_map($tab, d) {
		// 2026-12-11: newer Frappe loads Leaflet only on demand - load it first
		if (!(window.L && typeof L.map === "function")) return window.ug_leaflet().then(() => this.render_map($tab, d));
		const map = d.map;
		const od = d.overdue_day;
		const health = {
			on_track: { color: UGD_COLORS.green, label: __("On track") },
			watch: { color: UGD_COLORS.amber, label: __("Stage overdue") },
			late: { color: UGD_COLORS.red, label: __("Past {0} days", [od]) },
			done: { color: UGD_COLORS.blue, label: __("Completed / closed") },
		};
		const counts = {};
		map.points.forEach((p) => (counts[p.health] = (counts[p.health] || 0) + 1));
		$tab.html(`<div class="ugd-card ugd-map-card">
			<div class="ugd-card-head"><div class="ugd-legend">${Object.entries(health).map(([key, h]) =>
				`<span><i style="background:${h.color}"></i>${this.esc(h.label)} <b>${counts[key] || 0}</b></span>`).join("")}</div>
				${map.without_location ? `<div class="ugd-card-note">${__("{0} site(s) without location (attach the KMZ)", [map.without_location])}</div>` : ""}
			</div>
			<div class="ugd-map"></div></div>`);
		if (this.map) {
			this.map.remove();
			this.map = null;
		}
		const $map = $tab.find(".ugd-map");
		if (!window.L) {
			$map.html(this.empty(__("Map is not available in this browser.")));
			return;
		}
		const tiles = frappe.utils.map_defaults.tiles;
		const m = L.map($map[0], { scrollWheelZoom: false });
		const street = L.tileLayer(tiles.default_tile.url, tiles.default_tile.options).addTo(m);
		const satellite = ug_satellite_layer();  // 2026-12-01: Esri labels (Stadia gave 401 on live)
		L.control.layers({ [__("Street")]: street, [__("Satellite")]: satellite }).addTo(m);
		const markers = map.points.map((p) => L.circleMarker([p.lat, p.lon], {
			radius: 8, color: window.ug_theme_colour("card_bg") || undefined, weight: 2, fillColor: health[p.health].color, fillOpacity: 0.95,
		})
			.bindTooltip(this.esc(p.node_id), { direction: "top", offset: [0, -6] })
			.bindPopup(`<b>${this.esc(p.node_id)}</b><br>
				${this.esc(p.zone || "")} · ${this.esc(p.work_type || "")}<br>
				${this.esc(p.stage || "")} · <b>${p.ageing}</b> ${__("days")}<br>
				<a href="/app/ug-site/${encodeURIComponent(p.name)}">${__("Open site")} →</a>`)
			.addTo(m));
		if (markers.length) m.fitBounds(L.featureGroup(markers).getBounds(), { padding: [30, 30], maxZoom: 12 });
		else m.setView([19.2, 74.5], 6); // Maharashtra
		this.map = m;
		setTimeout(() => m.invalidateSize(), 200);
	}

	// ------------------------------------------------------------ finance
	// 2026-11-24: Finance tab redone: money from the issued invoices / payments (d.finance): billed, received,
	// outstanding, overdue; TDS / penalty / reward / other deductions / GST; pipeline; billed vs received and
	// penalty vs reward by month; outstanding ageing; invoice status; Project Manager-wise; top outstanding.
	render_finance($tab, d) {
		const m = d.money;
		const f = d.finance || {};
		const t = f.totals || {};
		const inv = (filters) => () => frappe.set_route("List", "UG Invoice", filters || {});
		const report = (name) => () => frappe.set_route("query-report", name);
		const groups = [
			[__("Billing & collection"), [
				[__("Billed"), t.billed, __("{0} invoices · {1}% of PO value", [t.invoices || 0, this.pct(t.billed, m.po_value)]),
					"receipt-indian-rupee", "blue", inv({ docstatus: 1 })],
				[__("Received"), t.received, __("{0}% of billed", [this.pct(t.received, t.billed)]), "banknote", "green",
					() => frappe.set_route("List", "UG Payment Receipt")],
				[__("Outstanding"), t.outstanding, __("{0} due now · {1} retention", [this.inr(t.due_now), this.inr(t.retention)]),
					"wallet", "amber", inv({ docstatus: 1, outstanding_amount: [">", 1] })],
				[__("Overdue Follow-up"), t.overdue, __("past the follow-up date"), "alarm-clock", "red",
					inv({ docstatus: 1, follow_up_date: ["<", frappe.datetime.get_today()] })],
			]],
			[__("Deductions & extras"), [
				[__("Penalty"), t.penalty, __("{0} on invoice · {1} on payment", [this.inr(t.penalty_invoice), this.inr(t.penalty_payment)]),
					"circle-minus", "red", inv({ docstatus: 1, penalty_amount: [">", 0] })],
				[__("Reward"), t.reward, __("{0} on invoice · {1} on payment", [this.inr(t.reward_invoice), this.inr(t.reward_payment)]),
					"award", "violet", inv({ docstatus: 1, reward_amount: [">", 0] })],
				[__("TDS"), t.tds, __("deducted by Airtel"), "percent", "cyan", report("Billing and Collection")],
				[__("Other Deductions"), t.other, __("on payments"), "scissors", "pink", report("Billing and Collection")],
				[__("GST Billed"), t.gst, __("on {0} taxable", [this.inr(t.taxable)]), "landmark", "teal", report("Billing and Collection")],
			]],
			[__("Pipeline"), [
				[__("Ready, Not Billed"), m.ready_not_billed, __("raise the invoice"), "clock", "amber", report("Billing Pipeline")],
				[__("Draft Invoices"), (f.drafts || {}).amount, __("{0} not issued yet", [(f.drafts || {}).count || 0]), "file-pen", "gray",
					inv({ docstatus: 0 })],
				[__("Retention Held"), t.retention, __("released after the retention period"), "hourglass", "violet", report("Billing and Collection")],
				[__("SD / BG Outstanding"), m.sd_bg_outstanding, __("with authorities"), "triangle-alert", "red", report("Recovery Status")],
			]],
		];
		const funnel = [
			[__("PO Value"), m.po_value, UGD_COLORS.blue],
			[__("Billed"), t.billed, UGD_COLORS.teal],
			[__("Received"), t.received, UGD_COLORS.green],
			[__("Penalty"), t.penalty, UGD_COLORS.red],
			[__("Reward"), t.reward, UGD_COLORS.violet],
		];
		const max = Math.max(m.po_value, t.billed || 0, 1);
		const pm = f.pm || [];
		const top = f.top || [];
		$tab.html(`
			${groups.map(([title], gi) => `<div class="ugd-section-title">${this.esc(title)}</div>
				<div class="ugd-grid ugd-money" data-g="${gi}"></div>`).join("")}
			<div class="ugd-row">
				${this.card(__("Billed vs received"), '<div class="ugd-chart" data-c="fin-trend"></div>', __("last 12 months"))}
				${this.card(__("Penalty vs reward"), '<div class="ugd-chart" data-c="fin-pr"></div>', __("last 12 months"))}
			</div>
			<div class="ugd-row">
				${this.card(__("Outstanding ageing"), '<div class="ugd-chart" data-c="fin-ageing"></div>', __("days since invoice, without retention"))}
				${this.card(__("Invoices by status"), '<div class="ugd-chart" data-c="fin-status"></div>')}
			</div>
			<div class="ugd-row">
				${this.card(__("Project Manager-wise"), pm.length ? `<div class="ugd-table-wrap"><table class="ugd-table">
					<thead><tr><th>${__("Project Manager")}</th><th class="num">${__("Invoices")}</th><th class="num">${__("Billed")}</th>
						<th class="num">${__("Received")}</th><th class="num">${__("Penalty")}</th><th class="num">${__("Reward")}</th>
						<th class="num">${__("Outstanding")}</th></tr></thead>
					<tbody>${pm.map((r, i) => `<tr data-i="${i}"><td><b>${this.esc(r.pm_name)}</b></td><td class="num">${r.invoices}</td>
						<td class="num">${this.inr(r.billed)}</td><td class="num">${this.inr(r.received)}</td>
						<td class="num">${r.penalty ? this.badge(this.inr(r.penalty), "red") : "-"}</td>
						<td class="num">${r.reward ? this.badge(this.inr(r.reward), "violet") : "-"}</td>
						<td class="num"><b>${this.inr(r.outstanding)}</b></td></tr>`).join("")}</tbody></table></div>`
					: this.empty(__("No invoices yet.")))}
				${this.card(__("Biggest outstanding"), this.list_html(top.map((r) => ({
					label: r.invoice_no, detail: `${__("Job")} ${r.job_id || r.ug_site} · ${__("{0} days", [r.age])} · ${__(r.status)}`, ...r,
				})), (r) => `<div class="ugd-list-right"><b>${this.inr(r.outstanding)}</b>
					${r.retention ? `<div class="ugd-list-sub">${__("retention")} ${this.inr(r.retention)}</div>` : ""}</div>`),
					__("click to open"), "ugd-fin-top")}
			</div>
			<div class="ugd-row">
				${this.card(__("PO to payment"), `<div class="ugd-funnel">${funnel.map(([label, v, color]) => `
					<div class="ugd-funnel-row"><div class="ugd-funnel-label">${this.esc(label)}</div>
						<div class="ugd-bar lg" style="--accent:${color}"><span style="width:${this.pct(v, max)}%"></span></div>
						<div class="ugd-funnel-val">${this.inr(v)}</div></div>`).join("")}</div>`)}
				${this.card(__("Billing by area"), '<div class="ugd-chart" data-c="area-money"></div>')}
			</div>`);
		groups.forEach(([_title, cards], gi) => {
			const $grid = $tab.find(`.ugd-money[data-g="${gi}"]`);
			cards.forEach(([label, value, sub, icon, color, go]) => {
				$(`<div class="ugd-card ugd-alert link ${value ? "" : "zero"}">
					<div class="ugd-alert-top"><span class="ugd-alert-label">${this.esc(label)}</span>
						<span class="ugd-dot-icon ${color}">${this.icon(icon, "sm")}</span></div>
					<div class="ugd-alert-value">${this.inr(value)}</div>
					<div class="ugd-alert-sub">${this.esc(sub)}</div>
				</div>`).on("click", go).appendTo($grid);
			});
		});
		$tab.find(".ugd-table tr[data-i]").on("click", (e) => {
			const r = pm[$(e.currentTarget).data("i")];
			frappe.set_route("List", "UG Invoice", r.pm ? { docstatus: 1, project_manager: r.pm } : { docstatus: 1 });
		});
		$tab.find(".ugd-fin-top .ugd-list-row").on("click", (e) => frappe.set_route("Form", "UG Invoice", top[$(e.currentTarget).data("i")].name));

		const $fc = (name) => $tab.find(`.ugd-chart[data-c="${name}"]`);
		// 2026-12-19: role test - "months" came as {} for users without billing access and .concat crashed the tab
		const mo = Object.assign({ labels: [], billed: [], received: [], penalty: [], reward: [] }, f.months || {});
		const money_tip = { formatTooltipY: (v) => this.inr(v) };
		if (mo.billed.concat(mo.received).some(Boolean)) {
			this.chart($fc("fin-trend"), {
				type: "axis-mixed",
				data: { labels: mo.labels, datasets: [
					{ name: __("Billed"), values: mo.billed, chartType: "bar" },
					{ name: __("Received"), values: mo.received, chartType: "line" },
				] },
				colors: [UGD_COLORS.blue, UGD_COLORS.green],
				lineOptions: { dotSize: 4, regionFill: 1 },
				barOptions: { spaceRatio: 0.5 },
				axisOptions: { xAxisMode: "tick" },
				tooltipOptions: money_tip,
			});
		} else $fc("fin-trend").html(this.empty(__("No invoices in the last 12 months.")));
		if (mo.penalty.concat(mo.reward).some(Boolean)) {
			this.chart($fc("fin-pr"), {
				type: "bar",
				data: { labels: mo.labels, datasets: [
					{ name: __("Penalty"), values: mo.penalty },
					{ name: __("Reward"), values: mo.reward },
				] },
				colors: [UGD_COLORS.red, UGD_COLORS.violet],
				barOptions: { spaceRatio: 0.4 },
				axisOptions: { xAxisMode: "tick" },
				tooltipOptions: money_tip,
			});
		} else $fc("fin-pr").html(this.empty(__("No penalty or reward yet.")));
		const ag = f.ageing || { labels: [], values: [] };
		if (ag.values.some(Boolean)) {
			this.chart($fc("fin-ageing"), {
				type: "bar",
				data: { labels: ag.labels, datasets: [{ name: __("Outstanding"), values: ag.values }] },
				colors: [UGD_COLORS.amber],
				barOptions: { spaceRatio: 0.4 },
				axisOptions: { xAxisMode: "tick" },
				tooltipOptions: money_tip,
			});
		} else $fc("fin-ageing").html(this.empty(__("Nothing outstanding.")));
		const st = f.status || [];
		if (st.length) {
			this.chart($fc("fin-status"), {
				type: "donut",
				data: { labels: st.map((s) => __(s.status)), datasets: [{ values: st.map((s) => s.count) }] },
				colors: [UGD_COLORS.blue, UGD_COLORS.green, UGD_COLORS.amber, UGD_COLORS.teal, UGD_COLORS.violet, UGD_COLORS.cyan,
					UGD_COLORS.red, UGD_COLORS.pink, UGD_COLORS.gray],
			});
		} else $fc("fin-status").html(this.empty(__("No invoices yet.")));

		const areas = d.areas.filter((a) => a.po_value || a.billed);
		const $c = $tab.find('.ugd-chart[data-c="area-money"]');
		if (areas.length) {
			this.chart($c, {
				type: "bar",
				data: { labels: areas.map((a) => a.zone), datasets: [
					{ name: __("PO Value"), values: areas.map((a) => Math.round(a.po_value)) },
					{ name: __("Billed"), values: areas.map((a) => Math.round(a.billed)) },
				] },
				colors: [UGD_COLORS.blue, UGD_COLORS.teal],
				barOptions: { spaceRatio: 0.4 },
				axisOptions: { xAxisMode: "tick" },
				tooltipOptions: { formatTooltipY: (v) => this.inr(v) },
			});
		} else $c.html(this.empty());
	}

	// ------------------------------------------------------------ ROW
	// 2026-12-12: ROW Application removed - from the sites' ROW tables (attachments / dates); a click opens the site
	render_row($tab, d) {
		const r = d.row || {};
		const colors = { "Not Applied": "gray", Applied: "blue", "Demand Note Received": "cyan", "DN Paid": "violet",
			"Permission Received": "green" };
		const icons = { "Not Applied": "file", Applied: "send", "Demand Note Received": "file-text", "DN Paid": "banknote",
			"Permission Received": "circle-check-big" };
		const date = (v) => (v ? frappe.datetime.str_to_user(v) : "");
		const tracker = (stage) => frappe.set_route("query-report", "ROW Tracker", stage ? { stage } : {});
		$tab.html(`
			<div class="ugd-grid ugd-row-top"></div>
			<div class="ugd-section-title">${__("ROW by stage")}</div>
			<div class="ugd-grid ugd-row-stages"></div>
			<div class="ugd-row">
				${this.card(__("ROW stage"), '<div class="ugd-chart" data-c="row-stage"></div>')}
				${this.card(__("Stage by authority type"), '<div class="ugd-chart" data-c="row-type"></div>')}
			</div>
			<div class="ugd-row">
				${this.card(__("Demand notes received vs paid"), '<div class="ugd-chart" data-c="row-month"></div>', __("last 12 months"))}
			</div>
			<div class="ugd-row-types"></div>
			<div class="ugd-section-title">${__("Needs attention")}</div>
			<div class="ugd-lists ugd-row-lists"></div>`);

		const $top = $tab.find(".ugd-row-top");
		$(`<div class="ugd-card ugd-alert link">
			<div class="ugd-alert-top"><span class="ugd-alert-label">${__("Sites Waiting on ROW")}</span>
				<span class="ugd-dot-icon violet">${this.icon("map-pin", "sm")}</span></div>
			<div class="ugd-alert-value">${this.num(r.sites_pending || 0)}</div>
			<div class="ugd-alert-sub">${__("permission still awaited")}</div>
		</div>`).on("click", () => this.site_list({ final_ug_status: "Active", row_overall_status: "Pending" })).appendTo($top);

		// 2026-12-15: ROW money cards (approved budget, paid, pending, available, refundable SD/BG, Airtel paid,
		// approvals waiting and payments to release); each card opens the matching ROW list
		const m = r.money || {}, ap = r.approvals || {};
		const row_money = !!(d.show || {}).row_money;  // 2026-12-19: ROW amounts only for UG Settings -> See ROW Money on Dashboard
		const req = (f) => () => frappe.set_route("List", "UG ROW Payment Request", f || {});  // 2026-12-15: open requests list
		[
			[__("ROW Approved Budget"), this.inr(m.row_approved_budget), "wallet", "blue", __("budget + extensions"),
				() => frappe.set_route("List", "UG ROW Budget", { status: "Approved" })],
			[__("ROW Paid"), this.inr(m.row_paid), "banknote", "green", __("counts against budget"), req({ payment_status: "Paid" })],
			[__("ROW Pending Payments"), this.inr(m.row_pending), "hourglass", "orange", __("sent / approved, not paid"),
				req({ payment_status: "Unpaid" })],
			[__("ROW Available Budget"), this.inr(m.row_available), "piggy-bank", m.row_available < 0 ? "red" : "cyan",
				__("approved − paid − pending"), () => frappe.set_route("List", "UG ROW Budget")],
			[__("Refundable SD / BG"), this.inr(m.row_refundable_paid), "shield", "violet", __("not counted in budget"),
				req({ refundable: 1 })],
			[__("Paid by Airtel"), this.inr(m.row_airtel_paid), "building-2", "gray", __("tracked only"), null],
			[__("ROW Approvals Waiting"), this.num(ap.approvals || 0), "clock", "yellow", __("with COO / CFO"),
				req({ status: ["in", ["Pending COO", "Pending CFO"]] })],
			[__("ROW Payments to Release"), this.num(ap.to_release || 0), "send", "red", __("approved, Accounts to pay"),
				req({ status: "Approved", payment_status: "Unpaid" })],
		].filter((_c, i) => row_money || i >= 6).forEach(([label, value, icon, color, sub, open]) => {  // 2026-12-19: first 6 are amounts
			const $c = $(`<div class="ugd-card ugd-alert ${open ? "link" : ""}">
				<div class="ugd-alert-top"><span class="ugd-alert-label">${this.esc(label)}</span>
					<span class="ugd-dot-icon ${color}">${this.icon(icon, "sm")}</span></div>
				<div class="ugd-alert-value">${value}</div>
				<div class="ugd-alert-sub">${this.esc(sub)}</div>
			</div>`).appendTo($top);  // 2026-12-15: one money card
			if (open) $c.on("click", open);  // 2026-12-15: card opens its list
		});

		const $stages = $tab.find(".ugd-row-stages");
		(r.stages || []).forEach((s) => {
			$(`<div class="ugd-card ugd-alert link ${s.count ? "" : "zero"}">
				<div class="ugd-alert-top"><span class="ugd-alert-label">${this.esc(__(s.stage))}</span>
					<span class="ugd-dot-icon ${colors[s.stage] || "gray"}">${this.icon(icons[s.stage] || "file", "sm")}</span></div>
				<div class="ugd-alert-value">${this.num(s.count)}</div>
			</div>`).on("click", () => tracker(s.stage)).appendTo($stages);
		});

		const types = r.by_type || [];
		const stages = (r.stages || []).map((s) => s.stage);
		this.render_row_charts($tab, r, types, stages, colors);
		const n = (v, color) => (v ? this.badge(v, color) : '<span class="ugd-zero">0</span>');
		$tab.find(".ugd-row-types").html(this.card(__("By authority type"), types.length
			? `<div class="ugd-table-wrap"><table class="ugd-table"><thead><tr><th>${__("Authority Type")}</th>
				${stages.map((s) => `<th class="num">${this.esc(__(s))}</th>`).join("")}<th class="num">${__("Total")}</th></tr></thead>
				<tbody>${types.map((t) => `<tr><td><b>${this.esc(t.type)}</b></td>
					${stages.map((s) => `<td class="num">${n(t[s], colors[s])}</td>`).join("")}
					<td class="num"><b>${t.total}</b></td></tr>`).join("")}</tbody></table></div>`
			: this.empty(__("No ROW rows yet."))));

		const panels = [
			[__("Demand notes to pay"), r.to_pay, (x) => this.badge(date(x.date), "orange"), __("received on")],
			[__("Waiting for permission"), r.waiting, (x) => (x.date ? this.badge(date(x.date), "violet") : ""), __("DN paid on")],
			[__("Application not attached"), r.not_applied, () => ""],
		];
		const $lists = $tab.find(".ugd-row-lists");
		panels.forEach(([title, rows, right, note]) => {
			rows = rows || [];
			const $card = $(`<div class="ugd-card">
				<div class="ugd-card-head"><div class="ugd-card-title">${this.esc(title)} ${rows.length ? this.badge(rows.length, "gray") : ""}</div>
					${note ? `<div class="ugd-card-note">${this.esc(note)}</div>` : ""}</div>
				${this.list_html(rows, right)}</div>`).appendTo($lists);
			$card.find(".ugd-list-row").on("click", (e) => frappe.set_route("Form", "UG Site", rows[$(e.currentTarget).data("i")].name));
		});
	}

	render_row_charts($tab, r, types, stages, colors) {
		const $c = (name) => $tab.find(`.ugd-chart[data-c="${name}"]`);
		const ch = r.charts || {};
		const used = (r.stages || []).filter((s) => s.count);
		if (used.length) {
			this.chart($c("row-stage"), {
				type: "donut",
				data: { labels: used.map((s) => __(s.stage)), datasets: [{ name: __("ROW"), values: used.map((s) => s.count) }] },
				colors: used.map((s) => UGD_COLORS[colors[s.stage]] || UGD_COLORS.gray),
			});
		} else $c("row-stage").html(this.empty(__("No ROW rows yet.")));

		const shown = stages.filter((s) => types.some((t) => t[s]));
		if (types.length && shown.length) {
			this.chart($c("row-type"), {
				type: "bar",
				data: { labels: types.map((t) => t.type), datasets: shown.map((s) => ({ name: __(s), values: types.map((t) => t[s] || 0) })) },
				colors: shown.map((s) => UGD_COLORS[colors[s]] || UGD_COLORS.gray),
				barOptions: { stacked: 1, spaceRatio: 0.45 },
				axisOptions: { xAxisMode: "tick" },
			});
		} else $c("row-type").html(this.empty());

		const m = ch.months || { labels: [], received: [], paid: [] };
		if (m.received.concat(m.paid).some(Boolean)) {
			this.chart($c("row-month"), {
				type: "bar",
				data: { labels: m.labels, datasets: [
					{ name: __("Demand Note Received"), values: m.received },
					{ name: __("DN Paid"), values: m.paid },
				] },
				colors: [UGD_COLORS.cyan || UGD_COLORS.blue, UGD_COLORS.violet || UGD_COLORS.green],
				barOptions: { spaceRatio: 0.4 },
				axisOptions: { xAxisMode: "tick" },
			});
		} else $c("row-month").html(this.empty(__("No demand notes in the last 12 months.")));
	}

	// ------------------------------------------------------------ areas
	render_areas($tab, d) {
		const areas = d.areas;
		if (!areas.length) {
			$tab.html(this.card(__("Area-wise"), this.empty(__("No sites yet."))));
			return;
		}
		const max = Math.max(...areas.map((a) => a.active), 1);
		const n = (v, color) => (v ? this.badge(v, color) : '<span class="ugd-zero">0</span>');
		const money = !!(d.show || {}).money;  // 2026-12-19: PO Value / Billed columns only for the dashboard money roles
		const head = [__("Area"), __("Active"), __("Completed"), __("Avg. Ageing"), __("Overdue"), __("ROW Pending"),
			__("Open PP"), __("Billing Ready"), ...(money ? [__("PO Value"), __("Billed")] : [])];
		const body = areas.map((a, i) => `<tr data-i="${i}">
			<td><b>${this.esc(a.zone)}</b></td>
			<td><div class="ugd-bar-cell"><span>${a.active}</span><div class="ugd-bar"><span style="width:${this.pct(a.active, max)}%"></span></div></div></td>
			<td class="num">${a.completed}</td>
			<td class="num">${a.avg_ageing}</td>
			<td class="num">${n(a.overdue, "red")}</td>
			<td class="num">${n(a.row_pending, "orange")}</td>
			<td class="num">${n(a.open_pp, "pink")}</td>
			<td class="num">${n(a.billing_ready, "green")}</td>
			${money ? `<td class="num">${this.inr(a.po_value)}</td><td class="num">${this.inr(a.billed)}</td>` : ""}
		</tr>`).join("");
		$tab.html(this.card(__("Area-wise"), `<div class="ugd-table-wrap"><table class="ugd-table">
			<thead><tr>${head.map((h, i) => `<th class="${i ? "num" : ""}">${this.esc(h)}</th>`).join("")}</tr></thead>
			<tbody>${body}</tbody></table></div>`, __("click a row to see its sites")));
		$tab.find("tr[data-i]").on("click", (e) => {
			const area = areas[$(e.currentTarget).data("i")];
			this.site_list(area.zone && area.zone !== __("Not set") ? { zone: area.zone } : {});
		});
	}
}
