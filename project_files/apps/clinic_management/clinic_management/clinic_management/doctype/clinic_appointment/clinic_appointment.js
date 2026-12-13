// Desk form: only active doctors, and one-click status buttons for staff who can edit.
frappe.ui.form.on("Clinic Appointment", {
	setup(frm) {
		frm.set_query("doctor", () => ({ filters: { status: "Active" } }));
	},
	refresh(frm) {
		if (frm.is_new() || !frm.perm[0]?.write) return;
		const next = {
			Scheduled: ["Confirmed", "Completed", "No-show", "Cancelled"],
			Confirmed: ["Completed", "No-show", "Cancelled"],
		}[frm.doc.status] || [];
		next.forEach((status) =>
			frm.add_custom_button(__(status), () =>
				frappe
					.call("clinic_management.api.set_appointment_status", { appointment: frm.doc.name, status })
					.then(() => frm.reload_doc()),
				__("Set status"),
			),
		);
	},
});
