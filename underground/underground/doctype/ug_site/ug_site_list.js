// Copyright (c) 2026, huda and contributors

// UG Site list: the current stage as a coloured pill (red when past its SLA) and the 180-day clock
// as a small bar in the Site Ageing column.
frappe.listview_settings["UG Site"] = {
	add_fields: ["current_stage", "stage_overdue", "site_ageing", "final_ug_status"],

	get_indicator(doc) {
		const stage = (doc.current_stage || "").replace(/^\d+\s*-\s*/, "");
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
