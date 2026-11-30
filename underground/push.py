# Last edited: 2026-11-30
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
	import requests

	url = get_setting("push_service_url")
	if not url or not frappe.db.exists("Notification Log", log):
		return
	n = frappe.db.get_value("Notification Log", log, ["for_user", "subject", "document_type", "document_name"], as_dict=True)
	devices = frappe.get_all("UG Push Device", filters={"user": n.for_user, "enabled": 1}, fields=["name", "token"])
	if not devices:
		return
	title = frappe._(n.document_type) if n.document_type else frappe._("Alert")
	data = {"log": log, "doctype": n.document_type, "name": n.document_name, "site": site_of(n.document_type, n.document_name)}
	messages = [{"to": d.token, "title": title, "body": text(n.subject)[:240], "data": data, "channelId": "default",
	             "sound": "default", "priority": "high"} for d in devices]
	try:
		r = requests.post(url, json=messages, headers={"Accept": "application/json"}, timeout=15)
		result = (r.json() or {}).get("data") or []
	except Exception:
		frappe.log_error(title="UG push: could not send")
		return
	# a phone that uninstalled the app / changed its token: stop sending to it
	for d, res in zip(devices, result if isinstance(result, list) else []):
		if (res or {}).get("status") == "error" and ((res.get("details") or {}).get("error") == "DeviceNotRegistered"):
			frappe.db.set_value("UG Push Device", d.name, "enabled", 0, update_modified=False)
