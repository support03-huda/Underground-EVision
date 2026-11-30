// Last edited: 2026-11-24
// Copyright (c) 2026, huda and contributors
// 2026-11-24: ERPNext Material Request of a UG site: shows what the site's Project Manager already holds
// (issued / used / returned / in hand on all his sites) before more material is given.

frappe.ui.form.on("Material Request", {
	refresh(frm) {
		if (frm.doc.ug_site && window.ug_show_pm_material) ug_show_pm_material(frm);
	},

	ug_site(frm) {
		if (window.ug_show_pm_material) ug_show_pm_material(frm);
	},
});
