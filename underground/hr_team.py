# Last edited: 2026-12-31  (only the teams shown in Underground; 2026-12-14: new: manager attendance dashboard - team today, month report, one employee)
"""2026-12-14: user's ask - a manager dashboard for Admin and COO in the app, as in the Location Tracker (punch-only
manager screens: Team today, month Report, Employee detail). Built here from Employee Checkin, approved Leave
Application, submitted Attendance, Shift Assignment / Shift Type and the company holiday list. Who may open it comes
from UG Settings > Team Dashboard roles - nothing about roles is fixed here. Vendors are never in the team."""

import calendar

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, get_datetime, now_datetime, nowdate


def can_see_team(user=None):
	"""2026-12-14: roles of UG Settings > Team Dashboard (Admin, COO to start)."""
	roles = [r.role for r in (frappe.get_cached_doc("UG Settings").get("roles_team_dashboard") or [])]
	return bool(set(roles) & set(frappe.get_roles(user or frappe.session.user)))


def _check():
	"""2026-12-14: Frappe HR on the site and the login may see the team."""
	if "hrms" not in frappe.get_installed_apps() or not can_see_team():
		frappe.throw(_("Not permitted"), frappe.PermissionError)


def _team():
	"""2026-12-14: active employees (vendors' logins left out) with what the rows show."""
	from underground.employee_team import ug_team_filter  # 2026-12-31: teams shown in Underground
	from underground.hr_leave import is_vendor

	meta = frappe.get_meta("Employee")
	fields = ["name", "employee_name", "designation", "department", "cell_number", "user_id", "date_of_joining", "company"]
	fields += [f for f in ("ug_designation", "custom_employee_type", "default_shift") if meta.has_field(f)]
	rows = frappe.get_all("Employee", filters={"status": "Active", **ug_team_filter()}, fields=fields, order_by="employee_name asc")
	return [e for e in rows if not (e.user_id and is_vendor(e.user_id))]


def _shifts(emp_names, day):
	"""2026-12-14: {employee: (start minutes, grace minutes, shift name)} from the active Shift Assignment of the day."""
	out = {}
	types = {s.name: s for s in frappe.get_all("Shift Type", fields=["name", "start_time", "late_entry_grace_period"])}
	for a in frappe.get_all("Shift Assignment", filters={"employee": ["in", emp_names], "docstatus": 1, "status": "Active",
	                                                        "start_date": ["<=", day]},
	                        fields=["employee", "shift_type", "end_date"], order_by="start_date asc"):
		if a.end_date and getdate(a.end_date) < getdate(day):
			continue
		st = types.get(a.shift_type)
		if st and st.start_time is not None:
			secs = st.start_time.total_seconds() if hasattr(st.start_time, "total_seconds") else 0
			out[a.employee] = (int(secs // 60), cint(st.late_entry_grace_period), a.shift_type)
	return out


def _mins(dt):
	"""2026-12-14: minutes after midnight of a datetime."""
	d = get_datetime(dt)
	return d.hour * 60 + d.minute


def _day_punches(rows):
	"""2026-12-14: first IN and last OUT after it (same rule as the app: repeated punches do not move the day)."""
	ins = sorted(get_datetime(r.time) for r in rows if (r.log_type or "").upper() == "IN")
	first = ins[0] if ins else None
	outs = sorted(get_datetime(r.time) for r in rows if (r.log_type or "").upper() == "OUT" and (not first or get_datetime(r.time) >= first))
	return first, (outs[-1] if outs else None)


def _row(e, shifts):
	"""2026-12-14: the fixed part of a team row."""
	return {"employee": e.name, "employee_name": e.employee_name, "designation": e.get("ug_designation") or e.designation,
	        "department": e.department, "phone": e.cell_number,
	        "is_field": (e.get("custom_employee_type") or "") == "Field Employee",
	        "shift": (shifts.get(e.name) or (None, None, None))[2]}


@frappe.whitelist()
def team_today():
	"""2026-12-14: one row per employee for today - on duty / day done / not in / on leave, in / out, worked, late."""
	_check()
	today, now = nowdate(), now_datetime()
	team = _team()
	names = [e.name for e in team] or [""]
	shifts = _shifts(names, today)
	punches = {}
	for c in frappe.get_all("Employee Checkin", filters={"employee": ["in", names], "time": ["between", [f"{today} 00:00:00", f"{today} 23:59:59"]]},
	                        fields=["employee", "log_type", "time"]):
		punches.setdefault(c.employee, []).append(c)
	leaves = {l.employee: l.leave_type for l in frappe.get_all("Leave Application", fields=["employee", "leave_type"],
	          filters={"employee": ["in", names], "status": "Approved", "docstatus": 1, "from_date": ["<=", today], "to_date": [">=", today]})}
	rows = []
	for e in team:
		first, last = _day_punches(punches.get(e.name, []))
		status = ("done" if last else "onDuty") if first else ("onLeave" if e.name in leaves else "notIn")
		worked = int(((last or now) - first).total_seconds() // 60) if first else 0
		start, grace, _name = shifts.get(e.name) or (None, 0, None)
		late = max(0, _mins(first) - (start + grace)) if first and start is not None else 0
		rows.append({**_row(e, shifts), "status": status, "punch_in": first.strftime("%H:%M") if first else None,
		             "punch_out": last.strftime("%H:%M") if last else None, "worked_minutes": max(0, worked),
		             "late_minutes": late, "leave_type": leaves.get(e.name),
		             "shift_start": f"{start // 60:02d}:{start % 60:02d}" if start is not None else None})
	return {"date": today, "updated": now.strftime("%H:%M"), "rows": rows}


def _holidays(company, start, end):
	"""2026-12-14: holiday dates of the company's holiday list in the period."""
	hl = frappe.db.get_value("Company", company, "default_holiday_list") if company else None
	if not hl:
		return set()
	return {getdate(d) for d in frappe.get_all("Holiday", filters={"parent": hl, "holiday_date": ["between", [start, end]]}, pluck="holiday_date")}


def _month_days(team, year, month):
	"""2026-12-14: {employee: {date: day dict}} for the month up to today - Attendance first, else the punches;
	approved leave; a working day with nothing = Absent; holidays and days before joining are left out."""
	year, month = cint(year), cint(month)
	start = getdate(f"{year}-{month:02d}-01")
	end = getdate(f"{year}-{month:02d}-{calendar.monthrange(year, month)[1]:02d}")
	upto = min(end, getdate(nowdate()))
	names = [e.name for e in team] or [""]
	shifts = _shifts(names, upto)
	att = {}
	for a in frappe.get_all("Attendance", filters={"employee": ["in", names], "docstatus": 1, "attendance_date": ["between", [start, end]]},
	                        fields=["employee", "attendance_date", "status", "working_hours", "late_entry"]):
		att[(a.employee, getdate(a.attendance_date))] = a
	punches = {}
	for c in frappe.get_all("Employee Checkin", filters={"employee": ["in", names], "time": ["between", [f"{start} 00:00:00", f"{end} 23:59:59"]]},
	                        fields=["employee", "log_type", "time"]):
		punches.setdefault((c.employee, getdate(c.time)), []).append(c)
	leave_days = {}
	for l in frappe.get_all("Leave Application", filters={"employee": ["in", names], "status": "Approved", "docstatus": 1,
	                                                       "from_date": ["<=", end], "to_date": [">=", start]},
	                        fields=["employee", "from_date", "to_date", "leave_type", "half_day"]):
		d = max(getdate(l.from_date), start)
		while d <= min(getdate(l.to_date), end):
			leave_days[(l.employee, d)] = l.leave_type
			d = frappe.utils.add_days(d, 1)
	holidays = _holidays(team[0].company if team else None, start, end)
	out = {}
	for e in team:
		days = {}
		joined = getdate(e.date_of_joining) if e.date_of_joining else start
		d = start
		while d <= upto:
			if d >= joined:
				a, p = att.get((e.name, d)), punches.get((e.name, d))
				first, last = _day_punches(p) if p else (None, None)
				s_start, grace, _n = shifts.get(e.name) or (None, 0, None)
				late = bool(first and s_start is not None and _mins(first) > s_start + grace)
				if a:
					status, hours, late = a.status, flt(a.working_hours), bool(a.late_entry) or late
				elif first:
					status = "Present"
					hours = round(((last or (now_datetime() if d == getdate(nowdate()) else first)) - first).total_seconds() / 3600, 2)
				elif (e.name, d) in leave_days:
					status, hours = "On Leave", 0
				elif d in holidays:
					status, hours = "Holiday", 0
				else:
					status, hours = ("Absent" if d < getdate(nowdate()) else "Not In"), 0
				days[d] = {"date": str(d), "status": status, "hours": hours, "late": late,
				           "in": first.strftime("%H:%M") if first else None, "out": last.strftime("%H:%M") if last else None,
				           "leave_type": leave_days.get((e.name, d))}
			d = frappe.utils.add_days(d, 1)
		out[e.name] = days
	return out, shifts


def _summary(days):
	"""2026-12-14: month totals of one employee."""
	s = {"present": 0, "half_day": 0, "absent": 0, "on_leave": 0, "late": 0, "hours": 0.0}
	for d in days.values():
		key = {"Present": "present", "Work From Home": "present", "Half Day": "half_day", "Absent": "absent", "On Leave": "on_leave"}.get(d["status"])
		if key:
			s[key] += 1
		s["late"] += 1 if d["late"] else 0
		s["hours"] += d["hours"] or 0
	s["hours"] = round(s["hours"], 1)
	return s


@frappe.whitelist()
def team_month(year=None, month=None):
	"""2026-12-14: month report - one row per employee (present, half day, absent, leave, late days, hours)."""
	_check()
	today = getdate(nowdate())
	year, month = cint(year) or today.year, cint(month) or today.month
	team = _team()
	days, shifts = _month_days(team, year, month)
	rows = [{**_row(e, shifts), **_summary(days.get(e.name, {}))} for e in team]
	total = {k: round(sum(r[k] for r in rows), 1) for k in ("present", "half_day", "absent", "on_leave", "late", "hours")}
	return {"year": year, "month": month, "rows": rows, "total": total, "people": len(rows)}


@frappe.whitelist()
def team_employee(employee, year=None, month=None):
	"""2026-12-14: one employee - profile, month totals, day by day, leave balance, home location."""
	_check()
	today = getdate(nowdate())
	year, month = cint(year) or today.year, cint(month) or today.month
	team = [e for e in _team() if e.name == employee]
	if not team:
		frappe.throw(_("Employee {0} not found").format(employee))
	e = team[0]
	days, shifts = _month_days(team, year, month)
	mine = days.get(e.name, {})
	leaves = []
	for a in frappe.get_all("Leave Allocation", filters={"employee": e.name, "docstatus": 1, "from_date": ["<=", today], "to_date": [">=", today]},
	                        fields=["leave_type", "total_leaves_allocated"]):
		used = sum(flt(x) for x in frappe.get_all("Leave Application", filters={"employee": e.name, "leave_type": a.leave_type,
		           "status": ["in", ["Open", "Approved"]], "docstatus": ["<", 2]}, pluck="total_leave_days"))
		leaves.append({"leave_type": a.leave_type, "allocated": flt(a.total_leaves_allocated), "used": used,
		               "balance": round(flt(a.total_leaves_allocated) - used, 2)})
	home = frappe.db.get_value("Employee Home Location", e.name, ["approval_status", "address"], as_dict=True) \
		if frappe.db.exists("DocType", "Employee Home Location") else None
	return {"profile": {**_row(e, shifts), "joined": str(e.date_of_joining or "")}, "year": year, "month": month,
	        "summary": _summary(mine), "days": sorted(mine.values(), key=lambda d: d["date"], reverse=True),
	        "leaves": leaves, "home": home}
