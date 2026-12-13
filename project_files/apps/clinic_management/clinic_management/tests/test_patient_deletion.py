import random

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, today

from clinic_management.api import delete_appointment, delete_patient, delete_report


class TestPatientDeletion(FrappeTestCase):
	def make_patient(self, with_service=False):
		service = None
		if with_service:
			service = frappe.get_doc(
				{
					"doctype": "Clinic Service",
					"service_name": f"Deletion test {frappe.generate_hash(length=8)}",
					"cost": 100,
				}
			).insert(ignore_permissions=True)

		patient = frappe.get_doc(
			{
				"doctype": "Clinic Patient",
				"patient_name": "Deletion Test Patient",
				"mobile": f"9{random.randint(0, 999_999_999):09d}",
				"age": 30,
				"gender": "Other",
				"services": [{"service": service.name}] if service else [],
			}
		).insert(ignore_permissions=True)
		return patient

	def test_deletes_patient_without_history(self):
		patient = self.make_patient()

		result = delete_patient(patient.name)

		self.assertEqual(result, {"deleted": patient.name})
		self.assertFalse(frappe.db.exists("Clinic Patient", patient.name))

	def test_patient_with_history_must_have_appointments_and_reports_deleted_first(self):
		patient = self.make_patient(with_service=True)
		doctor = frappe.get_doc(
			{"doctype": "Doctor", "doctor_name": f"Deletion Doctor {frappe.generate_hash(length=8)}"}
		).insert(ignore_permissions=True)
		template = frappe.get_doc(
			{
				"doctype": "Report Template",
				"template_name": f"Deletion Template {frappe.generate_hash(length=8)}",
				"body": "Report for {{ patient_name }}",
			}
		).insert(ignore_permissions=True)
		appointment = frappe.get_doc(
			{
				"doctype": "Clinic Appointment",
				"patient": patient.name,
				"doctor": doctor.name,
				"appointment_date": add_days(today(), 1),
				"appointment_time": "10:00:00",
			}
		).insert(ignore_permissions=True)
		report = frappe.get_doc(
			{
				"doctype": "Clinic Report",
				"patient": patient.name,
				"template": template.name,
				"doctor": doctor.name,
				"report_date": today(),
				"body": "Patient report",
			}
		).insert(ignore_permissions=True)
		service_row = frappe.get_value("Clinic Patient Service", {"parent": patient.name}, "name")

		with self.assertRaises(frappe.ValidationError):
			delete_patient(patient.name)
		self.assertTrue(frappe.db.exists("Clinic Patient", patient.name))
		self.assertTrue(frappe.db.exists("Clinic Appointment", appointment.name))
		self.assertTrue(frappe.db.exists("Clinic Report", report.name))

		original_user = frappe.session.user
		try:
			frappe.set_user("Guest")
			for doctype, name in (("Clinic Appointment", appointment.name), ("Clinic Report", report.name)):
				with self.assertRaises(frappe.PermissionError):
					frappe.delete_doc(doctype, name)
		finally:
			frappe.set_user(original_user)

		self.assertEqual(delete_appointment(appointment.name), {"deleted": appointment.name})
		self.assertFalse(frappe.db.exists("Clinic Appointment", appointment.name))
		self.assertTrue(frappe.db.exists("Clinic Patient", patient.name))
		self.assertTrue(frappe.db.exists("Clinic Report", report.name))
		self.assertEqual(delete_report(report.name), {"deleted": report.name})
		self.assertFalse(frappe.db.exists("Clinic Report", report.name))
		self.assertTrue(frappe.db.exists("Clinic Patient", patient.name))
		result = delete_patient(patient.name)

		self.assertEqual(result, {"deleted": patient.name})
		for doctype, name in (
			("Clinic Patient", patient.name),
			("Clinic Appointment", appointment.name),
			("Clinic Report", report.name),
			("Clinic Patient Service", service_row),
		):
			self.assertFalse(frappe.db.exists(doctype, name), f"{doctype} {name} was not deleted")

	def test_individual_deletes_require_delete_permission(self):
		patient = self.make_patient()
		doctor = frappe.get_doc(
			{"doctype": "Doctor", "doctor_name": f"Permission Doctor {frappe.generate_hash(length=8)}"}
		).insert(ignore_permissions=True)
		appointment = frappe.get_doc(
			{
				"doctype": "Clinic Appointment",
				"patient": patient.name,
				"doctor": doctor.name,
				"appointment_date": add_days(today(), 1),
				"appointment_time": "10:00:00",
			}
		).insert(ignore_permissions=True)
		template = frappe.get_doc(
			{
				"doctype": "Report Template",
				"template_name": f"Permission Template {frappe.generate_hash(length=8)}",
				"body": "Report for {{ patient_name }}",
			}
		).insert(ignore_permissions=True)
		report = frappe.get_doc(
			{
				"doctype": "Clinic Report",
				"patient": patient.name,
				"template": template.name,
				"doctor": doctor.name,
				"report_date": today(),
				"body": "Patient report",
			}
		).insert(ignore_permissions=True)

		original_user = frappe.session.user
		try:
			frappe.set_user("Guest")
			with self.assertRaises(frappe.PermissionError):
				delete_appointment(appointment.name)
			with self.assertRaises(frappe.PermissionError):
				delete_report(report.name)
		finally:
			frappe.set_user(original_user)

		self.assertTrue(frappe.db.exists("Clinic Appointment", appointment.name))
		self.assertTrue(frappe.db.exists("Clinic Report", report.name))
		self.assertTrue(frappe.db.exists("Clinic Patient", patient.name))

	def test_delete_requires_patient_delete_permission(self):
		patient = self.make_patient()
		original_user = frappe.session.user
		try:
			frappe.set_user("Guest")
			with self.assertRaises(frappe.PermissionError):
				delete_patient(patient.name)
		finally:
			frappe.set_user(original_user)

		self.assertTrue(frappe.db.exists("Clinic Patient", patient.name))
