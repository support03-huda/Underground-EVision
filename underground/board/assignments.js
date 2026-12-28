// Last edited: 2026-12-28  (Supervisor filter removed - no supervisor in UG; 2026-12-24: Vendor filter removed - the vendor approves nothing; 2026-12-10: Create Material Request button; Not Sent tab: PM saved without sending, Send for COO Approval; 2026-12-04: redesigned: status tabs with counts - number cards removed on the user's ask; the COO approves new PMs here; Ask Again on rejected)
// Assignments board (Custom HTML Block "UG Assignments" on the Underground workspace).
// Runs inside the block's shadow root: `root_element` is provided by Frappe.
// 2026-12-04: one number card per status; a click on a card lists its assignments. The buttons on each row come from
// the server (get_assignments -> actions), so only the person who may act sees them.
const CARDS = [
	// 2026-12-10: PMs saved with "Save only" (MIS / Admin send them to the COO from here)
	{ key: "Not Sent", statuses: ["Not Sent"], label: __("Not Sent"), tone: "gray", date: "assigned_on", date_label: __("Assigned On"), all_only: true },
	{ key: "With COO", statuses: ["With COO"], label: __("Waiting for COO"), tone: "orange", date: "assigned_on", date_label: __("Assigned On"), all_only: true },
	{ key: "Pending", statuses: ["Pending"], label: __("Waiting for Acceptance"), tone: "yellow", date: "assigned_on", date_label: __("Assigned On") },
	{ key: "In Progress", statuses: ["In Progress"], label: __("In Progress"), tone: "blue", date: "approved_on", date_label: __("Accepted On") },
	{ key: "Closed", statuses: ["Closed"], label: __("Closed"), tone: "green", date: "closed_on", date_label: __("Closed On") },
	{ key: "Rejected", statuses: ["Rejected", "Rejected by COO"], label: __("Rejected"), tone: "red", date: "approved_on", date_label: __("Rejected On"), remarks: __("Reason") },
];
const KINDS = [["", __("All")], ["Project Manager", __("PM")]];  // 2026-12-28: Supervisor removed (user) - // 2026-12-24: Vendor removed - no vendor approval
const BUTTONS = {
	coo_approve: [__("Approve"), "primary"],
	coo_reject: [__("Reject"), "danger"],
	approve: [__("Accept"), "primary"],
	reject: [__("Reject"), "danger"],
	request_material: [__("Create Material Request"), "primary"],  // 2026-12-10: replaces the popup after accepting
	close: [__("Close"), ""],
	ask_again: [__("Ask Again"), ""],
	send_request: [__("Send for COO Approval"), "primary"],  // 2026-12-10
};
const STATUS_TONE = { "Not Sent": "gray", "With COO": "orange", Pending: "yellow", "In Progress": "blue", Closed: "green", Rejected: "red", "Rejected by COO": "red" };
const STATUS_LABEL = { "Not Sent": __("Not Sent"), "With COO": __("Waiting for COO"), Pending: __("Waiting for Acceptance"), "Rejected by COO": __("Rejected by COO") };
const state = { card: null, kind: "", q: "", rows: [], see_all: false };
const $ = (selector) => root_element.querySelector(selector);
const esc = (value) => frappe.utils.escape_html(value == null ? "" : String(value));
const fmt_date = (value) => (value ? frappe.datetime.str_to_user(value) : "");
const cards = () => CARDS.filter((c) => state.see_all || !c.all_only);
const to_do = (r) => r.actions.length && !r.actions.includes("ask_again");

function load() {
	frappe.call({ method: "underground.underground.doctype.ug_site.ug_site.get_assignments" }).then(({ message }) => {
		state.rows = message.rows || [];
		state.see_all = message.see_all;
		// open on the card where this user has something to do, else the first with rows
		const current = cards().find((c) => c.key === state.card);
		if (!current || !rows_of(current).length) {
			const todo = cards().find((c) => rows_of(c).some(to_do));
			state.card = (todo || cards().find((c) => rows_of(c).length) || cards()[0]).key;
		}
		render();
	});
}

function matches(r) {
	if (state.kind && r.kind !== state.kind) return false;
	if (!state.q) return true;
	const text = [r.site, r.node_id, r.node_name, r.zone, r.person, r.work_type, r.kind].join(" ").toLowerCase();
	return text.includes(state.q);
}

function rows_of(card) {
	return state.rows.filter((r) => card.statuses.includes(r.status) && matches(r));
}

function render() {
	$(".ug-chips").innerHTML = KINDS.map(([value, label]) =>
		`<button class="ug-chip ${state.kind === value ? "active" : ""}" data-kind-filter="${esc(value)}">${esc(label)}</button>`).join("");
	// 2026-12-04: status tabs with a count (orange when something waits for this user's action)
	$(".ug-tabs").innerHTML = cards().map((c) => {
		const rows = rows_of(c);
		const todo = rows.filter(to_do).length;
		return `<button class="ug-tab ${c.key === state.card ? "active" : ""}" data-tone="${c.tone}" data-card="${esc(c.key)}" role="tab"
			${todo ? `title="${esc(__("{0} need your action", [todo]))}"` : ""}>
			<span class="ug-tab-dot"></span>${esc(c.label)}<span class="ug-count ${todo ? "act" : ""}">${rows.length}</span>
		</button>`;
	}).join("");

	const card = cards().find((c) => c.key === state.card) || cards()[0];
	const rows = rows_of(card);
	if (!rows.length) {
		$(".ug-body").innerHTML = `<div class="ug-empty"><div class="ug-empty-icon">&#x2713;</div>${esc(__("Nothing here."))}</div>`;
		return;
	}
	const show_remarks = ["In Progress", "Closed", "Rejected"].includes(card.key);
	const show_status = card.key === "Rejected";
	const head = [
		__("Site"), __("Area"), __("Work Type"), __("Stage"), __("Assigned As"),
		state.see_all ? __("Assigned To") : null, card.date_label,
		show_status ? __("Status") : null, show_remarks ? card.remarks || __("Remarks") : null, "",
	].filter((h) => h !== null);
	$(".ug-body").innerHTML = `
		<table class="ug-table">
			<thead><tr>${head.map((h) => `<th>${esc(h)}</th>`).join("")}</tr></thead>
			<tbody>${rows.map((r) => row_html(r, card, show_remarks, show_status)).join("")}</tbody>
		</table>`;
}

function pill(status) {
	return `<span class="ug-pill" data-tone="${STATUS_TONE[status] || "gray"}">${esc(STATUS_LABEL[status] || __(status))}</span>`;
}

function row_html(r, card, show_remarks, show_status) {
	const sub = [r.site, r.node_name !== r.node_id ? r.node_name : ""].filter(Boolean).join(" · ");
	const site = `<div class="ug-site" data-site="${esc(r.site)}"${r.can_open ? "" : ' data-hidden="1"'}>${esc(r.node_id || r.site)}</div>
		<div class="ug-muted">${esc(sub)}</div>`;
	const actions = r.actions.map((a) => {
		const [label, cls] = BUTTONS[a] || [a, ""];
		return `<button class="ug-btn ${cls}" data-action="${a}" data-site="${esc(r.site)}" data-kind="${esc(r.kind)}">${esc(label)}</button>`;
	}).join("");
	const cells = [
		site, esc(r.zone), esc(r.work_type), `<span class="ug-muted">${esc(r.stage)}</span>`,
		`<span class="ug-pill" data-tone="gray">${esc(__(r.kind))}</span>`,
		state.see_all ? esc(r.person) : null, esc(fmt_date(r[card.date])),
		show_status ? pill(r.status) : null,
		show_remarks ? `<div class="ug-remarks">${esc(r.remarks)}</div>` : null,
		`<div class="ug-actions">${actions}</div>`,
	].filter((c) => c !== null);
	return `<tr>${cells.map((c) => `<td>${c}</td>`).join("")}</tr>`;
}

root_element.addEventListener("click", (event) => {
	const card = event.target.closest("[data-card]");
	if (card) {
		state.card = card.dataset.card;
		render();
		return;
	}
	const chip = event.target.closest("[data-kind-filter]");
	if (chip) {
		state.kind = chip.dataset.kindFilter;
		render();
		return;
	}
	if (event.target.closest(".ug-refresh")) {
		load();
		return;
	}
	const action = event.target.closest("[data-action]");
	if (action) {
		window.ug_assignment_action(action.dataset.site, action.dataset.kind, action.dataset.action, load);
		return;
	}
	const site = event.target.closest("[data-site]");
	if (site && site.dataset.hidden) {
		frappe.show_alert({ message: __("Accept the assignment first: the site opens for you after that."), indicator: "orange" });
	} else if (site) {
		frappe.set_route("Form", "UG Site", site.dataset.site);
	}
});
$(".ug-search").addEventListener("input", frappe.utils.debounce((event) => {
	state.q = (event.target.value || "").trim().toLowerCase();
	render();
}, 200));
// "Pending for my approval" (block above) opens a card here
window.addEventListener("ug-assignments-card", (event) => {
	if (cards().some((c) => c.key === event.detail)) {
		state.card = event.detail;
		render();
	}
	if (root_element.host) root_element.host.scrollIntoView({ behavior: "smooth", block: "start" });
});
load();
