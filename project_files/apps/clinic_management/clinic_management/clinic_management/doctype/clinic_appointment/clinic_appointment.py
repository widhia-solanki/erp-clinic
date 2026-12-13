import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import format_time, get_time, getdate

# Statuses that still hold the time slot. A cancelled appointment frees it.
ACTIVE_STATUSES = ("Scheduled", "Confirmed", "Completed", "No-show")


class ClinicAppointment(Document):
	def validate(self):
		self.appointment_date = getdate(self.appointment_date)
		self.appointment_time = get_time(self.appointment_time).strftime("%H:%M:%S")
		self.reason = (self.reason or "").strip() or "General check-up"

		# Copy display fields here too, so they are right even when saved through the API.
		self.patient_name, self.mobile = frappe.db.get_value(
			"Clinic Patient", self.patient, ["patient_name", "mobile"]
		) or (None, None)
		if not self.patient_name:
			frappe.throw(_("Patient {0} does not exist.").format(self.patient))

		doctor = frappe.db.get_value("Doctor", self.doctor, ["doctor_name", "status"], as_dict=True)
		if not doctor:
			frappe.throw(_("Doctor {0} does not exist.").format(self.doctor))
		self.doctor_name = doctor.doctor_name
		if doctor.status != "Active" and (self.is_new() or self.has_value_changed("doctor")):
			frappe.throw(_("{0} is inactive and cannot take appointments.").format(doctor.doctor_name))

		self.set_slot_keys()
		self.check_clash()

	def set_slot_keys(self):
		if self.status in ACTIVE_STATUSES:
			at = f"{self.appointment_date}|{self.appointment_time}"
			self.doctor_slot = f"{self.doctor}|{at}"
			self.patient_slot = f"{self.patient}|{at}"
		else:
			self.doctor_slot = None
			self.patient_slot = None

	def check_clash(self):
		"""Friendly message for a double booking. The unique slot columns also block it at
		database level when two people book the same slot at the same moment."""
		if not self.doctor_slot:
			return
		when = _("{0} at {1}").format(
			frappe.utils.formatdate(self.appointment_date), format_time(self.appointment_time, "hh:mm a")
		)
		for field, message in (
			("doctor_slot", _("{0} already has an appointment on {1}.").format(self.doctor_name, when)),
			("patient_slot", _("{0} already has an appointment on {1}.").format(self.patient_name, when)),
		):
			other = frappe.db.get_value(
				"Clinic Appointment", {field: self.get(field), "name": ("!=", self.name or "")}
			)
			if other:
				frappe.throw(f"{message} ({other})", title=_("Time slot taken"))
