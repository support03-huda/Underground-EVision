// Last edited: 2026-12-28  (Financially Closed sites flagged - own pill, colour from UG Settings; Upload POs: District hidden - removed from the PO; earlier edit 2026-12-01)
// Copyright (c) 2026, huda and contributors

// UG Site list: the current stage as a coloured pill (red when past its SLA) and the 180-day clock
// as a small bar in the Site Ageing column.
frappe.listview_settings["UG Site"] = {
	add_fields: ["current_stage", "stage_overdue", "site_ageing", "final_ug_status", "financial_status"],  // 2026-12-28: + financial status

	onload(list) {
		if (frappe.model.can_create("UG Site")) {
			list.page.add_inner_button(__("Upload POs (Bulk)"), () => ug_bulk_po_upload(list));
		}
	},

	get_indicator(doc) {
		const stage = (doc.current_stage || "").replace(/^\d+\s*-\s*/, "");
		// 2026-12-28: user - financially closed sites flagged in the list (billed, paid, retention released); click = filter
		if (doc.financial_status === "Financially Closed")
			return [__("Financially Closed"), (frappe.boot.ug_ui || {}).fin_closed_colour, "financial_status,=,Financially Closed"];
		if (doc.final_ug_status === "Completed") return [__("Completed"), "green", "final_ug_status,=,Completed"];
		if (doc.final_ug_status === "Truncated") return [__("Truncated"), "gray", "final_ug_status,=,Truncated"];
		if (doc.final_ug_status === "Billing Only") return [__("MO - Billing Only"), "purple", "final_ug_status,=,Billing Only"];
		if (!stage) return [__("New"), "gray"];
		return [__(stage), cint(doc.stage_overdue) ? "red" : "blue", `current_stage,=,${doc.current_stage}`];
	},

	formatters: {
		site_ageing(value) {
			const days = cint(value);
			const pct = Math.min(100, (days / 180) * 100);
			const color = days > 180 ? "var(--red-500)" : days > 150 ? "var(--orange-500)" : "var(--blue-500)";
			return `<span title="${__("Day {0} of 180", [days])}" style="display:inline-flex;align-items:center;gap:6px">
				<span style="width:48px;height:6px;border-radius:3px;background:var(--gray-200);overflow:hidden;display:inline-block">
					<span style="display:block;height:100%;width:${pct}%;background:${color}"></span></span>${days}</span>`;
		},
	},
};

// Many PO PDFs at once: each is read and gets a UG Site per node that has none yet (same as
// "Make UG Sites" on one PO). One file failing does not stop the others.
function ug_bulk_po_upload(list) {
	const d = new frappe.ui.Dialog({
		title: __("Upload POs (Bulk)"),
		fields: [
			{ fieldname: "po_receipt_date", fieldtype: "Date", label: __("PO Receipt Date"), reqd: 1, default: frappe.datetime.get_today() },
			{ fieldname: "cb", fieldtype: "Column Break" },
			{ fieldname: "work_type", fieldtype: "Link", options: "UG Work Type", label: __("Work Type (when the PO does not show it)") },
			// 2026-12-01: its Area Code (e.g. MH12) starts the new sites' Project IDs
			{ fieldname: "district", fieldtype: "Link", options: "UG District", label: __("District"), hidden: 1 },  // 2026-12-28: user - "remove district from the PO"
		],
		primary_action_label: __("Pick PO Files"),
		primary_action(values) {
			d.hide();
			const files = [];
			new frappe.ui.FileUploader({
				allow_multiple: true,
				restrictions: { allowed_file_types: [".pdf"] },
				on_success: (file) => {
					files.push(file.file_url);
					clearTimeout(d._timer);
					d._timer = setTimeout(() => process(files.splice(0), values), 800);
				},
			});
		},
	});
	d.show();

	async function process(urls, values) {
		const done = [];
		for (const [i, file_url] of urls.entries()) {
			frappe.show_progress(__("Reading POs"), i, urls.length, file_url.split("/").pop());
			try {
				const r = await frappe.xcall("underground.underground.doctype.ug_site.ug_site.create_sites_from_po",
					{ file_url, po_receipt_date: values.po_receipt_date, work_type: values.work_type, district: values.district });
				done.push({ file_url, ok: true, r });
			} catch (e) {
				done.push({ file_url, ok: false, error: (e && e.message) || __("Could not read") });
			}
		}
		frappe.hide_progress();
		const esc = frappe.utils.escape_html;
		const rows = done.map((x) => {
			const file = esc(x.file_url.split("/").pop());
			if (!x.ok) return `<tr><td>${file}</td><td colspan="2" class="text-danger">${esc(String(x.error))}</td></tr>`;
			const made = x.r.created.map((s) => `<a href="/app/ug-site/${s.name}">${esc(s.node_id)}</a>`).join(", ") || "-";
			return `<tr><td>${file}<br><small>${esc(x.r.po_number || "")}</small></td><td>${made}</td><td>${esc(x.r.existing.join(", ") || "-")}</td></tr>`;
		}).join("");
		frappe.msgprint({
			title: __("{0} PO file(s) read", [done.length]),
			wide: true,
			message: `<table class="table table-bordered table-sm"><thead><tr><th>${__("PO File")}</th><th>${__("New Sites")}</th>
				<th>${__("Already had a site")}</th></tr></thead><tbody>${rows}</tbody></table>`,
		});
		list.refresh();
	}
}
