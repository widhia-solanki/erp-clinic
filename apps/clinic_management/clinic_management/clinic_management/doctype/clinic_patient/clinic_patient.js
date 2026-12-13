// Desk form: shortcuts to book an appointment or write a report for this patient.
frappe.ui.form.on("Clinic Patient", {
	setup(frm) {
		frm.set_query("referred_by", () => ({ filters: { status: "Active" } }));
	},
	refresh(frm) {
		if (frm.is_new()) return;
		if (frappe.model.can_create("Clinic Appointment")) {
			frm.add_custom_button(__("Book appointment"), () =>
				frappe.new_doc("Clinic Appointment", { patient: frm.doc.name }),
			);
		}
		if (frappe.model.can_create("Clinic Report")) {
			frm.add_custom_button(__("Write report"), () =>
				frappe.new_doc("Clinic Report", { patient: frm.doc.name }),
			);
		}
	},
});
