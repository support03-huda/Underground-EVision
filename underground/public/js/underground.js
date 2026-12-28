// Last edited: 2026-12-28  (list header row stays solid while scrolling - rows no longer show through it; clicking a record: the list is replaced by Opening ... at once - it stayed while the record loaded; opening another record no longer flashes the last record's form first; a new form clears what the last record left on it - review boxes, journey, tab marks, filled HTML blocks, highlight colours; 2026-12-21: KMZ-only picker kept for every site loaded; ug_po_upload - PO upload window offers only UG Settings -> PO File Types; 2026-12-19: site's Material Request button opens the open request instead of making a second one; Go to Site Material Tab button on the material forms (UG Settings list); ug_open_site_tab - opens a site on a given tab; side menu Setup section only for the UG Settings setup roles; 2026-12-18: reports: columns fit their text, column search row hidden + button, Clear Filters, row count, footer help hidden; 2026-12-17: report look in the dashboard colours on UG reports + reports in the UG menu; list / form look also on the ERPNext doctypes in the UG side menu; picked side menu item highlighted in dashboard colours; Form + List look in the UG Dashboard colours; Form Look: fresh colours - tinted page, white section cards with coloured edges, tinted open tab and table heading; Form Look: UG forms in the Frappe UI style - white, grey-edged field boxes, focus ring, grey read-only boxes, near-black tabs / main button, framed tables - UG Settings switch; report filters / dialogs read dropdowns from the UG Dropdown master; ROW budget headline shows once; compact form layout on phones - UG Settings switch; 2026-12-11: Leaflet loaded when Frappe has not (live map fix); section cards + accent headings on every form (user); Save / main buttons in the accent like New UG Site (user); app-wide theme removed - only the Dashboard's colour variables are set; theme fonts and colour lookup for charts; print view opens after Submit / Save for the UG Settings list; fix-it buttons open the sub-tab of the field; 2026-12-10: no material popup after the PM accepts; Send for COO Approval; popup on screen when the COO / PM rejects, with the reason; review box "not sent" state)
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
// 2026-12-19: user - no second request: the site's open one (made by hand, else the system's draft) is opened instead
function ug_new_material_request(site) {
	if (!frappe.boot.ug_erp_stock) return frappe.new_doc("UG Material Request", { ug_site: site });
	frappe.xcall("underground.erp_stock.open_material_request", { site }).then((name) => name
		? frappe.set_route("Form", "Material Request", name)  // 2026-12-19: the open one
		: frappe.new_doc("Material Request", { material_request_type: "Material Transfer", ug_site: site }));
}
window.ug_new_material_request = ug_new_material_request;  // 2026-12-19: also for the site form's Create menu

// 2026-12-01: KMZ fields take only .kmz files - the file picker shows only KMZ files, and the Library / link / camera
// options are hidden (the server also refuses any other file)
window.ug_kmz_only = function (frm, fieldnames) {
	fieldnames.forEach((fieldname) => {
		const options = {
			restrictions: { allowed_file_types: [".kmz"] },
			disable_file_browser: true,
			allow_web_link: false,
			allow_take_photo: false,
			allow_google_drive: false,
		};
		// 2026-12-21: user - "post survey KMZ should take only .kmz" - set only at setup, the options were lost when the form
		// loaded a site (each record gets its own copy of the field), so the picker took any file. Now set on that copy too.
		const own = frm.doc && frappe.meta.get_docfield(frm.doctype, fieldname, frm.doc.name);
		if (own) own.options = options;
		if (frm.fields_dict[fieldname]) frm.fields_dict[fieldname].df.options = options;
	});
};
frappe.ui.form.on("UG Site", {
	setup: (frm) => ug_kmz_only(frm, ["kmz_file", "post_survey_kmz"]),
	refresh: (frm) => ug_kmz_only(frm, ["kmz_file", "post_survey_kmz"]),  // 2026-12-21: again for each site loaded
});
frappe.ui.form.on("UG Zone", {
	setup: (frm) => ug_kmz_only(frm, ["boundary_kmz"]),
	refresh: (frm) => ug_kmz_only(frm, ["boundary_kmz"]),  // 2026-12-21: again for each zone loaded
});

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
// 2026-12-28: user - "open a record, go back, add a new one: it shows the last record's green steps / 'Approved' box till a
// refresh". Frappe reuses one form layout per doctype, so whatever our scripts drew for the last record stays when a refresh
// handler returns early on a new record. On every new form: review boxes / journey / flags removed, tab marks and hidden
// later-stage tabs reset, HTML blocks our scripts fill (no fixed content) emptied, highlight colours put back.
$(document).on("form-refresh", (e, frm) => {
	if (!frm || !frm.layout || !frm.is_new()) return;  // 2026-12-28: only a new record
	const $w = $(frm.layout.wrapper);
	$w.find(".ug-review, .ug-journey, .ug-dpr-flags").remove();  // 2026-12-28: boxes drawn for the last record
	$("body > .ug-pop").prop("hidden", true);  // 2026-12-28: a journey hover card left open
	$w.find(".form-tabs-list .nav-link").removeClass("ug-tab-done ug-tab-now ug-tab-late ug-tab-todo");  // 2026-12-28: tab marks
	$w.find(".form-tabs-list .ug-tab-later").removeClass("ug-tab-later");  // 2026-12-28: later-stage tabs shown again
	$w.find(".form-tabs-list .ug-all-tabs").remove();  // 2026-12-28: the "All tabs" switch of the last record
	(frm.meta.fields || []).filter((df) => df.fieldtype === "HTML" && !df.options).forEach((df) => {
		const f = frm.fields_dict[df.fieldname];
		if (f && f.$wrapper) f.$wrapper.empty();  // 2026-12-28: filled by a script for the last record
	});
	$w.find(".frappe-control input, .frappe-control .control-value, .frappe-control .like-disabled-input, .frappe-control .control-label")
		.css({ background: "", color: "", "font-weight": "" });  // 2026-12-28: highlight colours (LA final amount, slab ...)
});

// 2026-12-28: user - "click a UG Site: it first shows the older one (its PO ...) and then the one clicked". Frappe shows the
// form page - still holding the last record - and only then loads the clicked record into it. While it switches, the form
// body is hidden; it shows again once the new record is in (form-refresh), or after UG_SWITCH_MAX_MS whatever happens.
const UG_SWITCH_MAX_MS = 3000;  // 2026-12-28: never hidden longer than this (record not found, no permission ...)
const UG_OPENING_MAX_MS = 15000;  // 2026-12-28: the list comes back after this if the record never opened
frappe.router.on("change", () => {
	const [view, doctype, name] = frappe.get_route();
	$(".ug-opening").removeClass("ug-opening");  // 2026-12-28: any earlier "Opening ..." - the route moved on
	if (view !== "Form" || !doctype || !name) return;  // 2026-12-28: only opening a record
	// 2026-12-28: user (screenshot of the UG Site list) - "this should not come": after a click the list stayed while the record
	// loaded from the server. The visible list now shows "Opening <record> ..." at once, until the form takes over.
	const $list = $(".page-container").filter((i, p) => p.offsetParent !== null && (p.id || "").indexOf("page-List/") === 0);
	if ($list.length) {
		$list.find(".ug-opening-msg").remove();
		$list.addClass("ug-opening").find(".layout-main-section").first()
			.prepend(`<div class="ug-opening-msg text-muted">${__("Opening {0} ...", [frappe.utils.escape_html(name)])}</div>`);
		setTimeout(() => $list.removeClass("ug-opening"), UG_OPENING_MAX_MS);  // 2026-12-28: safety net
	}
	const frm = frappe.views.formview[doctype] && frappe.views.formview[doctype].frm;
	if (!frm || !frm.page || frm.docname === name) return;  // 2026-12-28: first open, or the same record - nothing old
	const $p = $(frm.page.wrapper).addClass("ug-switching");
	setTimeout(() => $p.removeClass("ug-switching"), UG_SWITCH_MAX_MS);  // 2026-12-28: safety net
});
$(document).on("form-refresh", (e, frm) => {
	// 2026-12-28: header in, fields and scripts follow in the same run - show the form right after them
	if (frm && frm.page) setTimeout(() => $(frm.page.wrapper).removeClass("ug-switching"), 0);
});
frappe.dom.set_style(`.ug-switching .page-head .title-area, .ug-switching .page-head .page-actions,
	.ug-switching .layout-main-section-wrapper, .ug-switching .layout-side-section { visibility: hidden; }
.ug-opening-msg { display: none; padding: 40px 0; text-align: center; font-size: var(--text-lg); }
.ug-opening .ug-opening-msg { display: block; }
.ug-opening .frappe-list, .ug-opening .page-form { display: none !important; }`);  // 2026-12-28: switching / opening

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
// 2026-12-19: opens a UG Site on one of its tabs (the site form picks the tab up from sessionStorage - ug_site.js)
const UG_OPEN_TAB_KEY = "ug_site_open_tab";
// 2026-12-21: user - "PO should only get attached as PDF or Word". The upload window of a PO field offers only the types in
// UG Settings -> PO File Types (boot ug_po_file_types); the server checks again on save (utils.check_file_type).
window.ug_po_upload_options = () => ({ restrictions: { allowed_file_types: frappe.boot.ug_po_file_types || [] } });
window.ug_po_upload = (frm, fields) => fields.forEach((f) => {
	const df = frappe.meta.get_docfield(frm.doctype, f, frm.doc.name);  // 2026-12-21: this form's copy of the field
	if (df) df.options = ug_po_upload_options();
});

window.ug_open_site_tab = (site, tab) => {
	sessionStorage.setItem(UG_OPEN_TAB_KEY, JSON.stringify({ site, tab }));  // 2026-12-19: read once by the site form
	frappe.set_route("Form", "UG Site", site);
};
// 2026-12-19: user - from every material form (outward, inward, requests, reco ...) a button back to the site's Material
// tab; the forms are listed in UG Settings -> Go to Site Material Tab Button On
const UG_SITE_MATERIAL_TAB = "tab_material";  // 2026-12-19: the UG Site's Material tab
function ug_site_material_button(frm) {
	const label = __("Go to Site Material Tab");
	frm.remove_custom_button(label);  // 2026-12-19: no double button; gone when the site is cleared
	if (frm.doc.ug_site) frm.add_custom_button(label, () => ug_open_site_tab(frm.doc.ug_site, UG_SITE_MATERIAL_TAB));  // 2026-12-19
}
$(document).on("app_ready", () => {
	(frappe.boot.ug_site_material_from || []).forEach((doctype) => {
		frappe.ui.form.on(doctype, { refresh: ug_site_material_button, ug_site: ug_site_material_button });  // 2026-12-19
	});
});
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
const UG_THEME_UNIT = { theme_radius: "px", theme_card_tint: "%", theme_input_radius: "px" };  // 2026-12-16: + field box radius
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

// 2026-12-16: user - "the fields we fill are very light, make the boxes dark; white only but aesthetic - use Frappe UI".
// UG forms (module Underground) take the Frappe UI look (as in Frappe CRM / Helpdesk): white page, flat sections split by
// thin lines, white field boxes with a clear grey edge, darker on hover, near-black edge + soft ring while typing, grey
// filled read-only boxes, grey labels, near-black tabs / main button, framed tables. Switch, colours and radius: UG
// Settings -> Form Look. Light theme only - a dark-theme user keeps Frappe's own look.
function ug_form_look(frm) {
	// 2026-12-17: + the ERPNext doctypes in the UG side menu (Stock Entry, Sales Invoice ...) - list from look.ug_doctypes
	const on = cint((frappe.boot.ug_ui || {}).form_look) && ((frappe.boot.ug_ui || {}).doctypes || []).includes(frm.doctype);
	$(frm.page && frm.page.wrapper).toggleClass("ug-look", !!on);  // 2026-12-16: every rule below hangs on this class
	$(frm.page && frm.page.wrapper).toggleClass("ug-look-colours", !!on && !!cint(frappe.boot.ug_ui.form_section_colours));  // 2026-12-17: coloured section edges
}
$(document).on("form-refresh", (e, frm) => frm && ug_form_look(frm));  // 2026-12-16: Frappe fires it on every form refresh
// 2026-12-17: user - "ERPNext stock / material pages open another side menu (Stock ...) and we must go back to UG Sites":
// while the Underground side menu is open, any page opened from it (Stock Entry, Material Request, Delivery Note, Item,
// Sales Invoice, reports ...) keeps that menu. Choosing another workspace on purpose (/desk/<workspace>) still switches -
// Frappe handles that route before resolve_sidebar. Switch: UG Settings -> Keep Underground Side Menu.
(function ug_keep_sidebar() {
	const S = frappe.ui.Sidebar && frappe.ui.Sidebar.prototype;
	if (!S || S.ug_keep) return;  // 2026-12-17: once
	S.ug_keep = true;
	const home = (sb) => {  // 2026-12-17: the Underground menu is open and the switch is on
		const ui = frappe.boot.ug_ui || {};
		return cint(ui.keep_sidebar) && ui.sidebar && sb.sidebar_title === ui.sidebar;
	};
	const resolve = S.resolve_sidebar;
	S.resolve_sidebar = function (entity, module) {
		if (!home(this)) return resolve.call(this, entity, module);  // 2026-12-17: Frappe's own choice
		this.preferred_sidebars = this.get_workspace_sidebars(entity);
		return this.sidebar_title;  // 2026-12-17: stay in the Underground menu
	};
	// 2026-12-17: user - "highlight the side menu item we picked": in the Underground menu the item for the open page is
	// marked. Frappe takes the last link whose path fits (so "Outward" showed as "All Stock Entries"); here the closest
	// link wins and a link with a filter (?stock_entry_type=...) counts only when that filter is on the page.
	const ug_menu = (sb) => { const ui = frappe.boot.ug_ui || {}; return ui.sidebar && sb.sidebar_title === ui.sidebar; };
	const in_sb = S.is_route_in_sidebar;
	let picked = null;  // 2026-12-17: href of the menu item last clicked - it wins while its page is open
	// 2026-12-17: capture phase - Frappe's own click handler changes the page before a normal handler would run
	document.addEventListener("click", (e) => { const a = e.target.closest && e.target.closest(".body-sidebar a.item-anchor");
		if (a) picked = a.getAttribute("href"); }, true);
	S.is_route_in_sidebar = function () {
		if (!ug_menu(this)) return in_sb.call(this);  // 2026-12-17: other menus - Frappe's own way
		const path = decodeURIComponent(location.pathname).replace(/\/$/, ""), q = new URLSearchParams(location.search);
		let best = null, top = 0;
		$(".body-sidebar .item-anchor").each(function () {
			const href = $(this).attr("href");
			if (!href) return;
			const [p, qs] = href.split("#")[0].split("?");
			const hp = decodeURIComponent(p).replace(/\/$/, "");
			if (!(path === hp || path.startsWith(hp + "/"))) return;  // 2026-12-17: not this page
			const want = [...new URLSearchParams(qs || "")], mine = href === picked;  // 2026-12-17: the item the user clicked
			// 2026-12-17: its filter is not on the page (the clicked item is let through - the list adds the filter later)
			if (!mine && want.some(([k, v]) => q.get(k) !== v)) return;
			const score = (mine ? 1e6 : 0) + hp.length * 100 + want.length * 10 + (path === hp ? 5 : 0);  // 2026-12-17: clicked, longest path, filters
			if (score > top) { top = score; best = $(this).parent(); }
		});
		if (this.active_item) this.active_item.removeClass("active-sidebar");  // 2026-12-17: clear the old mark
		this.active_item = best;
		return !!best;
	};
	const set_active = S.set_active_workspace_item;
	S.set_active_workspace_item = function () {
		$(".body-sidebar").toggleClass("ug-side", !!ug_menu(this));  // 2026-12-17: the highlight colours below hang on it
		// 2026-12-19: role test - the Setup section (UG Settings, masters) only for UG Settings -> See Setup in the Side Menu
		const setup = (frappe.boot.ug_ui || {}).setup_menu_section;
		if (ug_menu(this) && setup) {
			$(".body-sidebar .section-item").filter((_i, el) => el.dataset.id === setup).toggle(!!window.ug_can && ug_can("roles_setup_menu"));
		}
		return set_active.call(this);
	};
	const for_module = S.show_sidebar_for_module;
	S.show_sidebar_for_module = function (module) {  // 2026-12-17: report / page views ask by module
		if (!home(this)) return for_module.call(this, module);
		this.set_active_workspace_item();
	};
})();

// 2026-12-17: user - "list view bhi": the same dashboard look on the list / report pages of the UG doctypes (same switch)
function ug_list_look() {
	const ui = frappe.boot.ug_ui || {}, route = frappe.get_route() || [];  // 2026-12-17: e.g. ["List", "UG Site", "List"]
	const on = cint(ui.form_look) && route[0] === "List" && (ui.doctypes || []).includes(route[1]);  // 2026-12-17: UG doctypes only
	$("body").toggleClass("ug-list-look", !!on);  // 2026-12-17: every list rule below hangs on this class
}
frappe.router.on("change", ug_list_look);  // 2026-12-17: on every page change
$(ug_list_look);  // 2026-12-17: and on the first page load
// 2026-12-17: user - "use full screen": every Underground screen (its workspace / Approval Inbox, UG forms, lists, reports
// and pages such as the dashboard) uses the whole width - Frappe caps it at --page-max-width. Other apps keep Frappe's width.
// Switch: UG Settings -> Full Screen UG Pages.
function ug_full_width() {
	const ui = frappe.boot.ug_ui || {}, r = frappe.get_route() || [];
	const ug = (r[0] === "Workspaces" && (ui.workspaces || []).includes(r[1]))  // 2026-12-17: the Underground workspace
		|| (["List", "Form", "Tree", "Report", "print"].includes(r[0]) && (ui.doctypes || []).includes(r[1]))  // UG doctypes
		|| (r.length === 1 && (ui.pages || []).includes(r[0]))  // UG pages (dashboard, inventory ...)
		|| (r[0] === "query-report" && (ui.reports || []).includes(r[1]));  // 2026-12-17: UG reports + reports in the UG menu
	$("body").toggleClass("ug-full", !!(cint(ui.full_width) && ug));
	// 2026-12-17: user - "default fonts a little bigger": UG Settings -> Font Size (%) on the same UG screens
	const scale = cint((ui.theme || {}).theme_font_scale);
	$("body").toggleClass("ug-font", !!(ug && scale && scale !== 100));
}
frappe.router.on("change", ug_full_width);  // 2026-12-17: on every page change
$(ug_full_width);  // 2026-12-17: and on the first page load
frappe.dom.set_style(`
body.ug-full { --page-max-width: 100%; }
/* 2026-12-17: user - "highlight the side menu item we picked": dashboard colours, a bar on the left, bold text */
.body-sidebar.ug-side .active-sidebar { background: var(--ug-brand-soft, var(--sidebar-active-color)) !important;
	box-shadow: inset 3px 0 0 var(--ug-brand, var(--primary)); }
.body-sidebar.ug-side .active-sidebar .sidebar-item-label { color: var(--ug-brand-dark, var(--text-color)); font-weight: 600; }
.body-sidebar.ug-side .active-sidebar .sidebar-item-icon, .body-sidebar.ug-side .active-sidebar .sidebar-item-icon svg {
	color: var(--ug-brand, var(--primary)) !important; stroke: var(--ug-brand, var(--primary)); }  /* 2026-12-17: Frappe's own width cap, lifted */
body.ug-full .ce-block__content, body.ug-full .ce-toolbar__content { max-width: none; }  /* 2026-12-17: workspace blocks too */
/* 2026-12-17: bigger fonts - Frappe's own text sizes (11 / 12 / 13 / 14 / 16 / 18 / 20 / 24 px, its defaults) times
   UG Settings -> Font Size (%) (--ug-font-scale) */
body.ug-font { --ug-fs-k: calc(var(--ug-font-scale, 100) / 100);
	--text-tiny: calc(11px * var(--ug-fs-k)); --text-xs: calc(12px * var(--ug-fs-k)); --text-sm: calc(13px * var(--ug-fs-k));
	--text-md: calc(14px * var(--ug-fs-k)); --text-base: calc(14px * var(--ug-fs-k)); --text-lg: calc(16px * var(--ug-fs-k));
	--text-xl: calc(18px * var(--ug-fs-k)); --text-2xl: calc(20px * var(--ug-fs-k)); --text-3xl: calc(24px * var(--ug-fs-k)); }
body.ug-font .page-container { font-size: var(--text-base); }
`);
frappe.dom.set_style(`
/* 2026-12-17: user - "use the dashboard's colours": each form colour follows the dashboard's UG Settings colour unless its own
   Form Look field is filled (accent = brand, tint = brand soft, headings = heading, lines = border, hover = brand bright) */
html:not([data-theme="dark"]) .ug-look, html:not([data-theme="dark"]) body.ug-list-look, html:not([data-theme="dark"]) body.ug-report-look { --ug-fl: var(--ug-form-line, var(--ug-border));  /* 2026-12-17: + list pages */ --ug-fa: var(--ug-form-accent, var(--ug-brand));
	--ug-fh: var(--ug-form-heading, var(--ug-heading)); --ug-fs: var(--ug-form-soft, var(--ug-brand-soft));
	--ug-fp: var(--ug-form-page-bg, var(--ug-page-bg));  /* 2026-12-17: user - the blue wash did not look good: page colour of the dashboard (white) */
	--ug-fr: var(--ug-input-ring, var(--ug-brand-soft));
	--ug-fhv: var(--ug-input-hover, var(--ug-brand-bright)); --ug-flb: var(--ug-label, var(--ug-gray)); }
/* 2026-12-17: fresh colours - a soft tinted page behind white section cards (was all white) */
html:not([data-theme="dark"]) .ug-look .layout-main-section { background: var(--ug-fp);
	border-radius: var(--ug-radius); padding: var(--padding-sm); }
html:not([data-theme="dark"]) .ug-look .form-layout, html:not([data-theme="dark"]) .ug-look .form-page {
	background: transparent; }  /* 2026-12-17: Frappe's white form layers hid the tint */
html:not([data-theme="dark"]) .ug-look .form-tabs-list { background: var(--ug-input-bg); }
/* 2026-12-16: sections - flat white cards with a hairline edge (Frappe UI has no shadows); 2026-12-17: spaced on the tinted page */
html:not([data-theme="dark"]) .ug-look .form-section.visible-section, html:not([data-theme="dark"]) .ug-look .form-dashboard-section {
	background: var(--ug-input-bg); border: 1px solid var(--ug-fl) !important; border-radius: var(--ug-radius);
	box-shadow: var(--shadow-sm); margin-bottom: var(--margin-md); }  /* 2026-12-17: Frappe's own soft card shadow, more air between cards */
html:not([data-theme="dark"]) .ug-look .form-section .section-head, html:not([data-theme="dark"]) .ug-look .form-dashboard-section .section-head,
html:not([data-theme="dark"]) .ug-look .form-link-title {
	color: var(--ug-fh); font-weight: 600; font-size: var(--text-base); letter-spacing: -0.01em; border-bottom-color: var(--ug-fl); }  /* 2026-12-17: heading colour from Settings */
html:not([data-theme="dark"]) .ug-look .form-section .section-head { border-bottom: 0 !important; display: flex; align-items: center; gap: var(--margin-sm); }  /* 2026-12-17: no line under the heading - cleaner */
html:not([data-theme="dark"]) .ug-look .frappe-control .help-box, html:not([data-theme="dark"]) .ug-look .frappe-control .control-value + .help-box {
	color: var(--text-muted); font-size: var(--text-xs); }  /* 2026-12-17: help lines quieter than the values */
/* 2026-12-17: coloured section edges - each section card gets a left edge in the next UG Settings theme colour */
/* 2026-12-17: like the dashboard's "Needs attention" cards - a coloured top edge on each section card */
html:not([data-theme="dark"]) .ug-look-colours .form-section.visible-section { border-top: 4px solid var(--ug-sec, var(--ug-fa)) !important; }
html:not([data-theme="dark"]) .ug-look-colours .form-section.visible-section:nth-child(5n+1) { --ug-sec: var(--ug-blue); }
html:not([data-theme="dark"]) .ug-look-colours .form-section.visible-section:nth-child(5n+2) { --ug-sec: var(--ug-orange); }  /* 2026-12-17: dashboard order */
html:not([data-theme="dark"]) .ug-look-colours .form-section.visible-section:nth-child(5n+3) { --ug-sec: var(--ug-violet); }
html:not([data-theme="dark"]) .ug-look-colours .form-section.visible-section:nth-child(5n+4) { --ug-sec: var(--ug-green); }  /* 2026-12-17: dashboard order */
html:not([data-theme="dark"]) .ug-look-colours .form-section.visible-section:nth-child(5n+5) { --ug-sec: var(--ug-pink); }
/* 2026-12-16: labels - Frappe UI grey, medium weight */
html:not([data-theme="dark"]) .ug-look .frappe-control .control-label { color: var(--ug-flb); font-weight: 500; font-size: var(--text-sm); }
html:not([data-theme="dark"]) .ug-look .control-label.reqd::after { color: var(--ug-red); }
/* 2026-12-16: the field boxes - white, clear grey edge (was a pale grey fill with no edge) */
html:not([data-theme="dark"]) .ug-look .frappe-control .form-control,
html:not([data-theme="dark"]) .ug-look .frappe-control .ql-container,
html:not([data-theme="dark"]) .ug-look .frappe-control .ql-toolbar {
	background: var(--ug-input-bg); border: 1px solid var(--ug-input-border); border-radius: var(--ug-input-radius);
	color: var(--ug-fh); font-weight: var(--weight-regular, normal); box-shadow: none; transition: border-color .12s, box-shadow .12s; }  /* 2026-12-16: values in normal weight; 2026-12-17: dark navy text, not the accent */
html:not([data-theme="dark"]) .ug-look .frappe-control .ql-toolbar { border-bottom: 0; border-radius: var(--ug-input-radius) var(--ug-input-radius) 0 0; }
html:not([data-theme="dark"]) .ug-look .frappe-control .ql-container { border-radius: 0 0 var(--ug-input-radius) var(--ug-input-radius); }
html:not([data-theme="dark"]) .ug-look .frappe-control .form-control:hover { border-color: var(--ug-fhv); }
html:not([data-theme="dark"]) .ug-look .frappe-control .form-control:focus {
	border-color: var(--ug-fa); box-shadow: 0 0 0 2px var(--ug-fr); outline: none; }
/* 2026-12-16: read-only values - grey filled box, no edge (Frappe UI disabled input) */
html:not([data-theme="dark"]) .ug-look .frappe-control .like-disabled-input,
html:not([data-theme="dark"]) .ug-look .frappe-control .form-control[disabled],
html:not([data-theme="dark"]) .ug-look .frappe-control .form-control[readonly] {
	background: var(--ug-readonly-bg); border: 1px solid var(--ug-readonly-bg); border-radius: var(--ug-input-radius);
	color: var(--ug-text); box-shadow: none; }
/* 2026-12-16: tick boxes - same edge, near-black when ticked */
html:not([data-theme="dark"]) .ug-look .frappe-control input[type="checkbox"] { border-color: var(--ug-input-border); accent-color: var(--ug-fa); }
html:not([data-theme="dark"]) .ug-look .frappe-control input[type="checkbox"]:checked { background-color: var(--ug-fa); border-color: var(--ug-fa); }
/* 2026-12-16: tabs - grey, the open one near-black with a near-black underline */
html:not([data-theme="dark"]) .ug-look .form-tabs-list { border-bottom-color: var(--ug-fl); }
html:not([data-theme="dark"]) .ug-look .form-tabs .nav-link { color: var(--ug-flb); font-weight: 500; }
html:not([data-theme="dark"]) .ug-look .form-tabs .nav-link:hover { color: var(--ug-fa); }
/* 2026-12-17: tabs as Frappe UI pills - soft tint on hover, accent pill when open, no underline */
html:not([data-theme="dark"]) .ug-look .form-tabs.nav, html:not([data-theme="dark"]) .ug-look .form-tabs .nav { flex-wrap: wrap; justify-content: flex-start; gap: var(--margin-xs);  /* 2026-12-17: the tab list itself is ul.nav.form-tabs */
	padding: var(--padding-xs) 0; }  /* 2026-12-17: pills sit close together, left to right */
html:not([data-theme="dark"]) .ug-look .form-tabs .nav-item { flex: none; margin: 0; }
html:not([data-theme="dark"]) .ug-look .form-tabs .nav-link { border: 0 !important; border-radius: var(--ug-radius) !important;
	padding: var(--padding-xs) var(--padding-md) !important; margin: 0 !important; transition: background .12s, color .12s; }  /* 2026-12-17: margin 0 - Frappe spaces tabs with a side margin */
html:not([data-theme="dark"]) .ug-look .form-tabs .nav-link:hover { background: var(--ug-fs); }
html:not([data-theme="dark"]) .ug-look .form-tabs .nav-link.active { color: var(--ug-input-bg); font-weight: 600;
	background: var(--ug-fa); box-shadow: var(--shadow-sm); }  /* 2026-12-17: open tab = solid accent pill, white text */
/* 2026-12-16: main button - Frappe UI solid near-black (this form only; the dashboard keeps its accent) */
html:not([data-theme="dark"]) .ug-look .page-head .page-actions .btn-primary {
	background: var(--ug-fa); border-color: var(--ug-fa); color: var(--ug-input-bg); border-radius: var(--ug-input-radius); box-shadow: none; }
html:not([data-theme="dark"]) .ug-look .page-head .page-actions .btn-primary:hover { opacity: .88; }
html:not([data-theme="dark"]) .ug-look .page-head .page-actions .btn-default, html:not([data-theme="dark"]) .ug-look .form-section .btn-default {
	border-radius: var(--ug-input-radius); }
/* 2026-12-16: child tables - framed by the form line, light heading row */
html:not([data-theme="dark"]) .ug-look .form-grid { border: 1px solid var(--ug-fl); border-radius: var(--ug-input-radius); }
html:not([data-theme="dark"]) .ug-look .form-grid .grid-heading-row { background: var(--ug-fs); color: var(--ug-fh);  /* 2026-12-17: tinted table heading */
	font-weight: 500; border-bottom-color: var(--ug-fl); }
html:not([data-theme="dark"]) .ug-look .form-grid .grid-row { border-bottom-color: var(--ug-fl); }
html:not([data-theme="dark"]) .ug-look .form-grid .grid-row .static-area { color: var(--ug-fh); }  /* 2026-12-17: navy text */
/* 2026-12-17: user - "list view accha karo": UG list pages redesigned in the dashboard style. Soft brand wash behind; the
   filters on their own white card; quiet uppercase column labels; every record its own white card with a left edge in its
   status colour (from UG Settings), lifting on hover. All colours from UG Settings (dashboard colours). */
html:not([data-theme="dark"]) body.ug-list-look .page-body, html:not([data-theme="dark"]) body.ug-list-look .page-head { background: var(--ug-fp); }  /* 2026-12-17: wash */
html:not([data-theme="dark"]) body.ug-list-look .layout-main-section.layout-main-list { background: transparent; border: 0; box-shadow: none;
	margin: var(--margin-sm) var(--margin-md) var(--margin-md); }  /* 2026-12-17: no frame - the cards inside carry the look */
/* 2026-12-17: filter card */
html:not([data-theme="dark"]) body.ug-list-look .layout-main-list .page-form { background: var(--ug-card-bg, var(--ug-input-bg)); border: 1px solid var(--ug-fl);
	border-radius: var(--ug-radius); box-shadow: var(--shadow-sm); padding: var(--padding-md) var(--padding-md) var(--padding-sm); margin: 0 0 var(--margin-md); }
html:not([data-theme="dark"]) body.ug-list-look .page-form .form-control, html:not([data-theme="dark"]) body.ug-list-look .filter-section .btn,
html:not([data-theme="dark"]) body.ug-list-look .sort-selector .btn {
	background: var(--ug-input-bg); border: 1px solid var(--ug-input-border); border-radius: var(--ug-input-radius); box-shadow: none; }
html:not([data-theme="dark"]) body.ug-list-look .page-form .form-control:hover { border-color: var(--ug-fhv); }
html:not([data-theme="dark"]) body.ug-list-look .page-form .form-control:focus { border-color: var(--ug-fa); box-shadow: 0 0 0 2px var(--ug-fr); }
html:not([data-theme="dark"]) body.ug-list-look .frappe-list, html:not([data-theme="dark"]) body.ug-list-look .frappe-list .result-container,
html:not([data-theme="dark"]) body.ug-list-look .frappe-list .result { background: transparent; border: 0; }
/* 2026-12-17: column labels - no band, small uppercase spaced text like the dashboard's chips */
html:not([data-theme="dark"]) body.ug-list-look .frappe-list .list-row-head { background: var(--ug-fp); border: 0; padding-bottom: var(--padding-xs); }  /* 2026-12-28: page colour, not transparent - Frappe keeps it stuck on top while scrolling and rows showed through */
html:not([data-theme="dark"]) body.ug-list-look .frappe-list .list-row-head .level-left { background: transparent; }
html:not([data-theme="dark"]) body.ug-list-look .frappe-list .list-row-head .level-right { background: var(--ug-fp); }  /* 2026-12-17: Frappe's sticky right column must cover what scrolls under it */
html:not([data-theme="dark"]) body.ug-list-look .frappe-list .list-row-head .list-row-col, html:not([data-theme="dark"]) body.ug-list-look .frappe-list .list-row-head .list-subject,
html:not([data-theme="dark"]) body.ug-list-look .frappe-list .list-row-head .list-count {
	color: var(--ug-flb); font-size: var(--text-xs); font-weight: 700; text-transform: uppercase; letter-spacing: .06em; }
html:not([data-theme="dark"]) body.ug-list-look .frappe-list .list-row-container:has(.list-row-head) { border: 0; background: var(--ug-fp); }  /* 2026-12-28: the stuck header's box solid too */
/* 2026-12-17: record cards - white, rounded, hairline edge, left edge in the status colour, lift + brand edge on hover */
html:not([data-theme="dark"]) body.ug-list-look .frappe-list .list-row-container:not(:has(.list-row-head)) {
	--ug-sec: var(--ug-fl); background: var(--ug-card-bg, var(--ug-input-bg)); border: 1px solid var(--ug-fl); border-left: 4px solid var(--ug-sec);
	border-radius: var(--ug-radius); margin-bottom: var(--margin-sm); box-shadow: var(--shadow-xs, none);
	min-width: 100%; width: fit-content;  /* 2026-12-17: wide lists - the card spans the whole scroll width (was clipped) */
	transition: box-shadow .15s, transform .15s, border-color .15s; }
html:not([data-theme="dark"]) body.ug-list-look .frappe-list .list-row-container:not(:has(.list-row-head)):hover {
	border-color: var(--ug-fhv); border-left-color: var(--ug-sec); box-shadow: var(--shadow-md); transform: translateY(-1px); }
html:not([data-theme="dark"]) body.ug-list-look .frappe-list .list-row-container:has(.indicator-pill.green) { --ug-sec: var(--ug-green); }
html:not([data-theme="dark"]) body.ug-list-look .frappe-list .list-row-container:has(.indicator-pill.blue) { --ug-sec: var(--ug-blue); }
html:not([data-theme="dark"]) body.ug-list-look .frappe-list .list-row-container:has(.indicator-pill.orange) { --ug-sec: var(--ug-orange); }
html:not([data-theme="dark"]) body.ug-list-look .frappe-list .list-row-container:has(.indicator-pill.yellow) { --ug-sec: var(--ug-amber); }
html:not([data-theme="dark"]) body.ug-list-look .frappe-list .list-row-container:has(.indicator-pill.red) { --ug-sec: var(--ug-red); }
html:not([data-theme="dark"]) body.ug-list-look .frappe-list .list-row-container:has(.indicator-pill.purple) { --ug-sec: var(--ug-violet); }
html:not([data-theme="dark"]) body.ug-list-look .frappe-list .list-row-container:has(.indicator-pill.pink) { --ug-sec: var(--ug-pink); }
html:not([data-theme="dark"]) body.ug-list-look .frappe-list .list-row-container:has(.indicator-pill.cyan) { --ug-sec: var(--ug-cyan); }
html:not([data-theme="dark"]) body.ug-list-look .frappe-list .list-row-container:has(.indicator-pill.gray) { --ug-sec: var(--ug-input-border); }  /* 2026-12-17: grey = neutral, a light edge */
html:not([data-theme="dark"]) body.ug-list-look .frappe-list .list-row-container:not(:has(.list-row-head)) .list-row {
	padding-top: var(--padding-sm); padding-bottom: var(--padding-sm); background: transparent; border: 0; }  /* 2026-12-17: compact cards */
html:not([data-theme="dark"]) body.ug-list-look .frappe-list .list-row-container:not(:has(.list-row-head)) .list-row:hover { background: transparent; }
html:not([data-theme="dark"]) body.ug-list-look .frappe-list .list-row .list-subject a, html:not([data-theme="dark"]) body.ug-list-look .frappe-list .list-row .list-subject .bold {
	color: var(--ug-fh); font-weight: 600; }  /* 2026-12-17: record name in the heading colour */
html:not([data-theme="dark"]) body.ug-list-look .frappe-list .list-row .list-subject a:hover { color: var(--ug-fa); text-decoration: none; }
html:not([data-theme="dark"]) body.ug-list-look .frappe-list .list-row:not(.list-row-head) .list-row-col { color: var(--ug-text); }
html:not([data-theme="dark"]) body.ug-list-look .frappe-list .list-row .level-right, html:not([data-theme="dark"]) body.ug-list-look .frappe-list .list-row .comment-count,
html:not([data-theme="dark"]) body.ug-list-look .frappe-list .list-row .modified { color: var(--text-muted); }  /* 2026-12-17: time / comments quieter */
html:not([data-theme="dark"]) body.ug-list-look .frappe-list .list-row-container:not(:has(.list-row-head)) .level-right {
	background: var(--ug-card-bg, var(--ug-input-bg)); }  /* 2026-12-17: sticky right column = card colour, covers scrolled columns */
html:not([data-theme="dark"]) body.ug-list-look .frappe-list .indicator-pill { font-weight: 600; }  /* 2026-12-17: status pills a touch bolder */
/* 2026-12-17: paging - a rounded pill group at the bottom, the chosen size in the brand colour */
html:not([data-theme="dark"]) body.ug-list-look .list-paging-area { border: 0; background: transparent; padding: var(--padding-sm) 0; }
html:not([data-theme="dark"]) body.ug-list-look .list-paging-area .btn-group { background: var(--ug-card-bg, var(--ug-input-bg)); border: 1px solid var(--ug-fl);
	border-radius: var(--ug-radius); padding: 2px; box-shadow: var(--shadow-sm); }
html:not([data-theme="dark"]) body.ug-list-look .list-paging-area .btn-group .btn { border-radius: var(--ug-input-radius) !important; background: transparent; border: 0; }
html:not([data-theme="dark"]) body.ug-list-look .list-paging-area .btn-paging.btn-info { background: var(--ug-fa); color: var(--ug-input-bg); }
/* 2026-12-17: main button and tick boxes in the brand colour */
html:not([data-theme="dark"]) body.ug-list-look .page-head .page-actions .btn-primary {
	background: var(--ug-fa); border-color: var(--ug-fa); color: var(--ug-input-bg); border-radius: var(--ug-input-radius); }
html:not([data-theme="dark"]) body.ug-list-look .frappe-list input[type="checkbox"]:checked { background-color: var(--ug-fa) !important; border-color: var(--ug-fa) !important; }  /* 2026-12-17: !important - Frappe's grey tick won */
/* 2026-12-17: user - after "select all" the rows stayed grey and nobody could tell they were picked: a picked record card is
   tinted in the brand soft colour with a brand edge all round */
html:not([data-theme="dark"]) body.ug-list-look .frappe-list .list-row-container:not(:has(.list-row-head)):has(.list-row-checkbox:checked) {
	background: var(--ug-fs); border-color: var(--ug-fa); border-left-color: var(--ug-fa); box-shadow: 0 0 0 1px var(--ug-fa); }
html:not([data-theme="dark"]) body.ug-list-look .frappe-list .list-row-container:not(:has(.list-row-head)):has(.list-row-checkbox:checked) .level-right,
html:not([data-theme="dark"]) body.ug-list-look .frappe-list .list-row-container:not(:has(.list-row-head)):has(.list-row-checkbox:checked) .list-row {
	background: var(--ug-fs); }  /* 2026-12-17: the whole card, sticky right column included */
`);

// 2026-12-17: user - "better UI for all the reports, same colours as the dashboard and UG UI": the query reports of the app and
// every report in the Underground side menu (Stock Balance, General Ledger ...) - and the Report view of the UG doctypes -
// get the dashboard look: filters in a white card, summary numbers as tinted stat cards, chart and table in white cards,
// brand-tinted table heading, striped rows, a bold totals row. Same switch as the form / list look (UG Settings -> Form Look).
function ug_report_look() {
	const ui = frappe.boot.ug_ui || {}, r = frappe.get_route() || [];
	const on = cint(ui.form_look) && ((r[0] === "query-report" && (ui.reports || []).includes(r[1]))  // 2026-12-17: query reports
		|| (r[0] === "List" && r[2] === "Report" && (ui.doctypes || []).includes(r[1])));  // 2026-12-17: Report view of a UG doctype
	$("body").toggleClass("ug-report-look", !!on);  // 2026-12-17: every report rule below hangs on this class
	// 2026-12-18: user - "remove the column totals of all reports": Total row hidden (UG Settings -> Reports: Show Column Totals Row)
	$("body").toggleClass("ug-report-no-total", !!on && !cint(ui.report_column_totals));
}
frappe.router.on("change", ug_report_look);  // 2026-12-17: on every page change
$(ug_report_look);  // 2026-12-17: and on the first page load

// 2026-12-18: user - "make all the reports easy and better". On the same reports (UG + the UG menu's):
//  - columns fit their text (heading or longest value, up to UG Settings -> Reports: Widest Column), so names are not cut;
//  - the column search row (empty boxes under the heading) starts hidden; a "Search in Columns" button shows / hides it;
//  - a "Clear Filters" button puts every filter back to its starting value;
//  - the number of rows shows next to the title.
// Switches: UG Settings -> Reports: Fit Columns / Widest Column / Show Column Search Row.
function ug_is_report_page(report) {
	const ui = frappe.boot.ug_ui || {};
	return cint(ui.form_look) && report && (ui.reports || []).includes(report.report_name);  // 2026-12-18: same list as the look
}
function ug_fit_columns(dt) {
	const ui = frappe.boot.ug_ui || {}, cap = cint(ui.report_col_max_width);
	if (!cint(ui.report_fit_columns) || !dt || !dt.datamanager) return;  // 2026-12-18: switch off - Frappe's widths
	dt.datamanager.getColumns().forEach((col) => {
		if (["_rowIndex", "_checkbox"].includes(col.id)) return;  // 2026-12-18: row number / tick columns stay as they are
		const i = col.colIndex;
		let need = 0;
		// 2026-12-18: widest text in the column - heading, shown rows and the total row (scrollWidth = full text width)
		dt.wrapper.querySelectorAll(`.dt-cell__content--header-${i}, .dt-cell__content--col-${i}`).forEach((el) => {
			// 2026-12-18: + the cell's own borders (offsetWidth - clientWidth) - the CSS width counts them
			if (el.closest(".dt-row-filter")) return;
			// 2026-12-18: true width of the text (a Range measures it even where the cell cuts it with "..."), plus the
			// cell's own padding and borders
			const range = document.createRange();
			range.selectNodeContents(el);
			const cs = getComputedStyle(el);
			const extra = ["paddingLeft", "paddingRight", "borderLeftWidth", "borderRightWidth"].reduce((t, k) => t + (parseFloat(cs[k]) || 0), 0);
			need = Math.max(need, range.getBoundingClientRect().width + extra);
		});
		if (!need) return;
		// 2026-12-18: scrollWidth already counts the cell's own padding; never wider than the setting
		const width = Math.ceil(cap ? Math.min(need, cap) : need);
		if (Math.abs(width - (col.width || 0)) < 2) return;  // 2026-12-18: already right
		dt.datamanager.updateColumn(i, { width });  // 2026-12-18: same calls as Frappe's double-click "fit" on a column edge
		dt.columnmanager.setColumnHeaderWidth(i);
		dt.columnmanager.setColumnWidth(i);
	});
	dt.style.setBodyStyle();  // 2026-12-18: table width follows the new column widths
}
function ug_report_extras(report) {
	if (!ug_is_report_page(report) || !report.datatable) return;
	const ui = frappe.boot.ug_ui || {}, dt = report.datatable;
	// 2026-12-18: the table draws its rows a moment later - measure on the next frames, once the first row is there
	const when_drawn = (fn, left) => dt.wrapper.querySelector(".dt-row-0") || !left ? fn() : requestAnimationFrame(() => when_drawn(fn, left - 1));
	when_drawn(() => {
		ug_fit_columns(dt);
		if (document.fonts) document.fonts.ready.then(() => ug_fit_columns(dt));  // 2026-12-18: again once the web font is in (wider letters)
		if (!report.ug_search_set) {  // 2026-12-18: once per report page - the starting state of the column search row
			report.ug_search_set = true;
			dt.columnmanager.toggleFilter(!!cint(ui.report_column_search));
		}
	}, 120);  // 2026-12-18: frames to wait at most (about 2 s)
	const rows = (dt.datamanager.getRows() || []).length;  // 2026-12-18: rows in the report
	report.page.set_indicator(__("{0} rows", [rows]), rows ? "blue" : "gray");
	if (report.ug_buttons) return;  // 2026-12-18: buttons added once per report page
	report.ug_buttons = true;
	report.page.add_inner_button(__("Search in Columns"), () => {  // 2026-12-18: show / hide the column search row
		const d = report.datatable, show = !d.columnmanager.isFilterShown;
		if (!show) {  // 2026-12-18: hiding it also clears what was typed, so no hidden search keeps rows out
			d.wrapper.querySelectorAll(".dt-filter").forEach((el) => { el.value = ""; });
			d.columnmanager.applyFilter({});
		}
		d.columnmanager.toggleFilter(show);
	});
	report.page.add_inner_button(__("Clear Filters"), () => {  // 2026-12-18: every filter back to its starting value
		(report.filters || []).forEach((f) => f.df && f.df.fieldtype !== "Break" && f.set_value(f.df.default || ""));
	});
}
// 2026-12-18: the report page code (report bundle) loads on the first report; hook its table render once it is there
function ug_hook_query_report() {
	const QR = frappe.views && frappe.views.QueryReport;
	if (!QR || QR.prototype.ug_hooked) return !!QR;
	QR.prototype.ug_hooked = true;
	const render = QR.prototype.render_datatable;
	QR.prototype.render_datatable = function () {
		const out = render.apply(this, arguments);
		ug_report_extras(this);  // 2026-12-18: after every render (first load, filter change, refresh)
		return out;
	};
	if (frappe.query_report && frappe.query_report.datatable) ug_report_extras(frappe.query_report);  // 2026-12-18: already drawn
	return true;
}
frappe.router.on("change", () => {  // 2026-12-18: on a report page, hook as soon as the report bundle is there
	if ((frappe.get_route() || [])[0] !== "query-report" || ug_hook_query_report()) return;
	let tries = 0;  // 2026-12-18: the bundle is still loading - look again shortly
	const wait = setInterval(() => { if (ug_hook_query_report() || ++tries > 40) clearInterval(wait); }, 250);
});
frappe.dom.set_style(`
html:not([data-theme="dark"]) body.ug-report-look .page-body, html:not([data-theme="dark"]) body.ug-report-look .page-head { background: var(--ug-fp); }  /* 2026-12-17: dashboard page colour */
html:not([data-theme="dark"]) body.ug-report-look .layout-main-section { background: transparent; border: 0; box-shadow: none; }
/* 2026-12-17: filters - one white card, white boxes with the form edge and focus ring */
html:not([data-theme="dark"]) body.ug-report-look .page-form { background: var(--ug-card-bg); border: 1px solid var(--ug-fl);
	border-radius: var(--ug-radius, var(--border-radius-lg)); box-shadow: var(--shadow-sm); padding: var(--padding-sm) var(--padding-md); margin-bottom: var(--margin-md); }
html:not([data-theme="dark"]) body.ug-report-look .page-form .form-control { background: var(--ug-input-bg, var(--ug-card-bg));
	border: 1px solid var(--ug-input-border, var(--ug-fl)); border-radius: var(--ug-input-radius, var(--border-radius)); color: var(--ug-fh); }
html:not([data-theme="dark"]) body.ug-report-look .page-form .form-control:hover { border-color: var(--ug-fhv); }
html:not([data-theme="dark"]) body.ug-report-look .page-form .form-control:focus { border-color: var(--ug-fa); box-shadow: 0 0 0 2px var(--ug-fr); }
/* 2026-12-17: summary numbers - stat cards as on the dashboard, tinted by their colour, coloured top edge */
html:not([data-theme="dark"]) body.ug-report-look .report-summary { background: transparent; border: 0; padding: 0; margin: 0 0 var(--margin-md);
	display: flex; flex-wrap: wrap; gap: var(--margin-md); justify-content: flex-start; }
html:not([data-theme="dark"]) body.ug-report-look .report-summary .summary-item { --ug-sec: var(--ug-brand); flex: 1 1 180px; margin: 0;
	background: color-mix(in srgb, var(--ug-sec) calc(var(--ug-card-tint, 13) * 1%), var(--ug-card-bg)); border: 1px solid var(--ug-fl);
	border-top: 4px solid var(--ug-sec); border-radius: var(--ug-radius, var(--border-radius-lg)); box-shadow: var(--shadow-sm); padding: var(--padding-md); text-align: left; }
html:not([data-theme="dark"]) body.ug-report-look .report-summary .summary-item:has(.green) { --ug-sec: var(--ug-green); }
html:not([data-theme="dark"]) body.ug-report-look .report-summary .summary-item:has(.red) { --ug-sec: var(--ug-red); }
html:not([data-theme="dark"]) body.ug-report-look .report-summary .summary-item:has(.orange) { --ug-sec: var(--ug-orange); }
html:not([data-theme="dark"]) body.ug-report-look .report-summary .summary-item:has(.yellow) { --ug-sec: var(--ug-amber); }
html:not([data-theme="dark"]) body.ug-report-look .report-summary .summary-item:has(.purple) { --ug-sec: var(--ug-violet); }
html:not([data-theme="dark"]) body.ug-report-look .report-summary .summary-item:has(.pink) { --ug-sec: var(--ug-pink); }
html:not([data-theme="dark"]) body.ug-report-look .report-summary .summary-item:has(.cyan) { --ug-sec: var(--ug-cyan); }
html:not([data-theme="dark"]) body.ug-report-look .report-summary .summary-item:has(.gray), html:not([data-theme="dark"]) body.ug-report-look .report-summary .summary-item:has(.text-muted) { --ug-sec: var(--ug-gray); }
html:not([data-theme="dark"]) body.ug-report-look .report-summary .summary-label { color: var(--ug-flb); font-size: var(--text-xs); font-weight: 600;
	text-transform: uppercase; letter-spacing: .04em; }
html:not([data-theme="dark"]) body.ug-report-look .report-summary .summary-value { color: var(--ug-sec) !important; font-size: var(--text-2xl); font-weight: 700; }
html:not([data-theme="dark"]) body.ug-report-look .report-summary .summary-separator { display: none; }  /* 2026-12-17: the cards split themselves */
/* 2026-12-17: Frappe fixes the card height - let it grow with the label and number */
html:not([data-theme="dark"]) body.ug-report-look .report-summary, html:not([data-theme="dark"]) body.ug-report-look .report-summary .summary-item {
	height: auto !important; min-height: 0; overflow: visible; }
html:not([data-theme="dark"]) body.ug-report-look .report-summary .summary-item .summary-label,
html:not([data-theme="dark"]) body.ug-report-look .report-summary .summary-item .summary-value { line-height: 1.3; height: auto; margin: 0 0 var(--margin-xs); white-space: normal; }
/* 2026-12-18: the amount stays on one line (the ₹ sign had dropped onto its own line) */
html:not([data-theme="dark"]) body.ug-report-look .report-summary .summary-item .summary-value { white-space: nowrap; font-size: var(--text-xl); }
/* 2026-12-17: chart and table - white cards */
html:not([data-theme="dark"]) body.ug-report-look .chart-wrapper { background: var(--ug-card-bg); border: 1px solid var(--ug-fl);
	border-radius: var(--ug-radius, var(--border-radius-lg)); box-shadow: var(--shadow-sm); padding: var(--padding-md); margin-bottom: var(--margin-md); }
html:not([data-theme="dark"]) body.ug-report-look .report-wrapper, html:not([data-theme="dark"]) body.ug-report-look .report-view .result {
	background: var(--ug-card-bg); border: 1px solid var(--ug-fl); border-radius: var(--ug-radius, var(--border-radius-lg)); box-shadow: var(--shadow-sm); overflow: hidden; }
html:not([data-theme="dark"]) body.ug-report-look .datatable { border: 0; --dt-border-color: var(--ug-fl); }
html:not([data-theme="dark"]) body.ug-report-look .datatable .dt-cell { border-color: var(--ug-fl); }
/* 2026-12-17: heading row - brand soft tint, small bold heading-colour capitals */
html:not([data-theme="dark"]) body.ug-report-look .datatable .dt-header .dt-cell--header, html:not([data-theme="dark"]) body.ug-report-look .datatable .dt-header .dt-row-header .dt-cell {
	background: var(--ug-fs); color: var(--ug-fh); font-size: var(--text-xs); font-weight: 700; text-transform: uppercase; letter-spacing: .03em; }
/* 2026-12-17: Frappe paints the heading text box and the heading row grey too - same tint there, white beyond the last column */
html:not([data-theme="dark"]) body.ug-report-look .datatable .dt-header .dt-cell--header .dt-cell__content { background: transparent; font-weight: 700; }
html:not([data-theme="dark"]) body.ug-report-look .datatable .dt-header .dt-row-header { background: var(--ug-card-bg); }
html:not([data-theme="dark"]) body.ug-report-look .datatable .dt-row-filter .dt-cell { background: var(--ug-card-bg); }
body.ug-report-no-total .datatable .dt-footer { display: none !important; }  /* 2026-12-18: no Total row */
/* 2026-12-18: Frappe forces the column search row to show; obey the table's own hide ("Search in Columns" button) */
body.ug-report-look .datatable .dt-row-filter[style*="display: none"] { display: none !important; }
/* 2026-12-17: row number column - the bigger UG font cut "10" to "1.."; tighter padding, no dots */
html:not([data-theme="dark"]) body.ug-report-look .datatable .dt-cell--col-0 .dt-cell__content { padding-left: var(--padding-xs); padding-right: var(--padding-xs);
	text-overflow: clip; text-align: center; }
html:not([data-theme="dark"]) body.ug-report-look .datatable .dt-filter { background: var(--ug-input-bg, var(--ug-card-bg)); border: 1px solid var(--ug-input-border, var(--ug-fl));
	border-radius: var(--ug-input-radius, var(--border-radius)); }
html:not([data-theme="dark"]) body.ug-report-look .datatable .dt-filter:focus { border-color: var(--ug-fa); box-shadow: 0 0 0 2px var(--ug-fr); }
/* 2026-12-17: body rows - navy text, light stripes, brand tint on hover, row number muted */
html:not([data-theme="dark"]) body.ug-report-look .datatable .dt-scrollable .dt-cell { color: var(--ug-fh); background: var(--ug-card-bg); }
html:not([data-theme="dark"]) body.ug-report-look .datatable .dt-scrollable .dt-row:nth-child(even) .dt-cell { background: color-mix(in srgb, var(--ug-fs) 35%, var(--ug-card-bg)); }
html:not([data-theme="dark"]) body.ug-report-look .datatable .dt-scrollable .dt-row:hover .dt-cell { background: var(--ug-fs); }
html:not([data-theme="dark"]) body.ug-report-look .datatable .dt-cell--col-0 .dt-cell__content { color: var(--text-muted); }
html:not([data-theme="dark"]) body.ug-report-look .datatable .dt-cell__content a { color: var(--ug-fa); font-weight: 600; }
/* 2026-12-17: totals row - bold, brand dark, brand line above */
html:not([data-theme="dark"]) body.ug-report-look .datatable .dt-footer .dt-cell { background: var(--ug-fs); color: var(--ug-brand-dark); font-weight: 700;
	border-top: 2px solid var(--ug-fa); }
/* 2026-12-18: user - "make the reports easy": the footer help ("For comparison, use >5 ...") and run time are hidden */
html:not([data-theme="dark"]) body.ug-report-look .report-footer { display: none; }
/* 2026-12-17: buttons on the page head - brand main button, soft secondary buttons */
html:not([data-theme="dark"]) body.ug-report-look .page-head .page-actions .btn-primary { background: var(--ug-fa); border-color: var(--ug-fa);
	color: var(--ug-card-bg); border-radius: var(--ug-input-radius, var(--border-radius)); }
html:not([data-theme="dark"]) body.ug-report-look .page-head .page-actions .btn-default, html:not([data-theme="dark"]) body.ug-report-look .page-head .page-actions .btn-secondary {
	background: var(--ug-fs); color: var(--ug-brand-dark); border-radius: var(--ug-input-radius, var(--border-radius)); }
html:not([data-theme="dark"]) body.ug-report-look .page-head .page-actions .btn-default:hover, html:not([data-theme="dark"]) body.ug-report-look .page-head .page-actions .btn-secondary:hover {
	background: var(--ug-fa); color: var(--ug-card-bg); }
`);

// 2026-12-15: user's ask - a better view of the UG forms on a phone. Switch: UG Settings -> Phone: Compact Form Layout.
// The phone check is Frappe's own (frappe.is_mobile), so no screen width is written here.
function ug_phone_class() {
	const on = cint((frappe.boot.ug_ui || {}).phone_layout) && frappe.is_mobile();  // 2026-12-15: switch on + phone screen
	document.body.classList.toggle("ug-phone", !!on);  // 2026-12-15: every phone rule below hangs on this class
	document.body.classList.toggle("ug-mobile", frappe.is_mobile());  // 2026-12-15: phone screen, for fixes that need no switch
}
// 2026-12-15: fix - on a phone, Notification in the side menu showed nothing: Frappe opens the list inside the side menu
// and closes the menu (0 wide, overflow hidden) in the same tap, so the list was cut off. On a phone the list now sits on
// top of the page, full screen; its X closes it as before.
frappe.dom.set_style(`
body.ug-mobile .body-sidebar .dropdown-notifications .notifications-list { position: fixed; top: 0; left: 0; width: 100%;
	min-height: 0; z-index: 1050; }`);
$(document).on("app_ready", ug_phone_class);  // 2026-12-15: set once the boot is in
$(window).on("resize orientationchange", frappe.utils.debounce(ug_phone_class, 200));  // 2026-12-15: phone turned / window resized
frappe.dom.set_style(`
/* 2026-12-15: phone - slimmer section cards, so the fields get the screen width */
body.ug-phone .page-container .form-section.visible-section, body.ug-phone .page-container .form-dashboard-section {
	margin: var(--margin-sm) var(--margin-xs) 0; padding-left: var(--padding-sm); padding-right: var(--padding-sm); }
/* 2026-12-15: phone - the 13 site tabs as small chips: fewer rows at the top (still wrapping, no sideways scrollbar) */
body.ug-phone .form-tabs-list { padding-left: var(--padding-xs); padding-right: var(--padding-xs); }
body.ug-phone .form-tabs-list .form-tabs { column-gap: var(--margin-xs); }
body.ug-phone .form-tabs-list .form-tabs .nav-item .nav-link { padding: var(--padding-xs) var(--padding-sm); font-size: var(--text-sm);
	margin: 0; }
/* 2026-12-15: phone - no help text under the fields or section headings (user: no help text on forms) */
body.ug-phone .page-container .frappe-control .help-box, body.ug-phone .page-container .form-section-description { display: none !important; }
/* 2026-12-15: phone - tighter gap between fields */
body.ug-phone .page-container .frappe-control .form-group { margin-bottom: var(--margin-sm); }
body.ug-phone .page-container .frappe-control .control-label { margin-bottom: var(--margin-xs); }
/* 2026-12-15: phone - full document title on two lines instead of "PATAS/KHAD..." */
body.ug-phone .page-head li:has(> .title-text-form) { white-space: normal; }
body.ug-phone .page-head .title-text-form { white-space: normal; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical;
	font-size: var(--text-md); line-height: 1.25; word-break: break-word; }
/* 2026-12-15: user's ask - reports on a phone: filters two per row instead of one */
body.ug-phone #page-query-report .page-form { padding: var(--padding-xs) var(--padding-sm); }
body.ug-phone #page-query-report .page-form .frappe-control { width: 50%; padding-right: var(--padding-xs); margin-bottom: var(--margin-xs); }
/* 2026-12-15: report summary numbers two per row, smaller */
body.ug-phone #page-query-report .report-summary { gap: var(--margin-sm); padding: var(--padding-sm); justify-content: flex-start; }
body.ug-phone #page-query-report .report-summary .summary-item { width: calc(50% - var(--margin-sm)); margin: 0; }
body.ug-phone #page-query-report .report-summary .summary-label { font-size: var(--text-xs); }
body.ug-phone #page-query-report .report-summary .summary-value { font-size: var(--text-xl); }
/* 2026-12-15: report chart - less padding around it */
body.ug-phone #page-query-report .chart-wrapper { padding: var(--padding-xs); }
/* 2026-12-15: user's ask - list views on a phone: each record a card with a bigger tap area (the header row stays as it is) */
body.ug-phone[data-route^="List/"] .result { padding-bottom: var(--padding-sm); }
body.ug-phone[data-route^="List/"] .frappe-list .result-container .result .list-row-container:not(:has(.list-row-head)) { margin: var(--margin-sm) var(--margin-sm) 0; width: auto; min-width: 0;
	border: 1px solid var(--border-color); border-radius: var(--border-radius-lg); background: var(--card-bg); box-shadow: var(--shadow-xs, var(--shadow-sm)); }
body.ug-phone[data-route^="List/"] .frappe-list .result-container .result .list-row-container:not(:has(.list-row-head)) .list-row { padding: var(--padding-sm) var(--padding-xs);
	height: auto; border-bottom: 0; }
body.ug-phone[data-route^="List/"] .frappe-list .result-container .result .list-row-container .list-row:hover { background: transparent; }
/* 2026-12-15: list card - the title on its own line (wraps, not cut off), the details (site, node, date ...) flow under it */
body.ug-phone[data-route^="List/"] .frappe-list .result-container .result .list-row-container:not(:has(.list-row-head)) .level-left {
	display: flex; flex-wrap: wrap; align-items: center; row-gap: var(--margin-xs); white-space: normal; overflow: visible; min-width: 0; }
body.ug-phone[data-route^="List/"] .frappe-list .result-container .result .list-row-container:not(:has(.list-row-head)) .list-subject {
	flex: 1 1 100%; min-width: 0; white-space: normal; overflow: visible; }  /* 2026-12-15: title row takes the full width */
/* 2026-12-15: list - no select tick boxes on a phone (bulk select stays on the computer), so title and details line up */
body.ug-phone[data-route^="List/"] .frappe-list .list-row .select-like, body.ug-phone[data-route^="List/"] .frappe-list .list-row-head .select-like {
	display: none; }
/* 2026-12-15: list card - each detail (site, node, date ...) on its own line, no "•" between them */
body.ug-phone[data-route^="List/"] .frappe-list .result-container .result .list-row-container:not(:has(.list-row-head)) .mobile-layout {
	flex: 1 1 100%; margin-left: 0 !important; padding-left: 0 !important; }  /* 2026-12-15: !important - Frappe's rule is more specific */
body.ug-phone[data-route^="List/"] .frappe-list .result-container .result .list-row-container:not(:has(.list-row-head)) .mobile-layout-seperator::after {
	content: none !important; display: none !important; }
body.ug-phone[data-route^="List/"] .frappe-list .result-container .result .list-row-container:not(:has(.list-row-head)) .mobile-layout .list-row-col {
	text-align: left !important; justify-content: flex-start !important; }  /* 2026-12-15: numbers (e.g. site ageing) left like the rest */
body.ug-phone[data-route^="List/"] .frappe-list .result-container .result .list-row-container:not(:has(.list-row-head)) .list-subject .level-item:not(.select-like),
body.ug-phone[data-route^="List/"] .frappe-list .result-container .result .list-row-container:not(:has(.list-row-head)) .list-subject a {
	white-space: normal; overflow: visible; text-overflow: clip; word-break: break-word; }  /* 2026-12-15: long titles wrap */
body.ug-phone[data-route^="List/"] .frappe-list .result-container .result .list-row-container:not(:has(.list-row-head)) .mobile-layout {
	max-width: 100%; min-width: 0; }  /* 2026-12-15: a long detail is shortened with "..." inside the card */
/* 2026-12-15: list - the ID search box uses the free width of its row */
body.ug-phone[data-route^="List/"] .mobile-id-filter { flex: 1; margin-right: var(--margin-sm); }
body.ug-phone[data-route^="List/"] .mobile-id-filter .frappe-control { width: 100%; max-width: none; }
/* 2026-12-15: list - full list name on two lines instead of "UG Material Req..." */
body.ug-phone[data-route^="List/"] .page-head .title-text { white-space: normal; display: -webkit-box; -webkit-line-clamp: 2;
	-webkit-box-orient: vertical; font-size: var(--text-md); line-height: 1.25; }
body.ug-phone[data-route^="List/"] .page-head .title-text:not(:only-child), body.ug-phone[data-route^="List/"] .page-head .ellipsis:has(> .title-text) {
	white-space: normal; }
`);

// 2026-12-15: ROW money (ROW Budget / ROW Payment Request / ROW Budget Extension) - shared form helpers.
// ug_can: the user has a role of that UG Settings -> Who Can Do What list (same as the server's utils.can).
// 2026-12-16: a report filter / dialog dropdown gets its options from the form field's UG Dropdown master
// (blank first, plus any filter-only extras such as "Not Closed")
window.ug_master_options = (doctype, fieldname, extra = []) =>
	frappe.xcall("underground.dropdowns.options", { doctype, fieldname })
		.then((o) => ["", ...(o || "").split("\n").filter(Boolean), ...extra].join("\n"));
window.ug_report_master = (report, filter, doctype, fieldname, extra) =>
	ug_master_options(doctype, fieldname, extra).then((options) => {
		const f = report.get_filter(filter);
		if (!f) return;
		f.df.options = options;
		f.set_options ? f.set_options() : f.refresh();
	});
window.ug_can = (key) => frappe.session.user === "Administrator"
	|| ((frappe.boot.ug_roles || {})[key] || []).some((role) => frappe.user_roles.includes(role));
// 2026-12-15: COO (Pending COO) / CFO (Pending CFO) decide: Approve, Needs Correction or Reject (reason needed)
window.ug_row_decide_buttons = (frm) => {
	const turn = { "Pending COO": "roles_row_coo", "Pending CFO": "roles_row_cfo" }[frm.doc.status];
	if (frm.is_new() || !turn || !ug_can(turn)) return;
	const go = (decision, remarks) => frappe.call({ method: "underground.row_money.decide", freeze: true,
		args: { doctype: frm.doctype, name: frm.docname, decision, remarks } }).then(() => frm.reload_doc());
	const ask = (decision) => frappe.prompt({ fieldname: "remarks", fieldtype: "Small Text", label: __("Reason"), reqd: 1 },
		(v) => go(decision, v.remarks), __(decision));
	frm.add_custom_button(__("Approve"), () => frappe.confirm(__("Approve {0}?", [frm.docname]), () => go("Approved", "")))
		.addClass("btn-primary");  // 2026-12-15
	frm.add_custom_button(__("Needs Correction"), () => ask("Needs Correction"));  // 2026-12-15: back to the ROW Manager
	frm.add_custom_button(__("Reject"), () => ask("Rejected"));  // 2026-12-15
};
// 2026-12-15: the status as the form's indicator (Draft grey ... Approved green)
window.ug_row_indicator = (frm) => {
	const colour = { Draft: "gray", "Pending COO": "orange", "Pending CFO": "orange", Approved: "green",
		"Needs Correction": "yellow", Rejected: "red" }[frm.doc.status] || "gray";
	if (!frm.is_new()) frm.page.set_indicator(__(frm.doc.status), colour);
};
// 2026-12-15: the site's ROW budget now (approved / paid / pending / available) above a request or extension form
window.ug_row_budget_headline = (frm) => {
	if (!frm.doc.ug_site) return frm.dashboard.clear_headline();
	frappe.xcall("underground.row_money.budget_figures", { site: frm.doc.ug_site }).then((b) => {
		const m = (v) => format_currency(v, "INR", 0);
		frm.dashboard.clear_headline();  // 2026-12-15: headline adds a new block each call - clear first so it shows once
		frm.dashboard.set_headline(b.budget && b.status === "Approved"
			? __("ROW budget {0}: approved {1} · paid {2} · pending {3} · <b>available {4}</b>", [b.budget, m(b.approved), m(b.paid), m(b.pending), m(b.available)])
			: __("This site has no approved ROW budget yet."), b.status === "Approved" ? "blue" : "orange");
	});
};
