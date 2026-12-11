// Last edited: 2026-12-11  (Leaflet loaded when Frappe has not (live map fix); section cards + accent headings on every form (user); Save / main buttons in the accent like New UG Site (user); app-wide theme removed - only the Dashboard's colour variables are set; theme fonts and colour lookup for charts; print view opens after Submit / Save for the UG Settings list; fix-it buttons open the sub-tab of the field; 2026-12-10: no material popup after the PM accepts; Send for COO Approval; popup on screen when the COO / PM rejects, with the reason; review box "not sent" state)
// 2026-12-04: COO Approve / Reject and Ask Again from the Assignments board
// Copyright (c) 2026, huda and contributors
// Loaded on every desk page (hooks.app_include_js).

// Approve / Reject (with reason) / Close a Project Manager, Supervisor or Vendor assignment. Used by the UG Site
// form and by the Assignments board on the Underground workspace.
window.ug_assignment_action = function (site, kind, action, done) {
	const METHOD = "underground.underground.doctype.ug_site.ug_site";
	const call = (method, args) =>
		frappe.call({ method: `${METHOD}.${method}`, args: { site, kind, ...args }, freeze: true })
			.then(({ message: status }) => {
				frappe.show_alert({
					message: __("{0} on {1}: {2}", [__(kind), site, __(status)]),
					indicator: String(status).startsWith("Rejected") ? "red" : "green",
				});
				done && done(status);
			});
	if (action === "approve") {
		frappe.confirm(__("Approve site {0} as {1}? It moves to In Progress.", [site, __(kind)]), () =>
			// 2026-12-10: user's ask - no "Request material now?" popup after accepting; the PM uses Create Material Request
			call("respond_assignment", { approve: 1 }));
	} else if (action === "request_material") {
		ug_new_material_request(site);
	} else if (action === "reject") {
		frappe.prompt(
			{ fieldname: "remarks", fieldtype: "Small Text", label: __("Reason for rejecting"), reqd: 1 },
			({ remarks }) => call("respond_assignment", { approve: 0, remarks }),
			__("Reject site {0} as {1}", [site, __(kind)]),
			__("Reject")
		);
	} else if (action === "coo_approve") {
		// 2026-12-04: the COO approves the assigned PM from the Assignments board too; the PM is then asked
		frappe.confirm(__("Approve this {0} for site {1}? The {0} is then asked to accept it.", [__(kind), site]), () =>
			call("coo_decide_assignment", { approve: 1 }));
	} else if (action === "coo_reject") {
		frappe.prompt(
			{ fieldname: "remarks", fieldtype: "Small Text", label: __("Reason for rejecting"), reqd: 1 },
			({ remarks }) => call("coo_decide_assignment", { approve: 0, remarks }),
			__("Reject {0} for site {1}", [__(kind), site]),
			__("Reject")
		);
	} else if (action === "send_request") {
		// 2026-12-10: a PM saved with "Save only" - sent to the COO now (the COO sending it approves it at once)
		const to_coo = kind === "Project Manager" && !frappe.user.has_role("UG COO");
		frappe.confirm(to_coo ? __("Send this {0} of site {1} to the COO for approval?", [__(kind), site])
			: __("Send site {0} to the {1} to accept?", [site, __(kind)]), () => call("resend_assignment_request", {}));
	} else if (action === "ask_again") {
		// 2026-12-04: a rejected assignment, given back to the same person (MIS / Admin)
		frappe.confirm(__("Ask again for approval of site {0} as {1}?", [site, __(kind)]), () =>
			call("resend_assignment_request", {}));
	} else if (action === "close") {
		frappe.prompt(
			{ fieldname: "remarks", fieldtype: "Small Text", label: __("Closing remarks (optional)") },
			({ remarks }) => call("close_assignment", { remarks }),
			__("Close site {0} as {1}", [site, __(kind)]),
			__("Close")
		);
	}
};

// Download a Report Maker file (xlsx, pdf, doc, csv), or a dashboard chart when `method` is given,
// without leaving the page; errors show as a message.
window.ug_download = function (args, fmt, method) {
	frappe.show_alert({ message: __("Preparing the file..."), indicator: "blue" }, 3);
	const body = new URLSearchParams();
	Object.entries({ ...args, fmt }).forEach(([key, value]) => {
		if (value !== undefined && value !== null) body.append(key, typeof value === "string" ? value : JSON.stringify(value));
	});
	return fetch(`/api/method/${method || "underground.report_maker.download"}`, {
		method: "POST",
		headers: { "X-Frappe-CSRF-Token": frappe.csrf_token, Accept: "application/json" },
		body,
	}).then(async (response) => {
		if (!response.ok) {
			let message = __("The file could not be made.");
			try {
				const data = await response.json();
				message = data._server_messages
					? JSON.parse(data._server_messages).map((m) => JSON.parse(m).message).join("<br>")
					: data.exception || message;
			} catch (e) {
				// not JSON: keep the plain message
			}
			frappe.msgprint({ title: __("Download failed"), message, indicator: "red" });
			return;
		}
		const blob = await response.blob();
		const match = (response.headers.get("Content-Disposition") || "").match(/filename\*?=(?:UTF-8'')?"?([^";]+)"?/i);
		const link = document.createElement("a");
		link.href = URL.createObjectURL(blob);
		link.download = match ? decodeURIComponent(match[1]) : `report.${fmt}`;
		document.body.appendChild(link);
		link.click();
		link.remove();
		setTimeout(() => URL.revokeObjectURL(link.href), 2000);
	});
};

// Download buttons on every Underground report: frappe.query_reports[name].onload calls this.
// Whether this user may download UG data (underground.access.can_download); asked once per page load.
window.ug_can_download = function () {
	if (!window._ug_can_download) {
		window._ug_can_download = frappe.xcall("underground.access.can_download").catch(() => false);
	}
	return window._ug_can_download;
};

window.ug_add_report_download = function (report) {
	const source = `report:${report.report_name}`;
	window.ug_can_download().then((allowed) => {
		if (!allowed) return;
		[["xlsx", __("Excel")], ["pdf", __("PDF")], ["doc", __("Word")], ["csv", __("CSV")]].forEach(([fmt, label]) =>
			report.page.add_inner_button(label, () =>
				window.ug_download({
					source,
					filters: report.get_filter_values(),
					total_row: report.report_doc && report.report_doc.add_total_row ? 1 : 0,
				}, fmt), __("Download")));
	});
	report.page.add_inner_button(__("Open in Report Maker"), () => {
		frappe.route_options = { source, filters: report.get_filter_values() };
		frappe.set_route("ug-report-maker");
	});
};

// 2026-11-24: the Project Manager material card moved to public/js/pm_card.js (loaded with the forms)

// 2026-11-24: uploads for the material: Airtel's material dump (Excel) and the opening stock (CSV / Excel).
window.ug_import_airtel_dump = function (done) {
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
};

window.ug_import_opening = function (done) {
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
};

// 2026-11-24: on ERPNext Stock a site's material is asked for on ERPNext's Material Request
function ug_new_material_request(site) {
	if (frappe.boot.ug_erp_stock) frappe.new_doc("Material Request", { material_request_type: "Material Transfer", ug_site: site });
	else frappe.new_doc("UG Material Request", { ug_site: site });
}

// 2026-12-01: KMZ fields take only .kmz files - the file picker shows only KMZ files, and the Library / link / camera
// options are hidden (the server also refuses any other file)
window.ug_kmz_only = function (frm, fieldnames) {
	fieldnames.forEach((fieldname) => {
		const field = frm.fields_dict[fieldname];
		if (!field) return;
		field.df.options = {
			restrictions: { allowed_file_types: [".kmz"] },
			disable_file_browser: true,
			allow_web_link: false,
			allow_take_photo: false,
			allow_google_drive: false,
		};
	});
};
frappe.ui.form.on("UG Site", { setup: (frm) => ug_kmz_only(frm, ["kmz_file", "post_survey_kmz"]) });
frappe.ui.form.on("UG Zone", { setup: (frm) => ug_kmz_only(frm, ["boundary_kmz"]) });

// 2026-12-11: newer Frappe (live 16.65) no longer loads Leaflet with the desk - window.L was empty, the site map threw and
// stopped the rest of the UG Site form (blank map, empty Create menu, PM box on every save). Load it when it is missing.
window.ug_leaflet = () => (window.L && typeof L.map === "function")
	? Promise.resolve()
	: new Promise((resolve) => frappe.require(["leaflet.bundle.js", "leaflet.bundle.css"], resolve));

// 2026-12-01: satellite view = Esri imagery + Esri place names. Frappe's default labels come from Stadia Maps, which
// answers 401 on any domain not registered with them (the live site), so the satellite view showed error tiles.
window.ug_satellite_layer = function () {
	const tiles = frappe.utils.map_defaults.tiles;
	return L.layerGroup([
		L.tileLayer(tiles.satellite_tile.url, tiles.satellite_tile.options),
		L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}",
			{ attribution: "© Esri" }),
	]);
};

// 2026-12-02: review box at the top of a form - each approval of the record: Approved (green), waiting (orange) or
// Rejected (red) with the reason, who and when, and the buttons to fix it and send it back for approval.
// items: [{title, state: "approved"|"pending"|"rejected", text, reason, by, on, actions: [{label, primary, click}]}]
window.ug_review_box = function (frm, items) {
	const $w = $(frm.layout.wrapper);
	$w.find(".ug-review").remove();
	items = (items || []).filter(Boolean);
	if (!items.length || frm.is_new()) return;
	const esc = frappe.utils.escape_html;
	// 2026-12-10: + idle (gray) - e.g. a PM saved but not sent to the COO yet
	const colour = { approved: "green", pending: "orange", rejected: "red", idle: "gray" };
	const label = { approved: __("Approved"), pending: __("Waiting for approval"), rejected: __("Rejected"), idle: __("Not sent") };
	const $box = $('<div class="ug-review"></div>');
	items.forEach((it) => {
		const when = [it.by ? __("by {0}", [esc(frappe.user.full_name(it.by) || it.by)]) : "",
			it.on ? frappe.datetime.str_to_user(it.on) : ""].filter(Boolean).join(" · ");
		const $row = $(`<div class="ug-review-item ${it.state}">
			<div class="ug-review-head">
				<span class="indicator-pill ${colour[it.state] || "gray"}">${esc(it.status || label[it.state] || "")}</span>
				<b>${esc(it.title)}</b>
				${when ? `<span class="ug-review-when">${when}</span>` : ""}
			</div>
			${it.text ? `<div class="ug-review-text">${esc(it.text)}</div>` : ""}
			${it.reason ? `<div class="ug-review-reason"><b>${it.state === "rejected" ? __("Reason") : __("Remarks")}:</b> ${esc(it.reason)}</div>` : ""}
			<div class="ug-review-actions"></div>
		</div>`);
		(it.actions || []).forEach((a) => {
			$(`<button class="btn btn-xs ${a.primary ? "btn-primary" : "btn-default"}">${esc(a.label)}</button>`)
				.on("click", a.click).appendTo($row.find(".ug-review-actions"));
		});
		$box.append($row);
	});
	$w.prepend($box);
};
// scroll to a field (opening its tab) - the "fix it" button of a review item
window.ug_goto_field = function (frm, fieldname) {
	const f = frm.get_field(fieldname);
	if (!f) return;
	const tab = f.tab || (f.df && frm.layout.tabs && frm.layout.tabs.find((t) => t.fields_dict && t.fields_dict[fieldname]));
	if (tab && tab.set_active) tab.set_active();
	if (frm.ug_open_subtab_of) frm.ug_open_subtab_of(fieldname);  // 2026-12-11: a sub-tab (e.g. Survey / SLD) holding it
	frm.scroll_to_field(fieldname);
};
frappe.dom.set_style(`
.ug-review { display: flex; flex-direction: column; gap: 8px; margin-bottom: var(--margin-md); }
.ug-review-item { border: 1px solid var(--border-color); border-left: 4px solid var(--gray-400); border-radius: var(--border-radius-md);
	padding: 8px 12px; background: var(--card-bg); }
.ug-review-item.approved { border-left-color: var(--green-500); }
.ug-review-item.pending { border-left-color: var(--orange-500); }
.ug-review-item.rejected { border-left-color: var(--red-500); background: var(--red-50, var(--card-bg)); }
.ug-review-item.idle { border-left-color: var(--gray-500); border-style: dashed; border-left-style: solid; }
.ug-review-head { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.ug-review-when { color: var(--text-muted); font-size: var(--text-sm); }
.ug-review-text, .ug-review-reason { margin-top: 4px; font-size: var(--text-sm); }
.ug-review-reason { color: var(--red-700, var(--text-color)); }
.ug-review-actions { display: flex; gap: 6px; flex-wrap: wrap; margin-top: 6px; }
.ug-review-actions:empty { display: none; }
`);

// 2026-12-10: user's ask - when the COO or a PM / Supervisor rejects an assignment, a small card pops up at once on the
// screen of MIS / Admin / COO (ug_site.notify_assignment_change -> realtime "ug_assignment_rejected"): who rejected
// which site, the reason, and Open Site / Assign Another. It also stays in the bell and the Approval Inbox's Rejected tab.
(function () {
	const ICON = '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.2" '
		+ 'stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><path d="m15 9-6 6"/><path d="m9 9 6 6"/></svg>';
	function stack() {
		let $s = $(".ug-toasts");
		if (!$s.length) $s = $('<div class="ug-toasts" aria-live="polite"></div>').appendTo(document.body);
		return $s;
	}
	window.ug_rejection_popup = function (d) {
		if (!d || !d.site) return;
		const esc = (v) => frappe.utils.escape_html(v == null ? "" : String(v));
		const by = d.by === __("COO") ? __("COO") : d.by;
		const title = __("{0} rejected by {1}", [d.kind === "Project Manager" ? __("PM allocation") : __("{0} allocation", [__(d.kind)]), by]);
		const field = { "Project Manager": "project_manager", Supervisor: "supervisor" }[d.kind];
		const $t = $(`<div class="ug-toast" role="alert">
			<div class="ug-toast-icon">${ICON}</div>
			<div class="ug-toast-body">
				<div class="ug-toast-title">${esc(title)}</div>
				<div class="ug-toast-sub"><b>${esc(d.node_id)}</b>${d.person ? ` · ${esc(d.person)}` : ""}${d.by_name ? ` · ${esc(__("by {0}", [d.by_name]))}` : ""}</div>
				${d.reason ? `<div class="ug-toast-reason">${esc(d.reason)}</div>` : ""}
				<div class="ug-toast-actions">
					${field ? `<button class="btn btn-xs btn-primary" data-go="assign">${esc(__("Assign Another"))}</button>` : ""}
					<button class="btn btn-xs btn-default" data-go="open">${esc(__("Open Site"))}</button>
				</div>
			</div>
			<button class="ug-toast-x" title="${esc(__("Close"))}">&times;</button>
			<div class="ug-toast-bar"></div>
		</div>`);
		let timer;
		const close = () => {
			clearTimeout(timer);
			$t.addClass("out");
			setTimeout(() => $t.remove(), 250);
		};
		const arm = () => {
			clearTimeout(timer);
			timer = setTimeout(close, 15000);
		};
		$t.on("click", ".ug-toast-x", close);
		$t.on("click", "[data-go]", function () {
			if (this.dataset.go === "assign") frappe.ug_goto = { doctype: "UG Site", name: d.site, field };
			frappe.set_route("Form", "UG Site", d.site);
			close();
		});
		$t.on("mouseenter", () => {
			clearTimeout(timer);
			$t.addClass("hold");
		}).on("mouseleave", () => {
			$t.removeClass("hold");
			arm();
		});
		stack().append($t);
		arm();
	};
	// bound once the socket is up (frappe.realtime.on does nothing before that)
	const bind = () => {
		if (window.ug_rejection_bound || !(frappe.realtime && frappe.realtime.socket)) return;
		window.ug_rejection_bound = true;
		frappe.realtime.on("ug_assignment_rejected", (d) => window.ug_rejection_popup(d));
	};
	$(document).on("app_ready", bind);
	bind();
	frappe.dom.set_style(`
	.ug-toasts { position: fixed; right: 20px; bottom: 20px; z-index: 1060; display: flex; flex-direction: column; gap: 10px;
		width: min(380px, calc(100vw - 40px)); pointer-events: none; }
	.ug-toast { position: relative; display: flex; gap: 12px; padding: 14px 36px 16px 14px; overflow: hidden; pointer-events: auto;
		background: var(--card-bg, #fff); color: var(--text-color); border: 1px solid var(--border-color);
		border-left: 4px solid var(--red-500, #e03636); border-radius: 12px;
		box-shadow: 0 12px 32px rgba(0, 0, 0, .14), 0 2px 6px rgba(0, 0, 0, .06); animation: ug-toast-in .28s ease-out; }
	.ug-toast.out { animation: ug-toast-out .25s ease-in forwards; }
	.ug-toast-icon { flex: none; display: grid; place-items: center; width: 34px; height: 34px; border-radius: 50%;
		background: var(--red-50, #fff5f5); color: var(--red-600, #cc2929); }
	.ug-toast-body { min-width: 0; flex: 1; }
	.ug-toast-title { font-weight: 600; font-size: var(--text-md, 13px); }
	.ug-toast-sub { margin-top: 2px; font-size: var(--text-sm, 12px); color: var(--text-muted); overflow: hidden;
		text-overflow: ellipsis; white-space: nowrap; }
	.ug-toast-sub b { color: var(--text-color); }
	.ug-toast-reason { margin-top: 8px; padding: 6px 10px; border-radius: 8px; background: var(--red-50, #fff5f5);
		color: var(--red-700, #b52a2a); font-size: var(--text-sm, 12px); line-height: 1.4; display: -webkit-box;
		-webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; word-break: break-word; }
	.ug-toast-actions { display: flex; gap: 6px; margin-top: 10px; }
	.ug-toast-x { position: absolute; top: 8px; right: 8px; width: 24px; height: 24px; border: 0; border-radius: 6px;
		background: transparent; color: var(--text-muted); font-size: 18px; line-height: 1; cursor: pointer; }
	.ug-toast-x:hover { background: var(--control-bg, #f4f5f6); color: var(--text-color); }
	.ug-toast-bar { position: absolute; left: 0; bottom: 0; height: 3px; width: 100%; background: var(--red-400, #f56b6b);
		transform-origin: left; animation: ug-toast-time 15s linear forwards; }
	.ug-toast.hold .ug-toast-bar { animation-play-state: paused; }
	@keyframes ug-toast-in { from { opacity: 0; transform: translateY(12px) scale(.98); } to { opacity: 1; transform: none; } }
	@keyframes ug-toast-out { to { opacity: 0; transform: translateX(24px); } }
	@keyframes ug-toast-time { from { transform: scaleX(1); } to { transform: scaleX(0); } }
	`);
})();

// 2026-12-11: user's ask - after Submit (or Save, for a document that is not submitted) the print view opens, for the
// document types in UG Settings -> Open Print View After Save / Submit. A Stock Entry outward opens in its Delivery
// Challan format (the same format as its Print -> Delivery Challan button).
const UG_PRINT_FORMAT_FOR = (frm) =>
	frm.doctype === "Stock Entry" && frm.doc.purpose === "Material Transfer" ? "RKBG Delivery Challan" : null;
function ug_open_print(frm) {
	// the doctype's own default is kept, so an Inward after an Outward does not open in the challan format
	const meta = frm.meta;
	if (meta._ug_default_pf === undefined) meta._ug_default_pf = meta.default_print_format || "";
	meta.default_print_format = UG_PRINT_FORMAT_FOR(frm) || meta._ug_default_pf;
	frm.print_doc();
}
$(document).on("app_ready", () => {
	(frappe.boot.ug_print_after || []).forEach((doctype) => {
		frappe.ui.form.on(doctype, {
			on_submit(frm) {
				setTimeout(() => ug_open_print(frm), 300);
			},
			after_save(frm) {
				if (!cint(frm.meta.is_submittable)) setTimeout(() => ug_open_print(frm), 300);
			},
		});
	});
});

// 2026-12-11: UG Settings -> Dashboard Look as CSS variables (--ug-brand, --ug-radius ...) for the UG Dashboard page;
// the app-wide theme was removed (user: "back to normal")
const UG_THEME_UNIT = { theme_radius: "px", theme_card_tint: "%" };
const UG_THEME_FONT = ["theme_heading_font", "theme_body_font"];  // 2026-12-11: font names go in quotes
function ug_theme_vars() {
	const theme = (frappe.boot.ug_ui || {}).theme || {};
	Object.entries(theme).forEach(([field, value]) => {
		if (field === "theme_font_url") return;
		const name = "--ug-" + field.replace(/^theme_/, "").replace(/_/g, "-");
		const css = UG_THEME_FONT.includes(field) ? `"${String(value).replace(/"/g, "")}"` : `${value}${UG_THEME_UNIT[field] || ""}`;
		document.body.style.setProperty(name, css);
	});
	// 2026-12-11: UG Settings -> Font Stylesheet URL (the heading / body fonts)
	if (theme.theme_font_url && !document.querySelector("link[data-ug-font]")) {
		$(`<link rel="stylesheet" data-ug-font="1">`).attr("href", theme.theme_font_url).appendTo(document.head);
	}
}
// 2026-12-11: a theme colour by name (blue, teal, amber ...) for charts that need the value itself
window.ug_theme_colour = (name) => ((frappe.boot.ug_ui || {}).theme || {})[`theme_${name}`] || null;
$(document).on("app_ready", ug_theme_vars);
// 2026-12-11: user's ask - Save and the other main (primary) buttons look like the dashboard's "New UG Site" button:
// accent fill, rounded, soft accent shadow. Colours / radius from UG Settings -> Dashboard Look.
frappe.dom.set_style(`
.page-head .page-actions .btn-primary { background: var(--ug-brand); border-color: var(--ug-brand); color: var(--ug-card-bg);
	font-weight: 600; border-radius: var(--ug-radius); box-shadow: 0 6px 16px color-mix(in srgb, var(--ug-brand) 30%, transparent); }
.page-head .page-actions .btn-primary:hover, .page-head .page-actions .btn-primary:focus { background: var(--ug-brand-dark);
	border-color: var(--ug-brand-dark); color: var(--ug-card-bg); }
/* 2026-12-11: user's ask - on every form (UG Site, Material, Billing, ROW ... ) each section is its own bordered card with a
   gap between, and section headings / connection titles are in the accent colour. Dialogs are left as they are. */
.page-container .form-section.visible-section, .page-container .form-dashboard-section {
	border: 1px solid var(--border-color) !important; border-radius: var(--border-radius-lg); background: var(--card-bg);
	margin: var(--margin-md) var(--margin-md) 0; box-shadow: var(--shadow-xs, var(--shadow-sm)); }
.page-container .form-section.visible-section .section-head { font-weight: 600; color: var(--ug-brand-dark);
	border-bottom: 1px solid var(--border-color); padding-bottom: var(--padding-sm); margin-bottom: var(--margin-sm); }
.page-container .form-section.visible-section .section-head.collapsed { border-bottom: 0; padding-bottom: 0; margin-bottom: 0; }
.page-container .form-dashboard-section .section-head, .page-container .form-link-title { color: var(--ug-brand-dark); font-weight: 600; }
.page-container .form-page { padding-bottom: var(--padding-md); }
`);
