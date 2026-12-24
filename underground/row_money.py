# Last edited: 2026-12-26  (no PM bell for an Old Site (data entry); 2026-12-24: the site's PM is told of every ROW budget / extension / payment step; 2026-12-19: ROW Budget Approved On - date and time of the CFO's final approval, cleared when sent again; decide: no approving own record, COO and CFO steps by two people; ROW budget from the site's one length x rate; a payment request is sent only with Send for Approval, from the desk or the app's My Work; 2026-12-15: app_work: ROW work for the mobile app; budget made from the ROW tab: send_site_budget, site budget status; new: ROW budget, payment requests and budget extensions - ROW Manager -> COO -> CFO -> Accounts)
# Copyright (c) 2026, huda and contributors
"""2026-12-15: ROW money, per the client's ROW flow (ROW_update.docx, part 2).

- UG ROW Budget: one per site - authority lines (length x rate) make the projected cost; ROW Manager sends it,
  COO then CFO approve it; the approved amount is the site's ROW budget.
- UG ROW Payment Request: purpose, amount and justification; blocked when it is more than the available budget
  (available = approved budget - amount paid - pending requests); COO then CFO approve; Accounts releases it.
- UG ROW Budget Extension: extra amount with reason and documents; COO then CFO approve; the budget goes up.

Who does what is UG Settings -> Who Can Do What (roles_row_*); purposes (and which ones count against the budget or
are refundable SD / BG) are the UG ROW Payment Purpose list. Nothing about roles or amounts is written here."""

import frappe
from frappe import _
from frappe.utils import flt, now_datetime

from underground.utils import can, check_not_own_entry, get_role_users, roles_for  # 2026-12-19: + approval safety

MANAGER, COO, CFO, ACCOUNTS = "roles_row_manager", "roles_row_coo", "roles_row_cfo", "roles_row_accounts"  # 2026-12-15
BUDGET, REQUEST, EXTENSION = "UG ROW Budget", "UG ROW Payment Request", "UG ROW Budget Extension"  # 2026-12-15
DOCTYPES = (BUDGET, REQUEST, EXTENSION)  # 2026-12-15: the three that go through COO -> CFO
EDITABLE = ("Draft", "Needs Correction")  # 2026-12-15: the owner may change the record only in these
HOLDING = ("Pending COO", "Pending CFO", "Approved")  # 2026-12-15: an unpaid request in these holds budget
DECISIONS = ("Approved", "Rejected", "Needs Correction")  # 2026-12-15: what the COO / CFO may answer
LEVEL = {"Pending COO": ("coo", COO), "Pending CFO": ("cfo", CFO)}  # 2026-12-15: whose turn, by status


def users_of(key):
	"""2026-12-15: enabled users with a role of that "Who Can Do What" list (for the bell)."""
	return get_role_users(*(roles_for(key) - {"System Manager"}))


def budget_of(site):
	"""2026-12-15: the site's ROW Budget name (one per site), or None."""
	return frappe.db.get_value(BUDGET, {"ug_site": site}, "name") if site else None


def totals(site, exclude=None):
	"""2026-12-15: the site's ROW money from its payment requests. `exclude` leaves one request out (the one being
	checked), so its own amount is not counted twice."""
	rows = frappe.get_all(REQUEST, filters={"ug_site": site, "name": ["!=", exclude or ""]},
	                      fields=["status", "payment_status", "amount", "released_amount", "counts_against_budget",
	                              "refundable"])
	paid = [r for r in rows if r.payment_status == "Paid"]  # 2026-12-15: released by Accounts
	return frappe._dict(
		paid=sum(flt(r.released_amount) for r in paid if r.counts_against_budget),  # 2026-12-15: spent from the budget
		pending=sum(flt(r.amount) for r in rows if r.counts_against_budget and r.payment_status != "Paid"
		            and r.status in HOLDING),  # 2026-12-15: asked / approved, not paid yet
		refundable=sum(flt(r.released_amount) for r in paid if r.refundable),  # 2026-12-15: SD / BG, comes back
		outside=sum(flt(r.released_amount) for r in paid if not r.counts_against_budget),  # 2026-12-15: not in budget
	)


def available(site, exclude=None):
	"""2026-12-15: (approved budget, totals, available) - available = approved - paid - pending."""
	approved = flt(frappe.db.get_value(BUDGET, {"ug_site": site, "status": "Approved"}, "approved_budget"))
	t = totals(site, exclude)
	return approved, t, approved - t.paid - t.pending


def check_budget(doc):
	"""2026-12-15: ERP control - a payment request more than the available budget is blocked."""
	if not doc.counts_against_budget:  # 2026-12-15: SD / BG and other purposes outside the budget are not checked
		return
	if not frappe.db.exists(BUDGET, {"ug_site": doc.ug_site, "status": "Approved"}):
		frappe.throw(_("Site {0} has no approved ROW budget yet. Make the ROW Budget and get it approved first.").format(
			doc.node_id or doc.ug_site))
	approved, t, free = available(doc.ug_site, doc.name)
	doc.approved_budget, doc.paid_so_far, doc.other_pending, doc.available_budget = approved, t.paid, t.pending, free
	if flt(doc.amount) > flt(free) + 0.01:  # 2026-12-15: paise rounding allowed
		frappe.throw(_("This request ({0}) is more than the available ROW budget ({1}) by {2}. "
		               "Raise a ROW Budget Extension first.").format(_fmt(doc.amount), _fmt(free),
		                                                             _fmt(flt(doc.amount) - flt(free))))


def _fmt(v):
	return frappe.utils.fmt_money(flt(v), currency="INR", precision=0)  # 2026-12-15: ₹ amounts in messages


def refresh(site):
	"""2026-12-15: write the money totals on the site's ROW Budget and on the UG Site (ROW Budget & Payments)."""
	if not site or not frappe.db.exists("UG Site", site):
		return
	budget = budget_of(site)
	approved, t, free = available(site)
	if budget:
		frappe.db.set_value(BUDGET, budget, {"amount_paid": t.paid, "pending_commitments": t.pending,
		                                     "available_budget": free if approved else 0, "refundable_paid": t.refundable,
		                                     "outside_budget_paid": t.outside}, update_modified=False)
	meta = frappe.get_meta("UG Site")
	values = {"row_budget": budget, "row_approved_budget": approved, "row_paid": t.paid, "row_pending": t.pending,
	          "row_available": free if approved else 0, "row_refundable_paid": t.refundable,
	          "row_budget_status": frappe.db.get_value(BUDGET, budget, "status") if budget else None}  # 2026-12-15: status in ROW tab
	frappe.db.set_value("UG Site", site, {k: v for k, v in values.items() if meta.has_field(k)}, update_modified=False)


@frappe.whitelist(methods=["POST"])
def send_site_budget(site):
	"""2026-12-15: "Send ROW Budget for Approval" in the UG Site's ROW tab - the site's ROW Length x Rate / m (2026-12-16: one figure for all authorities) becomes the
	site's ROW Budget (made the first time, refreshed when it was sent back / rejected) and it goes to the COO."""
	if not can(MANAGER):
		frappe.throw(_("Only the ROW Manager sends the ROW budget."), frappe.PermissionError)
	frappe.has_permission("UG Site", "read", site, throw=True)
	s = frappe.get_doc("UG Site", site)
	# 2026-12-16: the site's one ROW Length x Rate / m (same for all its authorities)
	rows = list(s.row_authorities) if s.row_required != "No" else []
	if not rows or not flt(s.get("row_projected_cost")):
		frappe.throw(_("Enter the ROW Length (m) and Rate / m in the site's ROW tab first, then save the site."))
	name = budget_of(site)
	doc = frappe.get_doc(BUDGET, name) if name else frappe.new_doc(BUDGET)
	if name and doc.status not in EDITABLE + ("Rejected",):  # 2026-12-15: already with COO / CFO, or approved
		frappe.throw(_("ROW Budget {0} is {1}. For more money raise a ROW Budget Extension.").format(name, _(doc.status)))
	doc.ug_site = site
	# 2026-12-16: the authorities are listed; the length and rate are the site's one figure
	doc.set("lines", [{"authority_type": r.authority_type, "row_authority": r.row_authority} for r in rows])
	doc.total_length_m, doc.rate_per_m = flt(s.row_length_m), flt(s.row_rate_per_m)
	doc.flags.ug_row_send = True  # 2026-12-15: validate totals it and marks it sent to the COO
	doc.save(ignore_permissions=True)
	return doc.status


def lock(doc):
	"""2026-12-15: after sending, only the approval steps (and Accounts' release) change the record."""
	if doc.is_new() or doc.flags.ug_row_step:
		return
	before = doc.get_doc_before_save()
	if before and before.status not in EDITABLE + ("Rejected",) * (doc.doctype == BUDGET):
		frappe.throw(_("{0} is {1} - it cannot be changed now.").format(doc.name, _(before.status)))


def mark_sent(doc):
	"""2026-12-15: the record goes to the COO (fresh decisions)."""
	doc.status = "Pending COO"
	doc.sent_by, doc.sent_on = frappe.session.user, now_datetime()
	if doc.meta.has_field("approved_on"):  # 2026-12-19: sent again - not approved any more until the CFO approves
		doc.approved_on = None
	for level in ("coo", "cfo"):
		for f in ("decision", "by", "on", "remarks"):
			doc.set(f"{level}_{f}", None)
	doc.flags.ug_row_sent = True  # 2026-12-15: on_update sends the bell


def tell_pm(doc, subject, already=()):
	"""2026-12-24: user - the site's PM gets a bell for everything that happens in ROW (budget, extension, payment
	request: sent, COO / CFO decision, payment released). Skipped when the PM was already told in the same step."""
	from underground.alerts import notify

	pm, old = frappe.db.get_value("UG Site", doc.ug_site, ["pm_user", "old_site"]) if doc.get("ug_site") else (None, 0)
	if pm and pm not in already and not old:  # 2026-12-26: old site - no bell
		notify([pm], _("ROW: {0}").format(subject), doc)


def after_sent(doc):
	"""2026-12-15: bell to the COO list once a record is sent."""
	if doc.flags.ug_row_sent:
		from underground.alerts import notify

		notify(users_of(COO), _("{0} {1} for {2} waiting for your approval").format(_(doc.doctype), doc.name,
		                                                                            doc.node_id or doc.ug_site), doc)
		# 2026-12-24: the PM too - what was sent and its amount
		tell_pm(doc, _("{0} {1} ({2}) sent for COO approval{3}").format(_(doc.doctype), doc.name, doc.node_id or doc.ug_site,
		        ": " + _fmt(row_amount(doc)) if row_amount(doc) else ""))


def row_amount(doc):
	"""2026-12-24: the money of a ROW record, for the PM's bell (payment amount / budget / extra budget)."""
	return flt(doc.get("amount") or doc.get("projected_cost") or doc.get("additional_budget"))


@frappe.whitelist(methods=["POST"])
def send_for_approval(doctype, name):
	"""2026-12-15: ROW Manager sends a Draft / Needs Correction record (the Budget's "Send for Approval" button)."""
	if doctype not in DOCTYPES:
		frappe.throw(_("Not a ROW money record."))
	if not can(MANAGER):
		frappe.throw(_("Only the ROW Manager sends this for approval."), frappe.PermissionError)
	doc = frappe.get_doc(doctype, name)
	if doc.status not in EDITABLE + ("Rejected",):
		frappe.throw(_("{0} is already {1}.").format(doc.name, _(doc.status)))
	# 2026-12-15: a Budget is built first and sent with this button; a request / extension is sent by saving it, so for
	# those this is a plain save (their controller runs the checks again and sends it)
	# 2026-12-16: a payment request is no longer sent by saving - only by this button (its checks run again here)
	doc.flags.ug_row_step = doctype == BUDGET
	doc.flags.ug_row_send = True  # 2026-12-15: the controller runs its checks and marks it sent
	doc.save(ignore_permissions=True)
	return doc.status


@frappe.whitelist(methods=["POST"])
def decide(doctype, name, decision, remarks=None):
	"""2026-12-15: COO (first) or CFO (final) - Approved / Rejected / Needs Correction, with a reason when not approved."""
	if doctype not in DOCTYPES or decision not in DECISIONS:
		frappe.throw(_("This action is not available here."))
	doc = frappe.get_doc(doctype, name)
	level, key = LEVEL.get(doc.status) or (None, None)
	if not level:
		frappe.throw(_("{0} is {1} - nothing to decide.").format(doc.name, _(doc.status)))
	if not can(key):
		frappe.throw(_("Only the {0} decides this step.").format(level.upper()), frappe.PermissionError)
	remarks = (remarks or "").strip()
	if decision != "Approved" and not remarks:
		frappe.throw(_("Write the reason first."))
	if decision == "Approved":  # 2026-12-19: not the maker / sender; the CFO step not by the one who did the COO step
		check_not_own_entry([doc.owner, doc.get("sent_by")] + ([doc.get("coo_by")] if level == "cfo" else []), _(doctype))
	if decision == "Approved" and doctype == REQUEST:
		check_budget(doc)  # 2026-12-15: the budget may have been used since it was sent
	doc.set(f"{level}_decision", decision)
	doc.set(f"{level}_by", frappe.session.user)
	doc.set(f"{level}_on", now_datetime())
	doc.set(f"{level}_remarks", remarks or None)
	final = decision == "Approved" and level == "cfo"
	doc.status = ("Pending CFO" if level == "coo" else "Approved") if decision == "Approved" else decision
	doc.flags.ug_row_step = True
	doc.save(ignore_permissions=True)
	if final:
		on_approved(doc)
	refresh(doc.ug_site)
	_tell(doc, level, decision, remarks)
	from underground.approvals import log_decision

	log_decision(doctype, name, {"Approved": "Approved", "Rejected": "Rejected", "Needs Correction": "Sent Back"}[decision],
	             _(doctype), remarks)
	return doc.status


def on_approved(doc):
	"""2026-12-15: CFO's final approval - the budget becomes the site's ROW budget / the extension adds to it."""
	if doc.doctype == BUDGET:
		doc.db_set({"original_budget": flt(doc.original_budget) or flt(doc.projected_cost),
		            "approved_budget": flt(doc.projected_cost),
		            "approved_on": doc.cfo_on or now_datetime()})  # 2026-12-19: user - date and time it got approved
	elif doc.doctype == EXTENSION:
		budget = frappe.get_doc(BUDGET, doc.row_budget)
		budget.db_set({"approved_budget": flt(budget.approved_budget) + flt(doc.additional_budget),
		               "extensions": (budget.extensions or 0) + 1})
		budget.add_comment("Comment", _("Budget extended by {0} ({1}): {2}").format(_fmt(doc.additional_budget), doc.name,
		                                                                              doc.reason))


def _tell(doc, level, decision, remarks):
	"""2026-12-15: bells after a decision - next approver, the sender, and Accounts for an approved payment."""
	from underground.alerts import notify

	what = f"{_(doc.doctype)} {doc.name} ({doc.node_id or doc.ug_site})"
	# 2026-12-24: the site's PM is told of every decision (not twice if the PM sent it)
	tell_pm(doc, _("{0}: {1} by the {2}{3}").format(what, _(decision), level.upper(), (" - " + remarks) if remarks else ""),
	        already=[doc.sent_by or doc.owner] if decision != "Approved" or level == "cfo" else [])
	if decision != "Approved":
		notify([doc.sent_by or doc.owner], _("{0}: {1} by {2} - {3}").format(what, _(decision), level.upper(), remarks), doc)
	elif level == "coo":
		notify(users_of(CFO), _("{0} approved by the COO - waiting for your approval").format(what), doc)
	else:
		notify([doc.sent_by or doc.owner], _("{0} approved by the CFO").format(what), doc)
		notify(users_of(ACCOUNTS), _("{0} approved - {1}").format(
			what, _("release the payment") if doc.doctype == REQUEST else _("ROW budget for your records")), doc)


@frappe.whitelist(methods=["POST"])
def release_payment(name, payment_date, payment_mode, reference_no, released_amount=None, payment_proof=None):
	"""2026-12-15: Accounts releases an approved payment request (date, mode incl. Demand Draft, DD / UTR no)."""
	if not can(ACCOUNTS):
		frappe.throw(_("Only Accounts releases ROW payments."), frappe.PermissionError)
	doc = frappe.get_doc(REQUEST, name)
	if doc.status != "Approved" or doc.payment_status == "Paid":
		frappe.throw(_("{0} is not an approved, unpaid request.").format(name))
	if not (payment_date and payment_mode and (reference_no or "").strip()):
		frappe.throw(_("Enter the payment date, mode and DD / reference number."))
	amount = flt(released_amount) or flt(doc.amount)
	if amount > flt(doc.amount) + 0.01:
		frappe.throw(_("Released amount is more than the approved amount {0}.").format(_fmt(doc.amount)))
	doc.update({"payment_status": "Paid", "payment_date": payment_date, "payment_mode": payment_mode,
	            "reference_no": reference_no.strip(), "released_amount": amount, "released_by": frappe.session.user,
	            "payment_proof": payment_proof or None})
	doc.flags.ug_row_step = True
	doc.save(ignore_permissions=True)
	refresh(doc.ug_site)
	from underground.alerts import notify

	notify([doc.sent_by or doc.owner], _("ROW payment {0} ({1}) released: {2}").format(doc.name, doc.node_id or doc.ug_site,
	                                                                                   _fmt(amount)), doc)
	tell_pm(doc, _("payment {0} ({1}) released: {2}, {3} {4}").format(doc.name, doc.node_id or doc.ug_site, _fmt(amount),
	        payment_mode, reference_no.strip()), already=[doc.sent_by or doc.owner])  # 2026-12-24: PM told of the payment
	return "ok"


@frappe.whitelist()
def site_authorities(site):
	"""2026-12-15: the site's ROW authorities as budget lines (rate from ROW Authority Type -> Rate / m)."""
	frappe.has_permission("UG Site", "read", site, throw=True)
	rows = frappe.get_all("UG Site ROW Authority", filters={"parent": site, "parenttype": "UG Site"},
	                      fields=["authority_type", "row_authority", "row_length_m"], order_by="idx")
	rates = dict(frappe.get_all("ROW Authority Type", fields=["name", "rate_per_m"], as_list=True))
	return [dict(r, rate_per_m=flt(rates.get(r.authority_type))) for r in rows]


@frappe.whitelist()
def budget_figures(site):
	"""2026-12-15: approved / paid / pending / available now - for the forms' "Budget Now" and "Budget Check"."""
	frappe.has_permission("UG Site", "read", site, throw=True)
	approved, t, free = available(site)
	budget = frappe.db.get_value(BUDGET, {"ug_site": site}, ["name", "status", "original_budget"], as_dict=True) or {}
	return {"budget": budget.get("name"), "status": budget.get("status"), "original": flt(budget.get("original_budget")),
	        "approved": approved, "paid": t.paid, "pending": t.pending, "available": free}


@frappe.whitelist()
def site_records(site):
	"""2026-12-15: the site's ROW Budget, payment requests and budget extensions - shown in the UG Site's ROW tab."""
	frappe.has_permission("UG Site", "read", site, throw=True)
	out = {"can_manage": can(MANAGER)}
	for key, doctype, fields in (
		("budgets", BUDGET, ["name", "status", "projected_cost", "approved_budget", "approved_on", "modified"]),  # 2026-12-19: + approved_on
		("requests", REQUEST, ["name", "status", "purpose", "amount", "payment_status", "released_amount", "modified"]),
		("extensions", EXTENSION, ["name", "status", "additional_budget", "reason", "modified"]),
	):
		out[key] = frappe.get_list(doctype, filters={"ug_site": site}, fields=fields, order_by="creation desc") \
			if frappe.has_permission(doctype, "read") else []  # 2026-12-15: only for the roles that may see ROW money
	return out


# ---------------------------------------------------------------- 2026-12-15: ROW work in the mobile app (My Work)
AMOUNT_FIELD = {BUDGET: "projected_cost", REQUEST: "amount", EXTENSION: "additional_budget"}  # 2026-12-15: money shown
DETAIL_FIELD = {BUDGET: None, REQUEST: "purpose", EXTENSION: "reason"}  # 2026-12-15: one line about the record


def _app_items(doctype, filters):
	"""2026-12-15: records of one ROW money doctype as app cards (no permission check - the caller decides who sees)."""
	fields = ["name", "ug_site", "node_id", "status", "sent_by", "coo_remarks", "cfo_remarks", AMOUNT_FIELD[doctype]]
	fields += [f for f in (DETAIL_FIELD[doctype],) if f]
	if doctype == REQUEST:  # 2026-12-15: what the approver needs to see on a payment request
		fields += ["justification", "approved_budget", "paid_so_far", "other_pending", "available_budget",
		           "counts_against_budget", "demand_note_no"]
	out = []
	for r in frappe.get_all(doctype, filters=filters, fields=fields, order_by="modified asc", limit_page_length=100):
		r.doctype, r.label = doctype, _(doctype.replace("UG ", ""))  # 2026-12-15: "ROW Budget" etc.
		r.amount = flt(r.get(AMOUNT_FIELD[doctype]))
		r.detail = r.get(DETAIL_FIELD[doctype]) if DETAIL_FIELD[doctype] else None
		r.remarks = r.cfo_remarks or r.coo_remarks  # 2026-12-15: last reason given (sent back / rejected)
		out.append(r)
	return out


def app_work(user=None):
	"""2026-12-15: the app's My Work -> ROW: COO / CFO decisions, Accounts' releases, the ROW Manager's budgets to send
	and records sent back. Who sees what is UG Settings -> Who Can Do What (same checks as decide / release / send)."""
	user = user or frappe.session.user
	out = {"decide": [], "release": [], "send": [], "fix": [], "modes": []}
	for status, key in (("Pending COO", COO), ("Pending CFO", CFO)):
		if can(key):  # 2026-12-15: COO sees "Pending COO", CFO "Pending CFO"
			for doctype in DOCTYPES:
				out["decide"] += _app_items(doctype, {"status": status})
	if can(ACCOUNTS):  # 2026-12-15: approved, unpaid payment requests
		out["release"] = _app_items(REQUEST, {"status": "Approved", "payment_status": "Unpaid"})
		out["modes"] = frappe.get_all("UG Payment Mode", pluck="name", order_by="name asc")  # 2026-12-15: DD / NEFT / ...
	if can(MANAGER):
		# 2026-12-15: sites whose ROW rows are costed and whose budget is not sent yet (or came back)
		for s in frappe.get_all("UG Site", filters={"row_required": "Yes", "row_projected_cost": [">", 0],
		                                            "final_ug_status": "Active"},  # 2026-12-15: running sites only
		                        fields=["name", "node_id", "node_name", "row_projected_cost", "row_budget_status"],
		                        limit_page_length=200):
			if not s.row_budget_status or s.row_budget_status in EDITABLE + ("Rejected",):
				out["send"].append(s)
		# 2026-12-15: payment requests / extensions sent back or rejected - corrected on the record and sent again
		for doctype in (REQUEST, EXTENSION):
			out["fix"] += _app_items(doctype, {"status": ["in", ["Needs Correction", "Rejected"]]})
		# 2026-12-16: saved payment requests not sent yet - the app's "Send for Approval" button
		out["fix"] += _app_items(REQUEST, {"status": "Draft"})
	return out
