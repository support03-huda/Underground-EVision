// Last edited: 2026-12-03
// 2026-12-03: "Pending for my approval" (Custom HTML Block "UG Pending Approvals" on the Underground workspace).
// Runs inside the block's shadow root: `root_element` is provided by Frappe.
const $a = (selector) => root_element.querySelector(selector);
const esc_a = (value) => frappe.utils.escape_html(value == null ? "" : String(value));
let appr_rows = [];

function load_approvals() {
	frappe.call({ method: "underground.approvals.get_pending" }).then(({ message }) => {
		appr_rows = message || [];
		if (!appr_rows.length) {
			$a(".ug-appr-body").innerHTML = `<div class="ug-appr-empty">${esc_a(__("Nothing waiting for you."))}</div>`;
			return;
		}
		$a(".ug-appr-body").innerHTML = appr_rows.map((r, i) => `
			<button class="ug-appr-row" data-i="${i}">
				<span class="ug-appr-count">${esc_a(r.count)}</span>
				<span class="ug-appr-label">${esc_a(r.label)}</span>
				<span class="ug-appr-go">${r.board ? "↓" : "→"}</span>
			</button>`).join("");
	});
}

root_element.addEventListener("click", (e) => {
	if (e.target.closest(".ug-appr-refresh")) return load_approvals();
	const btn = e.target.closest(".ug-appr-row");
	if (!btn) return;
	const r = appr_rows[cint(btn.dataset.i)];
	if (r.board) {
		// the Assignments board is the next block on the same page
		const board = document.querySelector("[custom_block_name='UG Assignments'], .ce-block [data-custom-block-name='UG Assignments']");
		if (board) board.scrollIntoView({ behavior: "smooth" });
		else frappe.show_alert(__("See the Assignments board below."));
		return;
	}
	frappe.route_options = {};
	(r.filters || []).forEach((f) => {
		const [field, op, value] = f.length === 4 ? f.slice(1) : f;
		frappe.route_options[field] = op === "=" ? value : [op, value];
	});
	frappe.set_route("List", r.doctype);
});

load_approvals();
