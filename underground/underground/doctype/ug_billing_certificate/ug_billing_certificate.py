# Last edited: 2026-12-19  (submitted ATC certificate always fills the site's ATC tab - status, date, clock-off, certificate, AT offer date; cancel clears them; 2026-12-11: Save -> Submit -> Create Invoice: site ATC Approved and the billing alert on Submit, not on save)
# Copyright (c) 2026, huda and contributors
"""UG Billing Certificate — the ATC certificate received for a Job ID (2026-11-28: ATC only, no ATOC), uploaded by the ATC team.
The PO number printed on it is checked against the job's POs (it is sometimes wrong). On upload the
Billing team is told; the billing stages of that certificate become billable (see UG Invoice)."""

import re

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


def digits(value):
	return re.sub(r"\D", "", str(value or ""))


class UGBillingCertificate(Document):
	def before_validate(self):
		# 2026-11-21: attaching Airtel's certificate PDF fills the certificate (and finds the job) by itself
		if self.attachment and (self.is_new() or self.has_value_changed("attachment")):
			values = read_certificate_values(self.attachment)
			# 2026-11-27: a replaced PDF overwrites what the old one filled (a new form keeps what was typed)
			replace = not self.is_new()
			for field, value in values.items():
				if field in ("job_id", "ug_site"):
					continue
				if value not in (None, "", 0) and (replace or not self.get(field)):
					self.set(field, value)
			if not self.ug_site and values.get("ug_site"):
				self.ug_site = values["ug_site"]
			if values.get("job_id") and self.ug_site and not frappe.db.get_value("UG Site", self.ug_site, "job_id"):
				frappe.db.set_value("UG Site", self.ug_site, "job_id", values["job_id"])
			self.flags.read_job_id = values.get("job_id")

	def validate(self):
		self.check_po()
		self.check_job()
		self.check_length()
		if frappe.db.exists("UG Billing Certificate", {"ug_site": self.ug_site, "certificate_type": self.certificate_type,
		                                               "name": ["!=", self.name]}):
			frappe.msgprint(_("Job {0} already has an {1} certificate.").format(self.job_id or self.ug_site, self.certificate_type),
			                indicator="orange", alert=True)

	def check_po(self):
		"""The PO no on the certificate against the job's POs (all revisions)."""
		site = frappe.get_doc("UG Site", self.ug_site)
		known = {digits(site.po_number), digits(site.get("original_po_number"))}
		for line in site.get("po_lines") or []:
			if line.airtel_po:
				po = frappe.db.get_value("Airtel PO", line.airtel_po, ["po_no", "po_number"], as_dict=True) or {}
				known |= {digits(line.airtel_po), digits(po.get("po_no")), digits(po.get("po_number"))}
		known.discard("")
		# 2026-11-21: a certificate can name several POs ("10005586/10005588"): any one of the job's matches
		parts = [digits(p) for p in re.split(r"[/,;&]+|\s+", self.po_number_on_certificate or "") if digits(p)]
		match = lambda given: any(given == k or (len(given) >= 6 and (k.endswith(given) or given.endswith(k))) for k in known)
		if not parts:
			self.po_check, self.po_check_note = "Not Checked", None
		elif any(match(g) for g in parts):
			self.po_check, self.po_check_note = "Matches", _("Matches the job's PO.")
		else:
			self.po_check = "Mismatch"
			self.po_check_note = _("PO {0} on the certificate is not a PO of this job ({1}). Bill against the correct PO "
			                       "and ask Airtel to correct the certificate.").format(
				self.po_number_on_certificate, ", ".join(sorted(known)) or "-")

	def check_job(self):
		job = self.flags.read_job_id
		site_job = frappe.db.get_value("UG Site", self.ug_site, "job_id")
		if job and site_job and str(job) != str(site_job):
			frappe.msgprint(_("The certificate is for Job ID {0}, but site {1} has Job ID {2}.").format(job, self.ug_site, site_job),
			                indicator="red", title=_("Job ID Mismatch"))

	def check_length(self):
		"""2026-12-04: test run on live - ATC said 805 m, the site's final length (DPRs) was 880 m, and nobody was
		told. The bill goes on the ATC length, so a difference is shown (not stopped)."""
		if not self.ug_site:
			return
		final = frappe.db.get_value("UG Site", self.ug_site, ["final_civil_length", "final_optical_length"], as_dict=True) or {}
		diffs = []
		for label, cert, site in ((_("Civil"), self.get("civil_length"), final.get("final_civil_length")),
		                          (_("Optical"), self.get("optical_length"), final.get("final_optical_length"))):
			if flt(cert) and flt(site) and abs(flt(cert) - flt(site)) >= 1:
				diffs.append(_("{0}: certificate {1} m, site final {2} m").format(label, flt(cert, 2), flt(site, 2)))
		if diffs:
			frappe.msgprint("<br>".join(diffs), indicator="orange", title=_("ATC Length Differs"))

	def before_submit(self):
		# 2026-12-11: user's ask - Save, then Submit, then the invoice. A certificate whose PO is not this job's is fixed first.
		if self.po_check == "Mismatch":
			frappe.throw(self.po_check_note or _("The PO on the certificate is not a PO of this job."), title=_("PO Mismatch"))

	def on_cancel(self):
		# 2026-12-11: the site's ATC goes back to Pending when no other submitted ATC certificate is left
		if self.certificate_type == "ATC" and not frappe.db.exists("UG Billing Certificate", {
				"ug_site": self.ug_site, "certificate_type": "ATC", "docstatus": 1, "name": ["!=", self.name]}):
			frappe.db.set_value("UG Site", self.ug_site, {"atc_status": "Pending", "atc_certificate": None,  # 2026-12-19: synced fields
			                    "atc_certificate_no": None, "at_offer_acceptance_date": None})  # 2026-12-19: cleared too
			from underground.underground.doctype.ug_site.ug_site import refresh_site

			refresh_site(self.ug_site)

	def on_submit(self):
		# 2026-12-11: was after_insert - the site's ATC is Approved and Billing is told only once the certificate is submitted
		from underground.underground.doctype.ug_invoice.ug_invoice import notify, role_users

		if self.certificate_type == "ATC":
			# 2026-12-19: user - "when ATC gets approved it should get synced to the site's ATC tab, approved date and everything
			# filled automatically": the submitted certificate always sets the site's ATC fields (it only filled empty ones before)
			values = {"atc_status": "Approved", "atc_date": self.certificate_date,  # 2026-12-19: approved, on the certificate date
			          "atc_certificate": self.name, "atc_certificate_no": self.certificate_no,  # 2026-12-19: which certificate
			          "at_offer_acceptance_date": self.get("at_offer_acceptance_date")}  # 2026-12-19
			# 2026-12-04: test run 2 - the AT clearance date on the certificate is the clock-off
			if self.get("at_clearance_date"):
				values["clock_off_date"] = self.at_clearance_date
			if frappe.db.exists("UG Site", self.ug_site):  # 2026-12-19
				frappe.db.set_value("UG Site", self.ug_site, values)
				# 2026-12-04: and the site's stage / Billing Ready follow at once (they waited for the next site save)
				from underground.underground.doctype.ug_site.ug_site import refresh_site

				refresh_site(self.ug_site)
		notify([*role_users("UG Billing Invoicing"), *role_users("UG Material")], self,  # 2026-12-01: + Material (process sheet)
		       _("{0} received: Job {1}").format(self.certificate_type, self.job_id or self.ug_site),
		       _("{0} certificate {1} dated {2} is uploaded; the {0} billing is due.{3}").format(
			       self.certificate_type, self.certificate_no, frappe.format_value(self.certificate_date, "Date"),
			       " " + self.po_check_note if self.po_check == "Mismatch" else ""))



def find_site(values):
	"""2026-11-21: the job of a certificate: by Job ID, else by its PO number(s), else by its node."""
	job = values.get("job_id")
	if job:
		site = frappe.db.get_value("UG Site", {"job_id": str(job)}, "name")
		if site:
			return site
	for po in re.split(r"[/,\s]+", values.get("po_number_on_certificate") or ""):
		po = digits(po)
		if not po:
			continue
		site = frappe.db.get_value("UG Site", {"po_number": ["like", f"%{po}"]}, "name")
		if site:
			return site
		airtel_po = frappe.db.get_value("Airtel PO", {"po_no": ["like", f"%{po}"]}, "name")
		if airtel_po:
			site = frappe.db.get_value("Airtel PO Line", {"parent": airtel_po, "ug_site": ["is", "set"]}, "ug_site")
			if site:
				return site
	for node in (values.get("connectivity_from"), values.get("connectivity_to")):
		node = (node or "").strip()
		if node and len(node) >= 4:
			site = frappe.db.get_value("UG Site", {"node_id": node}, "name")
			if site:
				return site
	return None


def read_certificate_values(file_url):
	from underground.certificate_reader import read_certificate

	try:
		content = frappe.get_doc("File", {"file_url": file_url}).get_content()
		values = read_certificate(content)
	except Exception:
		frappe.log_error(title="Certificate PDF not read")
		return {}
	values["ug_site"] = find_site(values)
	return values


@frappe.whitelist()
def read_certificate_file(file_url):
	"""2026-11-21: for the form: the values of an attached certificate PDF."""
	frappe.has_permission("UG Billing Certificate", "create", throw=True)
	frappe.get_doc("File", {"file_url": file_url}).check_permission("read")
	return read_certificate_values(file_url)
