# Last edited: 2026-12-04  (push data carries the screen to open for a site still hidden from the user)
# Copyright (c) 2026, huda and contributors
"""2026-11-30: phone push notifications for the mobile app. Every bell alert (Notification Log) the system already makes -
DPR approved / rejected, vendor rate sent / approved, site assigned, payment paid, SLA alerts ... - is also pushed to the
user's phones (UG Push Device) through the push service in UG Settings (Expo push service). Sent in the background after
the record is saved, so a slow or failed push never blocks the desk."""

import re

import frappe

from underground.utils import get_setting

# fields that tell the app which site a record belongs to (to open it on tap)
SITE_FIELDS = ("ug_site", "site")


def on_notification_log(doc, method=None):
	"""hooks: Notification Log after_insert."""
	if not doc.for_user or not frappe.db.exists("UG Push Device", {"user": doc.for_user, "enabled": 1}):
		return
	frappe.enqueue("underground.push.send", queue="short", enqueue_after_commit=True, log=doc.name)


def text(html):
	return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html or "")).replace("&nbsp;", " ").replace("&amp;", "&").strip()


def site_of(doctype, name):
	if not (doctype and name):
		return None
	if doctype == "UG Site":
		return name
	meta = frappe.get_meta(doctype)
	for f in SITE_FIELDS:
		if meta.has_field(f):
			return frappe.db.get_value(doctype, name, f)
	return None


def send(log):
	"""Push one Notification Log to every enabled phone of its user."""
	if not frappe.db.exists("Notification Log", log):
		return
	n = frappe.db.get_value("Notification Log", log, ["for_user", "subject", "document_type", "document_name"], as_dict=True)
	title = frappe._(n.document_type) if n.document_type else frappe._("Alert")
	data = {"log": log, "doctype": n.document_type, "name": n.document_name, "site": site_of(n.document_type, n.document_name)}
	# 2026-12-04: a site not accepted yet (or taken away) cannot open: the app goes to My Work / Alerts instead
	from underground.mobile import open_screen

	screen = open_screen(n.for_user, n.document_type, n.document_name)
	if screen:
		data.update({"screen": screen, "site": None})
	push_to_user(n.for_user, title, text(n.subject)[:240], data)


def push_to_user(user, title, body, data=None):
	"""2026-12-02: push to every enabled phone of the user; returns Expo's answer per phone. Errors are logged
	(e.g. InvalidCredentials = the Android FCM key is not uploaded to Expo for the APK)."""
	import requests

	url = get_setting("push_service_url")
	devices = frappe.get_all("UG Push Device", filters={"user": user, "enabled": 1}, fields=["name", "token", "platform"])
	if not url or not devices:
		return []
	messages = [{"to": d.token, "title": title, "body": body, "data": data or {}, "channelId": "default",
	             "sound": "default", "priority": "high"} for d in devices]
	headers = {"Accept": "application/json", "Content-Type": "application/json"}
	from frappe.utils.password import get_decrypted_password

	token = get_decrypted_password("UG Settings", "UG Settings", "push_access_token", raise_exception=False)
	if token:  # 2026-12-02: Expo "enhanced push security" for the production APK
		headers["Authorization"] = f"Bearer {token}"
	try:
		r = requests.post(url, json=messages, headers=headers, timeout=15)
		answer = r.json() or {}
	except Exception:
		frappe.log_error(title="UG push: could not send")
		return [{"status": "error", "message": "push service not reachable"}]
	if answer.get("errors"):
		frappe.log_error(title="UG push: rejected by the push service", message=frappe.as_json(answer["errors"]))
	result = answer.get("data") or []
	result = result if isinstance(result, list) else [result]
	for d, res in zip(devices, result):
		if (res or {}).get("status") != "error":
			continue
		error = (res.get("details") or {}).get("error")
		if error == "DeviceNotRegistered":
			# a phone that uninstalled the app / changed its token: stop sending to it
			frappe.db.set_value("UG Push Device", d.name, "enabled", 0, update_modified=False)
		else:
			frappe.log_error(title=f"UG push: {error or 'error'} ({d.platform or 'phone'})", message=frappe.as_json(res))
	return [{"device": d.name, "platform": d.platform, **(res or {})} for d, res in zip(devices, result)]


@frappe.whitelist(methods=["POST"])
def test_push():
	"""2026-12-02: a test notification to the phones of the logged-in user, with the push service's answer."""
	user = frappe.session.user
	if not frappe.db.exists("UG Push Device", {"user": user, "enabled": 1}):
		frappe.throw(frappe._("No phone is registered for {0}: log in to the mobile app on the phone first.").format(user))
	return push_to_user(user, frappe._("UG ERP test"), frappe._("Push notifications are working on this phone."),
	                    {"test": 1})
