// Last edited: 2026-12-04  (Approval Inbox, as the user's mockup: counts, filters, list with Approve / Reject, detail pane
// with fields, attachments, timeline and comment, Approve selected)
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
};
const PERIODS = [["", __("Any time")], ["today", __("Today")], ["week", __("This week")], ["month", __("This month")]];
const ux = { items: [], stats: {}, sel: null, checked: new Set(), kind: "", period: "", q: "", detail: {} };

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
	return ux.items.filter((i) => (!ux.kind || i.tag === ux.kind) && in_period(i)
		&& (!q || [i.title, i.subtitle, i.person, i.name, i.tag, i.amount].join(" ").toLowerCase().includes(q)));
}
const current = () => ux.items.find((i) => i.key === ux.sel);

function load_inbox() {
	const btn = $u(".ux-refresh");
	btn.classList.add("spin");
	if (!ux.items.length) $u(".ux-list").innerHTML = '<div class="ux-skel"></div>'.repeat(4);
	frappe.call({ method: `${M}.get_inbox` }).then(({ message }) => {
		btn.classList.remove("spin");
		ux.items = message.items || [];
		ux.stats = message.stats || {};
		ux.detail = {};
		const keys = new Set(ux.items.map((i) => i.key));
		ux.checked = new Set([...ux.checked].filter((k) => keys.has(k)));
		if (!keys.has(ux.sel)) ux.sel = (visible_items()[0] || {}).key || null;
		render_all();
	}, () => btn.classList.remove("spin"));
}

function render_all() {
	const s = ux.stats;
	const stat = (label, value, cls = "") =>
		`<div class="ux-stat ${cls}"><div class="ux-stat-label">${esc_u(label)}</div><div class="ux-stat-value">${cint(value)}</div></div>`;
	$u(".ux-stats").innerHTML = stat(__("Pending"), s.pending) + stat(__("Approved today"), s.approved_today, "green")
		+ stat(__("Rejected today"), s.rejected_today) + stat(__("Overdue"), s.overdue, s.overdue ? "red" : "");
	const tags = [...new Set(ux.items.map((i) => i.tag))];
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
		$u(".ux-list").innerHTML = `<div class="ux-empty">${svg_u(IC.done, 32)}<b>${esc_u(__("All caught up"))}</b>
			<span>${esc_u(ux.items.length ? __("Nothing matches the filters.") : __("Nothing is waiting for you."))}</span></div>`;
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

function render_detail() {
	const i = current();
	const box = $u(".ux-detail");
	if (!i) {
		box.innerHTML = `<div class="ux-empty">${svg_u(IC.inbox, 32)}<span>${esc_u(__("Pick an item to see its details."))}</span></div>`;
		return;
	}
	const d = ux.detail[i.key];
	const act = (a, label, cls, icon) => i.actions.includes(a)
		? `<button class="ux-btn ${cls}" data-act="${a}">${svg_u(icon, 15)}${esc_u(label)}</button>` : "";
	const files = d ? (d.files.length ? `<div><div class="ux-section">${esc_u(__("Attachments"))}</div><div class="ux-files">${d.files.map((f) =>
		`<a class="ux-file" href="${esc_u(f.file_url)}" target="_blank" rel="noopener">${svg_u(IC.clip, 14)}<span>${esc_u(f.file_name || f.file_url)}</span></a>`).join("")}</div></div>` : "")
		: '<div class="ux-skel" style="margin:0;height:36px"></div>';
	const timeline = d ? (d.timeline.length ? `<div><div class="ux-section">${esc_u(__("Timeline"))}</div><div class="ux-timeline">${d.timeline.map((t) =>
		`<div class="ux-tl-item"><div>${esc_u(t.text)}</div><div class="ux-tl-when">${esc_u(frappe.datetime.comment_when(t.when))}</div></div>`).join("")}</div></div>` : "")
		: "";
	box.innerHTML = `
		<div class="ux-d-head">
			<div>
				<div class="ux-d-title ${i.can_open ? "link" : ""}" data-open="1" title="${i.can_open ? esc_u(__("Open")) : ""}">${esc_u(i.title)}</div>
				<div class="ux-d-sub">${esc_u(i.subtitle)}</div>
			</div>
			<span class="ux-tag" data-tone="${i.tone}">${esc_u(i.tag)}</span>
		</div>
		<dl class="ux-fields">
			${i.amount ? `<dt>${esc_u(__("Amount"))}</dt><dd>${esc_u(i.amount)}</dd>` : ""}
			${i.person ? `<dt>${esc_u(__("By"))}</dt><dd>${esc_u(i.person)}</dd>` : ""}
			${i.since ? `<dt>${esc_u(__("Since"))}</dt><dd>${esc_u(frappe.datetime.str_to_user(i.since))}</dd>` : ""}
			${i.fields.map(([k, v]) => `<dt>${esc_u(k)}</dt><dd>${esc_u(v)}</dd>`).join("")}
		</dl>
		${files}
		${timeline}
		${i.actions.length ? `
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

function open_item(i) {
	if (!i.can_open) {
		frappe.show_alert({ message: __("Accept the assignment first: the site opens for you after that."), indicator: "orange" });
		return;
	}
	frappe.set_route("Form", i.doctype, i.name);
}

root_element.addEventListener("click", (e) => {
	if (e.target.closest(".ux-refresh")) return load_inbox();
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
	const i = in_detail ? current() : row ? ux.items.find((x) => x.key === row.dataset.key) : null;
	if (!i) return;
	if (e.target.closest("[data-check]")) {
		e.target.checked ? ux.checked.add(i.key) : ux.checked.delete(i.key);
		render_list();
		return;
	}
	const act = e.target.closest("[data-act]");
	if (act) return do_action(i, act.dataset.act, !!in_detail);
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
load_inbox();
