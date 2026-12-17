// Last edited: 2026-12-17  (look in the UG Dashboard colours - coloured count cards with icons; timeline time shown as text (it showed raw HTML); 2026-12-10: Rejected tab: assignments rejected by the COO / PM with the reason, Ask Again / Assign Another;
// refreshes when a rejection comes in)
// 2026-12-04: Approval Inbox, as the user's mockup: counts, filters, list with Approve / Reject, detail pane
// with fields, attachments, timeline and comment, Approve selected
// Custom HTML Block "UG Pending Approvals" on the Underground workspace; runs inside the block's shadow root
// (`root_element` is provided by Frappe). Server: underground.approvals (get_inbox, inbox_act, inbox_approve_many,
// inbox_detail) - every button runs the same step as the document's own button.
const M = "underground.approvals";
const $u = (s) => root_element.querySelector(s);
const esc_u = (v) => frappe.utils.escape_html(v == null ? "" : String(v));
const svg_u = (paths, size = 16) => `<svg viewBox="0 0 24 24" width="${size}" height="${size}" fill="none" stroke="currentColor"
	stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${paths}</svg>`;
const IC = {
	inbox: '<path d="M22 12h-6l-2 3h-4l-2-3H2"/><path d="M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z"/>',
	refresh: '<path d="M21 12a9 9 0 1 1-3-6.7L21 8"/><path d="M21 3v5h-5"/>',
	check: '<path d="M20 6 9 17l-5-5"/>',
	x: '<path d="M18 6 6 18"/><path d="m6 6 12 12"/>',
	back: '<path d="M9 14 4 9l5-5"/><path d="M4 9h10.5a5.5 5.5 0 0 1 0 11H11"/>',
	clip: '<path d="m21.44 11.05-9.19 9.19a6 6 0 0 1-8.49-8.49l8.57-8.57A4 4 0 1 1 18 8.84l-8.59 8.57a2 2 0 0 1-2.83-2.83l8.49-8.48"/>',
	open: '<path d="M15 3h6v6"/><path d="M10 14 21 3"/><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>',
	done: '<circle cx="12" cy="12" r="10"/><path d="m9 12 2 2 4-4"/>',
	ban: '<circle cx="12" cy="12" r="10"/><path d="m15 9-6 6"/><path d="m9 9 6 6"/>',
	clock: '<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>',  // 2026-12-17: Overdue card
	user: '<path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>',
};
const PERIODS = [["", __("Any time")], ["today", __("Today")], ["week", __("This week")], ["month", __("This month")]];
const ux = { items: [], rejected: [], show_rejected: false, view: "pending", stats: {}, sel: null, checked: new Set(),
	kind: "", period: "", q: "", detail: {} };
// 2026-12-10: the list on screen - waiting for me, or rejected assignments (MIS / Admin pick another person or ask again)
const source = () => (ux.view === "rejected" ? ux.rejected : ux.items);

function age_text(h) {
	if (h < 1) return __("now");
	if (h < 24) return __("{0} h", [Math.floor(h)]);
	return __("{0} d", [Math.floor(h / 24)]);
}
function initials(name) {
	return (name || "").split(/[\s.@]+/).filter(Boolean).slice(0, 2).map((w) => w[0].toUpperCase()).join("");
}
function in_period(i) {
	if (!ux.period) return true;
	if (!i.since) return false;
	const since = frappe.datetime.str_to_obj(i.since);
	const now = new Date();
	const start = new Date(now.getFullYear(), now.getMonth(), now.getDate());
	if (ux.period === "week") start.setDate(start.getDate() - ((start.getDay() + 6) % 7));
	if (ux.period === "month") start.setDate(1);
	return since >= start;
}
function visible_items() {
	const q = ux.q;
	return source().filter((i) => (!ux.kind || i.tag === ux.kind) && in_period(i)
		&& (!q || [i.title, i.subtitle, i.person, i.name, i.tag, i.amount, i.reason].join(" ").toLowerCase().includes(q)));
}
const current = () => source().find((i) => i.key === ux.sel);

function load_inbox() {
	const btn = $u(".ux-refresh");
	btn.classList.add("spin");
	if (!ux.items.length) $u(".ux-list").innerHTML = '<div class="ux-skel"></div>'.repeat(4);
	frappe.call({ method: `${M}.get_inbox` }).then(({ message }) => {
		btn.classList.remove("spin");
		ux.items = message.items || [];
		ux.rejected = message.rejected || [];
		ux.show_rejected = !!message.show_rejected;
		if (!ux.show_rejected) ux.view = "pending";
		ux.stats = message.stats || {};
		ux.detail = {};
		const keys = new Set(source().map((i) => i.key));
		ux.checked = new Set([...ux.checked].filter((k) => keys.has(k)));
		if (!keys.has(ux.sel)) ux.sel = (visible_items()[0] || {}).key || null;
		render_all();
	}, () => btn.classList.remove("spin"));
}

function render_all() {
	const s = ux.stats;
	// 2026-12-17: like the dashboard's cards - each count in its own colour (UG Settings colours), with an icon
	const stat = (label, value, tone, icon) =>
		`<div class="ux-stat" data-tone="${tone}"><span class="ux-stat-icon">${svg_u(icon, 16)}</span>
			<div><div class="ux-stat-label">${esc_u(label)}</div><div class="ux-stat-value">${cint(value)}</div></div></div>`;
	$u(".ux-stats").innerHTML = stat(__("Pending"), s.pending, "blue", IC.inbox) + stat(__("Approved today"), s.approved_today, "green", IC.done)
		+ stat(__("Rejected today"), s.rejected_today, "red", IC.ban) + stat(__("Overdue"), s.overdue, cint(s.overdue) ? "orange" : "gray", IC.clock);
	// 2026-12-10: Pending / Rejected tabs (Rejected only for those who reassign: MIS, Admin...)
	const views = $u(".ux-views");
	views.hidden = !ux.show_rejected;
	views.innerHTML = [["pending", __("Pending"), ux.items.length, ""], ["rejected", __("Rejected"), ux.rejected.length, "red"]]
		.map(([key, label, n, tone]) => `<button class="ux-view ${ux.view === key ? "active" : ""}" data-view="${key}" role="tab">
			${esc_u(label)}<span class="ux-view-count ${n && tone ? tone : ""}">${n}</span></button>`).join("");
	$u(".ux-bulk").hidden = ux.view === "rejected";
	const tags = [...new Set(source().map((i) => i.tag))];
	$u(".ux-f-kind").innerHTML = `<option value="">${esc_u(__("All types"))}</option>`
		+ tags.map((t) => `<option ${t === ux.kind ? "selected" : ""}>${esc_u(t)}</option>`).join("");
	render_list();
	render_detail();
}

function render_list() {
	const items = visible_items();
	const bulk = $u(".ux-bulk");
	bulk.disabled = !ux.checked.size;
	bulk.textContent = ux.checked.size ? __("Approve selected ({0})", [ux.checked.size]) : __("Approve selected");
	if (!items.length) {
		const rej = ux.view === "rejected";
		$u(".ux-list").innerHTML = `<div class="ux-empty">${svg_u(IC.done, 32)}<b>${esc_u(rej ? __("No rejections") : __("All caught up"))}</b>
			<span>${esc_u(source().length ? __("Nothing matches the filters.") : rej ? __("Nothing is rejected right now.") : __("Nothing is waiting for you."))}</span></div>`;
		return;
	}
	if (ux.view === "rejected") {
		$u(".ux-list").innerHTML = items.map(rejected_row).join("");
		return;
	}
	$u(".ux-list").innerHTML = items.map((i) => {
		const can_ok = i.actions.includes("approve");
		const no = i.actions.includes("reject") ? "reject" : i.actions.includes("send_back") ? "send_back" : null;
		const age_cls = i.overdue ? "late" : i.age_hours >= 24 ? "warn" : "";
		const buttons = i.actions.length
			? (can_ok ? `<button class="ux-btn ux-btn-sm ux-btn-ok" data-act="approve" title="${esc_u(__("Approve"))}">${svg_u(IC.check, 14)}${esc_u(__("Approve"))}</button>` : "")
				+ (no ? `<button class="ux-btn ux-btn-sm ux-btn-sq ux-btn-no" data-act="${no}" title="${esc_u(no === "reject" ? __("Reject") : __("Send back"))}">${svg_u(no === "reject" ? IC.x : IC.back, 14)}</button>` : "")
			: (i.can_open ? `<button class="ux-btn ux-btn-sm" data-open="1">${svg_u(IC.open, 14)}${esc_u(__("Open"))}</button>` : "");
		return `<div class="ux-row ${i.key === ux.sel ? "active" : ""}" data-key="${esc_u(i.key)}">
			${can_ok ? `<input type="checkbox" data-check="1" ${ux.checked.has(i.key) ? "checked" : ""}>` : "<span></span>"}
			<div class="ux-row-main">
				<div class="ux-row-top"><span class="ux-tag" data-tone="${i.tone}">${esc_u(i.tag)}</span><span class="ux-id">${esc_u(i.title)}</span></div>
				${i.subtitle ? `<div class="ux-sub">${esc_u(i.subtitle)}</div>` : ""}
				${i.person ? `<div class="ux-person"><span class="ux-avatar">${esc_u(initials(i.person))}</span>${esc_u(i.person)}</div>` : ""}
			</div>
			<div class="ux-amount">${esc_u(i.amount)}</div>
			<span class="ux-age ${age_cls}" title="${esc_u(i.since ? frappe.datetime.str_to_user(i.since) : "")}">${esc_u(age_text(i.age_hours))}</span>
			<div class="ux-row-actions">${buttons}</div>
		</div>`;
	}).join("");
}

// 2026-12-10: one rejected assignment - who rejected it, the reason, and Ask Again
function rejected_row(i) {
	return `<div class="ux-row ux-row-rej ${i.key === ux.sel ? "active" : ""}" data-key="${esc_u(i.key)}">
		<span class="ux-rej-icon">${svg_u(IC.ban, 16)}</span>
		<div class="ux-row-main">
			<div class="ux-row-top"><span class="ux-tag" data-tone="red">${esc_u(i.tag)}</span><span class="ux-id">${esc_u(i.title)}</span></div>
			<div class="ux-person">${svg_u(IC.user, 12)}${esc_u(__(i.sub))}: <b>${esc_u(i.person)}</b>${i.subtitle ? ` · ${esc_u(i.subtitle)}` : ""}</div>
			${i.reason ? `<div class="ux-reason-line" title="${esc_u(i.reason)}">${esc_u(i.reason)}</div>` : ""}
		</div>
		<div></div>
		<span class="ux-age" title="${esc_u(i.since ? frappe.datetime.str_to_user(i.since) : "")}">${esc_u(age_text(i.age_hours))}</span>
		<div class="ux-row-actions"><button class="ux-btn ux-btn-sm" data-fix="ask_again">${svg_u(IC.refresh, 13)}${esc_u(__("Ask Again"))}</button></div>
	</div>`;
}

function render_detail() {
	const i = current();
	const box = $u(".ux-detail");
	if (!i) {
		box.innerHTML = `<div class="ux-empty">${svg_u(IC.inbox, 32)}<span>${esc_u(__("Pick an item to see its details."))}</span></div>`;
		return;
	}
	const d = ux.detail[i.key];
	const rej = i.kind === "rejected";
	const act = (a, label, cls, icon) => i.actions.includes(a)
		? `<button class="ux-btn ${cls}" data-act="${a}">${svg_u(icon, 15)}${esc_u(label)}</button>` : "";
	const files = d ? (d.files.length ? `<div><div class="ux-section">${esc_u(__("Attachments"))}</div><div class="ux-files">${d.files.map((f) =>
		`<a class="ux-file" href="${esc_u(f.file_url)}" target="_blank" rel="noopener">${svg_u(IC.clip, 14)}<span>${esc_u(f.file_name || f.file_url)}</span></a>`).join("")}</div></div>` : "")
		: '<div class="ux-skel" style="margin:0;height:36px"></div>';
	const timeline = d ? (d.timeline.length ? `<div><div class="ux-section">${esc_u(__("Timeline"))}</div><div class="ux-timeline">${d.timeline.map((t) =>
		`<div class="ux-tl-item"><div>${esc_u(t.text)}</div><div class="ux-tl-when" title="${esc_u(frappe.datetime.str_to_user(t.when))}">${
			esc_u(frappe.datetime.prettyDate(t.when))}</div></div>`).join("")}</div></div>` : "")  // 2026-12-17: prettyDate = text (comment_when is HTML, it showed as code)
		: "";
	box.innerHTML = `
		<div class="ux-d-head">
			<div>
				<div class="ux-d-title ${i.can_open ? "link" : ""}" data-open="1" title="${i.can_open ? esc_u(__("Open")) : ""}">${esc_u(i.title)}</div>
				<div class="ux-d-sub">${esc_u(i.subtitle)}</div>
			</div>
			<span class="ux-tag" data-tone="${i.tone}">${esc_u(i.tag)}</span>
		</div>
		${rej ? `<div class="ux-reason-card">
			<div class="ux-reason-head">${svg_u(IC.ban, 15)}<b>${esc_u(i.tag)}</b>${i.rejected_by ? `<span>· ${esc_u(i.rejected_by)}</span>` : ""}
				${i.since ? `<span class="ux-reason-when">${esc_u(frappe.datetime.prettyDate(i.since))}</span>` : ""}</div>
			<div class="ux-reason-text">${esc_u(i.reason || __("No reason given"))}</div>
		</div>` : ""}
		<dl class="ux-fields">
			${i.amount ? `<dt>${esc_u(__("Amount"))}</dt><dd>${esc_u(i.amount)}</dd>` : ""}
			${i.person ? `<dt>${esc_u(__("By"))}</dt><dd>${esc_u(i.person)}</dd>` : ""}
			${i.since ? `<dt>${esc_u(__("Since"))}</dt><dd>${esc_u(frappe.datetime.str_to_user(i.since))}</dd>` : ""}
			${i.fields.filter(([k]) => !(rej && (k === __("Reason") || k === __("Rejected By")))).map(([k, v]) => `<dt>${esc_u(k)}</dt><dd>${esc_u(v)}</dd>`).join("")}
		</dl>
		${files}
		${timeline}
		${rej ? `<div class="ux-d-actions">
			<button class="ux-btn ux-btn-primary" data-fix="ask_again">${svg_u(IC.refresh, 15)}${esc_u(__("Ask Again"))}</button>
			<button class="ux-btn" data-fix="assign_other">${svg_u(IC.user, 15)}${esc_u(__("Assign Another"))}</button>
		</div>` : i.actions.length ? `
			<textarea class="ux-comment" placeholder="${esc_u(__("Comment (needed to reject or send back)"))}"></textarea>
			<div class="ux-d-actions">
				${act("approve", __("Approve"), "ux-btn-ok", IC.check)}
				${act("send_back", __("Send back"), "", IC.back)}
				${act("reject", __("Reject"), "ux-btn-no", IC.x)}
			</div>` : (i.can_open ? `<button class="ux-btn" data-open="1">${svg_u(IC.open, 15)}${esc_u(__("Open"))}</button>` : "")}`;
	if (!d) {
		frappe.call({ method: `${M}.inbox_detail`, args: { doctype: i.doctype, name: i.name } }).then(({ message }) => {
			ux.detail[i.key] = message || { files: [], timeline: [] };
			if (ux.sel === i.key) render_detail();
		}, () => {
			ux.detail[i.key] = { files: [], timeline: [] };
		});
	}
}

function run_action(i, action, remarks) {
	const label = { approve: __("Approved"), reject: __("Rejected"), send_back: __("Sent back") }[action];
	return frappe.call({
		method: `${M}.inbox_act`, freeze: true,
		args: { kind: i.kind, doctype: i.doctype, name: i.name, action, remarks: remarks || "", sub: i.sub || "" },
	}).then(() => {
		frappe.show_alert({ message: `${label}: ${i.title}`, indicator: action === "approve" ? "green" : "orange" });
		ux.checked.delete(i.key);
		load_inbox();
	});
}

function do_action(i, action, from_detail) {
	const comment = from_detail ? ($u(".ux-comment") || {}).value || "" : "";
	if (action === "approve") return run_action(i, action, comment.trim());
	if (comment.trim()) return run_action(i, action, comment.trim());
	frappe.prompt({ fieldname: "remarks", fieldtype: "Small Text", label: __("Reason"), reqd: 1 },
		({ remarks }) => run_action(i, action, remarks),
		action === "reject" ? __("Reject {0}", [i.title]) : __("Send back {0}", [i.title]),
		action === "reject" ? __("Reject") : __("Send back"));
}

// 2026-12-10: a rejected assignment - ask the same person again (a PM goes to the COO again), or open the site at the
// PM / Supervisor field to pick someone else
function fix_rejected(i, how) {
	if (how === "assign_other") {
		frappe.ug_goto = { doctype: i.doctype, name: i.name, field: i.assign_field };
		frappe.set_route("Form", i.doctype, i.name);
		return;
	}
	const again = i.sub === "Project Manager" && !frappe.user.has_role("UG COO")
		? __("{0} goes to the COO for approval again.", [esc_u(i.person)])
		: __("{0} is asked again to accept the site.", [esc_u(i.person)]);
	frappe.confirm(`<b>${esc_u(__("Ask again?"))}</b><br>${again}`, () =>
		frappe.call({
			method: "underground.underground.doctype.ug_site.ug_site.resend_assignment_request",
			args: { site: i.name, kind: i.sub }, freeze: true,
		}).then(() => {
			frappe.show_alert({ message: __("Sent again: {0}", [i.title]), indicator: "green" });
			load_inbox();
		}));
}

function open_item(i) {
	if (!i.can_open) {
		frappe.show_alert({ message: __("Accept the assignment first: the site opens for you after that."), indicator: "orange" });
		return;
	}
	frappe.set_route("Form", i.doctype, i.name);
}

root_element.addEventListener("click", (e) => {
	if (e.target.closest(".ux-refresh")) return load_inbox();
	const view = e.target.closest("[data-view]");
	if (view) {
		ux.view = view.dataset.view;
		ux.kind = "";
		ux.sel = (visible_items()[0] || {}).key || null;
		render_all();
		return;
	}
	if (e.target.closest(".ux-bulk")) {
		const picked = ux.items.filter((i) => ux.checked.has(i.key));
		if (!picked.length) return;
		frappe.confirm(__("Approve {0} selected items?", [picked.length]), () =>
			frappe.call({
				method: `${M}.inbox_approve_many`, freeze: true,
				args: { items: picked.map((i) => ({ kind: i.kind, doctype: i.doctype, name: i.name, sub: i.sub, title: i.title })) },
			}).then(({ message }) => {
				if (message.failed.length) {
					frappe.msgprint({
						title: __("{0} approved, {1} not", [message.done, message.failed.length]), indicator: "orange",
						message: message.failed.map((f) => `<b>${esc_u(f.name)}</b>: ${esc_u(f.error)}`).join("<br>"),
					});
				} else {
					frappe.show_alert({ message: __("{0} approved", [message.done]), indicator: "green" });
				}
				ux.checked.clear();
				load_inbox();
			}));
		return;
	}
	const in_detail = e.target.closest(".ux-detail");
	const row = e.target.closest(".ux-row");
	const i = in_detail ? current() : row ? source().find((x) => x.key === row.dataset.key) : null;
	if (!i) return;
	if (e.target.closest("[data-check]")) {
		e.target.checked ? ux.checked.add(i.key) : ux.checked.delete(i.key);
		render_list();
		return;
	}
	const act = e.target.closest("[data-act]");
	if (act) return do_action(i, act.dataset.act, !!in_detail);
	const fix = e.target.closest("[data-fix]");
	if (fix) return fix_rejected(i, fix.dataset.fix);
	if (e.target.closest("[data-open]") && (in_detail || e.target.closest("button"))) return open_item(i);
	if (row && ux.sel !== i.key) {
		ux.sel = i.key;
		render_list();
		render_detail();
	}
});
$u(".ux-f-kind").addEventListener("change", (e) => {
	ux.kind = e.target.value;
	render_list();
});
$u(".ux-f-period").addEventListener("change", (e) => {
	ux.period = e.target.value;
	render_list();
});
$u(".ux-f-search").addEventListener("input", frappe.utils.debounce((e) => {
	ux.q = (e.target.value || "").trim().toLowerCase();
	render_list();
}, 200));

$u(".ux-title-icon").innerHTML = svg_u(IC.inbox, 18);
$u(".ux-refresh").innerHTML = svg_u(IC.refresh, 15);
$u(".ux-f-period").innerHTML = PERIODS.map(([v, l]) => `<option value="${v}">${esc_u(l)}</option>`).join("");
$u(".ux-f-search").placeholder = __("Search name, site or person");
// 2026-12-10: a rejection (or any assignment change) refreshes the inbox; one listener even if the block is drawn again
if (window.ug_inbox_rt) frappe.realtime.off("ug_assignment_rejected", window.ug_inbox_rt);
window.ug_inbox_rt = () => root_element.isConnected !== false && load_inbox();
frappe.realtime.on("ug_assignment_rejected", window.ug_inbox_rt);
load_inbox();
