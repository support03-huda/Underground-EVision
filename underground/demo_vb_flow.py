# Last edited: 2026-12-26  (Job ID Approval Status removed; Responsibility removed from the PO; 2026-12-24: Job ID Mapping Status / Airtel Compliance Status removed from the site); 2026-11-28
# Copyright (c) 2026, huda and contributors
"""2026-11-25: one demo site taken through the whole flow (PO -> survey -> Job ID -> VLC -> material ->
release -> T&D / blowing -> OTDR -> FF1 -> final length -> ATC -> material reco), ready for Vendor Billing.
The Site Commercial and payment requests are left for the tester.

	bench --site ug.local execute underground.demo_vb_flow.make --kwargs "{'confirm': 'ug.local'}"

(also callable as an API method by a System Manager). Every gate runs, as in the UI."""

import frappe
from frappe import _
from frappe.utils import add_days, flt, today

NODE = "DEMO-VB01"
LENGTH = 500  # m, PO civil length = survey length


def day(offset):
	return add_days(today(), offset)


def first(doctype, filters=None):
	return frappe.db.get_value(doctype, filters or {}, "name")


def update(site, **values):
	doc = frappe.get_doc("UG Site", site)
	doc.update(values)
	doc.save(ignore_permissions=True)
	return doc


@frappe.whitelist()
def make(confirm=None, step=None):
	"""2026-11-25: step 1..5 one at a time (each commits, so a slow server never times out the whole flow);
	no step = all."""
	if "System Manager" not in frappe.get_roles():
		frappe.throw(_("Only a System Manager can make demo data."), frappe.PermissionError)
	if confirm != frappe.local.site:
		frappe.throw(_("Pass confirm='{0}' to make the demo site.").format(frappe.local.site))
	out = []
	for n in ([int(step)] if step else range(1, 6)):
		out.append(STEPS[n - 1]())
		frappe.db.commit()
	site = first("UG Site", {"node_id": NODE})
	return {"site": site, "steps": out, "stage": frappe.db.get_value("UG Site", site, "current_stage") if site else None}


def demo_site():
	site = first("UG Site", {"node_id": NODE})
	if not site:
		frappe.throw(_("Run step 1 first."))
	return site


def step_po_survey_job_vlc():
	"""1. PO + survey (feasible, no ROW), Job ID, VLC."""
	if first("UG Site", {"node_id": NODE}):
		return "1: site already there"
	pm = first("UG Employee", {"employee_name": "Demo Project Manager"}) or first("UG Employee")
	supervisor = first("UG Employee", {"employee_name": "Demo Supervisor"})
	vendor = first("UG Vendor", {"vendor_name": "Demo Civil Works"}) or first("UG Vendor")
	zone = first("UG Zone", {"zone_name": ["like", "Demo%"]}) or first("UG Zone")
	work_type = first("UG Work Type", {"name": "Quality Patch"}) or first("UG Work Type")
	site = frappe.get_doc({
		"doctype": "UG Site",
		"po_number": "DEMO-VB-PO-0001",
		"po_receipt_date": day(-120), "po_start_date": day(-120), "po_end_date": day(60),
		"work_type": work_type, "zone": zone,  # 2026-12-26: Responsibility removed from the PO
		"po_lines": [{"item_code": "ICW000004", "scope": "T&D", "qty": LENGTH, "uom": "Meter", "rate": 485,
		              "description": "OFC laying, Trenching & Digging work - Vendor Billing demo",
		              "civil_length": LENGTH, "optical_length": LENGTH}],
		"node_id": NODE, "node_name": "Demo Vendor Billing Site",
		"project_manager": pm, "supervisor": supervisor, "team_vendor": vendor,
		"survey_planned_date": day(-110), "survey_actual_date": day(-108), "survey_status": "Done",
		"survey_length": LENGTH, "survey_tapping_point": "Airtel chamber",
		"site_feasibility": "Feasible",
		"row_required": "No", "row_not_required_reason": "Inside existing Airtel duct corridor (demo)",
		"sld_prepared": 1, "airtel_sld_signature": "Received", "rkbg_sld_signature": "Received",
		"sld_upload_date": day(-100), "airtel_works_upload_status": "Accepted",
		"cwip_id": "CWIP-DEMO-VB01", "cwip_mapping_status": "Correct",
	}).insert(ignore_permissions=True)
	update(site.name, job_id="JOB-DEMO-VB01")
	update(site.name, vlc_request_date=day(-95), vlc_code="61027.TNGQ.DEMOVB01.CONT1252", vlc_status="Received")
	return f"1: {site.name} PO + survey + Job ID + VLC"


def step_material():
	"""2. Airtel inward to Demo Store, outward to the site."""
	return "2: " + material(demo_site())


def step_release_progress():
	"""3. Released to the vendor; T&D 0.5 km and blowing 0.5 km in three Daily Progress entries."""
	site = demo_site()
	vendor = frappe.db.get_value("UG Site", site, "team_vendor")
	update(site, execution_vendor=vendor, execution_release_date=day(-80), execution_start_date=day(-78))
	for offset, td, blowing in ((-75, 0.20, 0), (-70, 0.18, 0.20), (-65, 0.12, 0.30)):
		if not frappe.db.exists("UG Daily Progress", {"ug_site": site, "progress_date": day(offset)}):
			frappe.get_doc({"doctype": "UG Daily Progress", "ug_site": site, "progress_date": day(offset),
			                "vendor": vendor, "td_km": td, "cable_blowing_km": blowing,
			                "remarks": "Demo progress (vendor billing)"}).insert(ignore_permissions=True)
	return "3: released + T&D 0.5 km + blowing 0.5 km"


def step_testing_ff1():
	"""4. OTDR Passed, FF1 submitted (route offered), final length."""
	site = demo_site()
	update(site, splicing_status="Completed", fdms_status="Completed", otdr_status="Passed",
	       final_photos_status="Received", execution_documents_status="Complete")
	update(site, ff1_submission_status="Submitted", ff1_submission_date=day(-40),
	       route_offered_date=day(-40))
	update(site, final_civil_length=LENGTH, final_optical_length=LENGTH, final_length_date=day(-38))
	return "4: OTDR Passed + FF1 + final length"


def step_atc_reco():
	"""5. ATC Approved and material reco Approved."""
	site = demo_site()
	update(site, atc_status="Approved", atc_date=day(-20), clock_off_date=day(-20),
	       reconciliation_status="Approved", mrs_mail_sent_date=day(-25), mrs_approval_date=day(-18),
	       zonal_approval_status="Approved")
	return "5: ATC Approved + material reco Approved"


STEPS = [step_po_survey_job_vlc, step_material, step_release_progress, step_testing_ff1, step_atc_reco]


def material(site):
	"""Airtel inward of cable + duct to 'Demo Store', then outward of the same to the site."""
	if frappe.db.get_value("UG Site", site, "material_dispatched"):
		return "material already at site"
	from underground.erp_stock import company, site_warehouse, stock_enabled

	if not stock_enabled():
		frappe.db.set_value("UG Site", site, "material_dispatched", 1, update_modified=False)
		return "Material marked dispatched (ERPNext stock is off)"
	# 2026-11-25: 24F cable + orange duct (Airtel OFC000018 / DUC000060), else any cable / duct
	items = []
	for preferred, group in (("24F", "Cable"), ("Duct Orange", "Duct")):
		item = preferred if frappe.db.exists("UG Material Item", preferred) else frappe.db.get_value(
			"UG Material Item", {"item_group": group}, "name")
		if item and frappe.db.exists("Item", item):
			items.append(item)
	if not items:
		frappe.throw(_("No Cable / Duct material item found for the demo."))
	# 2026-11-28: the client's first store (only Pune Warje / Raigad exist), no separate demo store
	from underground.erp_stock import store_list

	stores = store_list()
	if not stores:
		frappe.throw(_("No store warehouse under UG Stores."))
	store = stores[0].name
	common = {"doctype": "Stock Entry", "company": company(), "posting_date": day(-90), "set_posting_time": 1}
	receipt = frappe.get_doc({**common, "stock_entry_type": "Material Receipt", "purpose": "Material Receipt",
	                          "ug_po_challan_verified": 1, "ug_quantity_checked": 1,
	                          "items": [{"item_code": i, "qty": LENGTH, "t_warehouse": store} for i in items]})
	receipt.insert(ignore_permissions=True)
	receipt.submit()
	site_wh = site_warehouse(site)
	frappe.local.flags.ug_site_wh = None  # 2026-11-25: the new site warehouse must be known to the stock hooks
	outward = frappe.get_doc({**common, "posting_date": day(-85), "stock_entry_type": "Material Transfer",
	                          "purpose": "Material Transfer", "ug_site": site,
	                          "items": [{"item_code": i, "qty": LENGTH, "s_warehouse": store,
	                                     "t_warehouse": site_wh} for i in items]})
	outward.insert(ignore_permissions=True)
	outward.submit()
	return f"Material: {receipt.name} inward, {outward.name} outward ({', '.join(items)})"
