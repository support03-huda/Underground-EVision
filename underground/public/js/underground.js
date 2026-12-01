// Last edited: 2026-12-01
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
					indicator: status === "Rejected" ? "red" : "green",
				});
				done && done(status);
			});
	if (action === "approve") {
		frappe.confirm(__("Approve site {0} as {1}? It moves to In Progress.", [site, __(kind)]), () =>
			call("respond_assignment", { approve: 1 }).then(() => {
				// After approving, the Project Manager asks for the site's material.
				if (kind === "Project Manager") {
					frappe.confirm(__("Request material for site {0} now?", [site]), () => ug_new_material_request(site));
				}
			}));
	} else if (action === "request_material") {
		ug_new_material_request(site);
	} else if (action === "reject") {
		frappe.prompt(
			{ fieldname: "remarks", fieldtype: "Small Text", label: __("Reason for rejecting"), reqd: 1 },
			({ remarks }) => call("respond_assignment", { approve: 0, remarks }),
			__("Reject site {0} as {1}", [site, __(kind)]),
			__("Reject")
		);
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
