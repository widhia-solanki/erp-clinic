// Desk form: fill the report from its template, and only offer enabled templates.
frappe.ui.form.on("Clinic Report", {
	setup(frm) {
		frm.set_query("template", () => ({ filters: { status: "Enabled" } }));
		frm.set_query("doctor", () => ({ filters: { status: "Active" } }));
	},
	refresh(frm) {
		if (!frm.doc.docstatus && frm.doc.template) {
			frm.add_custom_button(__("Refill from template"), () => {
				if (!frm.doc.body) return fill(frm);
				frappe.confirm(__("Replace the report text with the template?"), () => fill(frm));
			});
		}
	},
	template: (frm) => frm.doc.body || fill(frm),
	patient: (frm) => frm.is_new() && !frm.__edited && fill(frm),
});

function fill(frm) {
	if (!frm.doc.template) return;
	frappe
		.call({
			method: "clinic_management.api.render_report",
			args: {
				template: frm.doc.template,
				patient: frm.doc.patient,
				doctor: frm.doc.doctor,
				report_date: frm.doc.report_date,
			},
		})
		.then((r) => frm.set_value("body", r.message));
}
