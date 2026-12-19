# Last edited: 2026-12-19  (Every Step roles decide leave / home location too; home location: sent from the app, approved / rejected by the COO; office staff get the office location on their shift - punch only there, as on 8005; HR set-up runs from the Employee itself - UG Employee no longer used; the approver's own leave needs no approval - approved and sent to HR at once; new: leave flow - employee applies, the leave approver (COO) approves / rejects from the app,
# the leave is then submitted by itself, the employee is told (with the reason when rejected) and HR gets it for record)
"""2026-12-14: user's ask - every login except vendors punches in / out, has attendance and leave in the app.
A leave goes to the Leave Approver of UG Settings (the COO); once he approves it is submitted straight away and HR is
told (no second approval). Rejected = the employee is told with the reason and can send it again.
Who approves and who is told come from UG Settings (Leave section) - nothing fixed here. Runs only where Frappe HR
(HRMS) is installed; elsewhere every function is a no-op."""

import frappe
from frappe import _
from frappe.utils import getdate, nowdate

REASON_FIELD = "custom_rejection_reason"  # 2026-12-14: Leave Application field made by patch ug_leave_flow


def hr_installed():
	"""2026-12-14: Frappe HR on this site?"""
	return "hrms" in frappe.get_installed_apps()


def settings():
	"""2026-12-14: (leave approver user, [users told when a leave is approved]) from UG Settings."""
	from underground.utils import get_role_users

	s = frappe.get_cached_doc("UG Settings")
	roles = [r.role for r in (s.get("roles_leave_hr") or [])]
	return s.get("leave_approver"), get_role_users(*roles) if roles else []


def is_vendor(user):
	"""2026-12-14: vendors get no attendance / leave."""
	return "UG Vendor" in frappe.get_roles(user) or bool(frappe.db.exists("UG Vendor", {"user": user}))


def _bell(users, subject, doc):
	"""2026-12-14: bell + phone push (same as every other UG alert)."""
	from underground.alerts import notify

	notify(list(set(filter(None, users))), subject, doc)


# ---- 2026-12-14: Leave Application events (hooks.doc_events)
def own_leave(doc, approver):
	"""2026-12-14: the leave of the approver himself (the COO)."""
	return bool(approver) and frappe.db.get_value("Employee", doc.employee, "user_id") == approver


def before_validate(doc, method=None):
	"""2026-12-14: an open leave always goes to the Leave Approver of UG Settings; his own leave is approved as it is
	made (user's ask: "Anil's leave directly goes to HR, no approvals")."""
	approver, _hr = settings()
	if approver and doc.docstatus == 0 and doc.status == "Open":
		doc.leave_approver = approver
		if doc.is_new() and own_leave(doc, approver):
			doc.status = "Approved"  # 2026-12-14: no approval step for the approver's own leave


def after_insert(doc, method=None):
	"""2026-12-14: tell the approver a leave waits for him; the approver's own leave is submitted at once (HR told)."""
	if doc.docstatus == 0 and doc.status == "Approved" and own_leave(doc, settings()[0]):
		own = frappe.get_doc(doc.doctype, doc.name)
		own.flags.ignore_permissions = True  # 2026-12-14: his own leave, nothing to approve
		own.submit()
		doc.docstatus, doc.status = own.docstatus, own.status  # 2026-12-14: the app sees it as done
		return
	_bell([doc.leave_approver], _("Leave request from {0}: {1} to {2}").format(doc.employee_name, doc.from_date, doc.to_date), doc)


def on_submit(doc, method=None):
	"""2026-12-14: decided - tell the employee (reason when rejected); approved also goes to HR for record."""
	user = frappe.db.get_value("Employee", doc.employee, "user_id")
	if doc.status == "Approved":
		_bell([user], _("Your leave {0} to {1} is approved").format(doc.from_date, doc.to_date), doc)
		_approver, hr = settings()
		_bell(hr, _("Leave approved for {0}: {1} to {2} ({3} days)").format(doc.employee_name, doc.from_date, doc.to_date, doc.total_leave_days), doc)
	elif doc.status == "Rejected":
		_bell([user], _("Your leave {0} to {1} is rejected: {2}").format(doc.from_date, doc.to_date, doc.get(REASON_FIELD) or ""), doc)


# ---- 2026-12-14: the approver's dashboard (app)
def is_approver(user=None):
	"""2026-12-14: only the Leave Approver of UG Settings uses the dashboard."""
	from underground.utils import is_super  # 2026-12-19: Can Approve / Reject Every Step

	approver, _hr = settings()
	return (bool(approver) and approver == (user or frappe.session.user)) or is_super(user)  # 2026-12-19: + Every Step


LEAVE_FIELDS = ["name", "employee", "employee_name", "leave_type", "from_date", "to_date", "half_day", "total_leave_days",
                "description", "status", "posting_date", "modified"]  # 2026-12-14: card fields


@frappe.whitelist()
def leave_dashboard():
	"""2026-12-14: waiting leaves, who is on leave today, and the last decisions."""
	if not hr_installed() or not (is_approver() or is_home_approver()):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	from underground.utils import is_super  # 2026-12-19: Can Approve / Reject Every Step

	user, today = frappe.session.user, nowdate()
	mine = {} if is_super() else {"leave_approver": user}  # 2026-12-19: Every Step roles see every waiting leave
	pending = frappe.get_all("Leave Application", fields=LEAVE_FIELDS, order_by="from_date asc",
	                         filters={**mine, "status": "Open", "docstatus": 0})
	for p in pending:  # 2026-12-14: balance of that leave type, so he can decide
		p["balance"] = _balance(p.employee, p.leave_type, p.from_date)
	today_off = frappe.get_all("Leave Application", fields=["employee_name", "leave_type", "to_date"],
	                           filters={"status": "Approved", "docstatus": 1, "from_date": ["<=", today], "to_date": [">=", today]})
	recent = frappe.get_all("Leave Application", fields=LEAVE_FIELDS + [REASON_FIELD], order_by="modified desc", limit=30,
	                        filters={**mine, "status": ["in", ["Approved", "Rejected"]], "docstatus": 1})  # 2026-12-19: same scope
	month = getdate(today).replace(day=1)
	return {"pending": pending, "today": today_off, "recent": recent,
	        "homes": pending_homes() if is_home_approver() else [],  # 2026-12-14: home locations to approve
	        "approved_month": sum(1 for r in recent if r.status == "Approved" and getdate(r.modified) >= month),
	        "rejected_month": sum(1 for r in recent if r.status == "Rejected" and getdate(r.modified) >= month)}


def _balance(employee, leave_type, date):
	"""2026-12-14: Frappe HR's own balance (None when it cannot tell)."""
	try:
		from hrms.hr.doctype.leave_application.leave_application import get_leave_balance_on

		return get_leave_balance_on(employee, leave_type, date)
	except Exception:
		return None


@frappe.whitelist(methods=["POST"])
def decide_leave(name, approve, reason=None):
	"""2026-12-14: approve / reject (reason needed) - the leave is submitted at once, nothing more for HR to approve."""
	if not hr_installed() or not is_approver():
		frappe.throw(_("Only the leave approver can do this."), frappe.PermissionError)
	doc = frappe.get_doc("Leave Application", name)
	if doc.docstatus != 0 or doc.status != "Open":
		frappe.throw(_("This leave is already decided."))
	approve = frappe.utils.cint(approve)
	if not approve and not (reason or "").strip():
		frappe.throw(_("Give the reason for rejecting."))
	doc.status = "Approved" if approve else "Rejected"
	if not approve:
		doc.set(REASON_FIELD, reason.strip())
	doc.flags.ignore_permissions = True  # 2026-12-14: checked above - he is the approver of this leave
	doc.submit()
	return doc.status


# ---- 2026-12-14: HR set-up of an Employee (employee.on_update) - the Employee is the one master (no UG Employee)
def hr_setup(emp):
	"""2026-12-14: an active Employee with a login (not a vendor) gets the Employee role, the leave approver, and the
	leave policy / shift of UG Settings when it has none yet."""
	if not hr_installed() or not emp.user_id or is_vendor(emp.user_id):
		return
	approver, _hr = settings()
	if approver and approver != emp.user_id and not emp.leave_approver:
		frappe.db.set_value("Employee", emp.name, "leave_approver", approver)  # 2026-12-14: every leave goes to the COO
	u = frappe.get_doc("User", emp.user_id)
	if "Employee" not in {r.role for r in u.roles}:
		u.flags.ignore_permissions = True  # 2026-12-14: HR / Admin keep employees, not users
		u.add_roles("Employee")
	s = frappe.get_cached_doc("UG Settings")
	company = emp.company or s.get("hr_company")
	if (s.get("hr_leave_policy") and frappe.db.exists("Leave Policy", s.hr_leave_policy)
			and not frappe.db.exists("Leave Policy Assignment", {"employee": emp.name, "docstatus": 1})):
		lp = _leave_period(company)
		if lp:  # 2026-12-14: allocates the leaves of the period (Frappe HR pro-rates by joining date)
			lpa = frappe.get_doc({"doctype": "Leave Policy Assignment", "employee": emp.name, "leave_policy": s.hr_leave_policy,
			                      "assignment_based_on": "Leave Period", "leave_period": lp,
			                      "effective_from": frappe.db.get_value("Leave Period", lp, "from_date")})
			lpa.insert(ignore_permissions=True)
			lpa.submit()
	if (s.get("hr_shift_type") and frappe.db.exists("Shift Type", s.hr_shift_type)
			and not frappe.db.exists("Shift Assignment", {"employee": emp.name, "docstatus": 1, "status": "Active"})):
		sa = frappe.get_doc({"doctype": "Shift Assignment", "employee": emp.name, "shift_type": s.hr_shift_type,
		                     "company": company, "start_date": nowdate(), "status": "Active",
		                     "shift_location": office_location(s.hr_shift_type)})  # 2026-12-14: office staff punch at the office
		sa.insert(ignore_permissions=True)
		sa.submit()  # 2026-12-14: active shift for punch in / out


def office_location(shift_type):
	"""2026-12-14: the office Shift Location of UG Settings goes with the office shift (UG Settings > New Employee
	Shift); field shifts get none - punch from anywhere, as on 8005."""
	s = frappe.get_cached_doc("UG Settings")
	loc = s.get("hr_office_location")
	if not loc or not frappe.db.exists("Shift Location", loc) or shift_type != s.get("hr_shift_type"):
		return None
	return loc


def _leave_period(company):
	"""2026-12-14: the active Leave Period of today."""
	return frappe.db.get_value("Leave Period", {"company": company, "is_active": 1, "from_date": ["<=", nowdate()],
	                                            "to_date": [">=", nowdate()]}, "name")


# ---- 2026-12-14: home location - the employee sends the GPS point from the app, the approver (UG Settings, the COO)
# approves / rejects it; only an approved home counts for punching from home. Rejected = sent again from the app.
HOME = "Employee Home Location"  # 2026-12-14: one record per employee (named by the employee)
HOME_REASON = "rejection_reason"  # 2026-12-14: field made by patch ug_home_location


def home_approver():
	"""2026-12-14: who approves home locations - UG Settings, else the leave approver."""
	s = frappe.get_cached_doc("UG Settings")
	return s.get("home_location_approver") or s.get("leave_approver")


def is_home_approver(user=None):
	"""2026-12-14: the home-location approver of UG Settings."""
	from underground.utils import is_super  # 2026-12-19: Can Approve / Reject Every Step

	a = home_approver()
	return (bool(a) and a == (user or frappe.session.user)) or is_super(user)  # 2026-12-19: + Every Step


@frappe.whitelist(methods=["POST"])
def submit_home_location(latitude, longitude, address=None):
	"""2026-12-14: the login's own home point - saved as Pending for the approver (a new point replaces a rejected
	or pending one; an approved one is locked)."""
	if not hr_installed() or not frappe.db.exists("DocType", HOME):
		frappe.throw(_("Home location is not set up on this site."))
	emp = frappe.db.get_value("Employee", {"user_id": frappe.session.user, "status": "Active"}, ["name", "employee_name", "company_email"], as_dict=True)
	if not emp:
		frappe.throw(_("No active employee record for your login."))
	if frappe.db.get_value(HOME, emp.name, "approval_status") == "Approved":
		frappe.throw(_("Your home location is approved already. Ask HR to change it."))
	approver_user = home_approver()
	approver = frappe.db.get_value("Employee", {"user_id": approver_user}, ["name", "company_email"], as_dict=True) or {}
	lat, lng = float(latitude), float(longitude)
	values = {"latitude": lat, "longitude": lng, "address": address or "", "captured_on": frappe.utils.now_datetime(),
	          "captured_by_device": "GPS", "approval_status": "Pending", "approver": approver.get("name"),
	          "approver_email": approver.get("company_email") or approver_user, "employee_email": emp.company_email,
	          "approved_by": "", "approved_on": None, HOME_REASON: "",
	          "location": frappe.as_json({"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {},
	                                      "geometry": {"type": "Point", "coordinates": [lng, lat]}}]})}
	doc = frappe.get_doc(HOME, emp.name) if frappe.db.exists(HOME, emp.name) else frappe.new_doc(HOME)
	doc.update({"employee": emp.name, **{k: v for k, v in values.items() if doc.meta.has_field(k)}})
	doc.flags.ignore_permissions = True  # 2026-12-14: only the login's own record (found above)
	doc.save()
	_bell([approver_user], _("Home location from {0} waits for your approval").format(emp.employee_name), doc)
	return doc.approval_status


@frappe.whitelist(methods=["POST"])
def decide_home(name, approve, reason=None):
	"""2026-12-14: the approver approves / rejects (reason needed) a home location; the employee is told."""
	if not hr_installed() or not is_home_approver():
		frappe.throw(_("Only the home location approver can do this."), frappe.PermissionError)
	doc = frappe.get_doc(HOME, name)
	if doc.approval_status != "Pending":
		frappe.throw(_("This home location is already decided."))
	approve = frappe.utils.cint(approve)
	if not approve and not (reason or "").strip():
		frappe.throw(_("Give the reason for rejecting."))
	doc.approval_status = "Approved" if approve else "Rejected"
	doc.approved_by = frappe.session.user
	doc.approved_on = frappe.utils.now_datetime()
	if doc.meta.has_field(HOME_REASON):
		doc.set(HOME_REASON, "" if approve else reason.strip())
	doc.flags.ignore_permissions = True  # 2026-12-14: checked above - he is the approver
	doc.save()
	user = frappe.db.get_value("Employee", doc.employee, "user_id")
	_bell([user], _("Your home location is approved: you can punch in from home") if approve
	      else _("Your home location is rejected: {0}").format(reason.strip()), doc)
	return doc.approval_status


def pending_homes():
	"""2026-12-14: home locations waiting for the approver (dashboard)."""
	if not frappe.db.exists("DocType", HOME):
		return []
	return frappe.get_all(HOME, filters={"approval_status": "Pending"}, order_by="captured_on asc",
	                      fields=["name", "employee", "employee_name", "latitude", "longitude", "address", "captured_on"])
