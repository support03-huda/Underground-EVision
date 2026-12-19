// Last edited: 2026-11-28
// Copyright (c) 2026, huda and contributors
// 2026-11-24: Airtel's material dump vs our Inward, by locator and item.

frappe.query_reports["Airtel Material Dump Reconciliation"] = {
	filters: [
		{ fieldname: "view", label: __("View"), fieldtype: "Select", reqd: 1, default: "By Locator", options: "By Locator\nBy Item" },
		{ fieldname: "item", label: __("Item"), fieldtype: "Link", options: "UG Material Item" },
		{ fieldname: "locator", label: __("Airtel Locator"), fieldtype: "Data" },
		{ fieldname: "from_date", label: __("From (go-live)"), fieldtype: "Date" },  // 2026-11-28: history before go-live left out
		{ fieldname: "to_date", label: __("To"), fieldtype: "Date" },
		{ fieldname: "only_differences", label: __("Only differences"), fieldtype: "Check" },
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (!data) return value;
		if (column.fieldname === "status") {
			const color = { Matched: "green", "Not in our Inward": "red", "Not in Airtel Dump": "orange", "Unmapped code": "red" }[data.status] || "orange";  // 2026-11-28
			return `<span class="indicator-pill ${color}">${frappe.utils.escape_html(__(data.status))}</span>`;
		}
		if (column.fieldname === "difference" && Math.abs(data.difference) > 0.5) {
			return `<span style="color:var(--red-600);font-weight:600">${value}</span>`;
		}
		return value;
	},
	onload(report) {
		window.ug_add_report_download && window.ug_add_report_download(report);
		// 2026-11-24: upload a new Airtel dump from here
		report.page.add_inner_button(__("Import Airtel Dump"), () => ugi_import_airtel_dump(() => report.refresh()));
	},
};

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
