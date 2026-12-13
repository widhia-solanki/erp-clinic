"""Optional sample data for trying the system. Never run this on a live clinic site.

bench --site clinic.localhost execute clinic_management.demo.create --kwargs "{'password': 'change-me'}"

Creates one login per role (owner@clinic.local, doctor@clinic.local, reception@clinic.local),
three doctors, sample services and referral doctors, a few patients and appointments.
Running it again does not duplicate anything.
"""

import frappe
from frappe.utils import add_days, today
from frappe.utils.password import update_password

from clinic_management.utils import DOCTOR, OWNER, RECEPTION

USERS = (
	("owner@clinic.local", "Clinic", "Owner", OWNER),
	("doctor@clinic.local", "Meera", "Shah", DOCTOR),
	("reception@clinic.local", "Front", "Desk", RECEPTION),
)
DOCTORS = (("Dr. Meera Shah", "General Medicine", "doctor@clinic.local"), ("Dr. Arjun Rao", "Radiology", None), ("Dr. Kavya Nair", "Paediatrics", None))
SERVICES = (("X-Ray", 500, "Plain radiograph, per view"), ("MRI", 6000, "Per region"), ("CT Scan", 3500, "Per region"), ("Sonography", 1000, "Ultrasound scan, per region"))
REFERRALS = (("Dr. Rakesh Verma", "9100000001", "Orthopaedics"), ("Dr. Sunita Kapoor", "9100000002", "General Medicine"))
PATIENTS = (("Aarav Mehta", "9000010001", 34, "Male"), ("Diya Sharma", "9000010002", 28, "Female"), ("Rohan Iyer", "9000010003", 61, "Male"), ("Ananya Reddy", "9000010004", 45, "Female"))


def create(password: str):
	if not password or len(password) < 8:
		frappe.throw("Give a demo password of at least 8 characters.")
	frappe.only_for("System Manager")

	settings = frappe.get_single("Clinic Settings")
	if settings.clinic_name in (None, "", "My Clinic"):
		settings.clinic_name = "City Care Clinic"
		settings.save()

	for email, first, last, role in USERS:
		if not frappe.db.exists("User", email):
			user = frappe.get_doc(
				{"doctype": "User", "email": email, "first_name": first, "last_name": last, "send_welcome_email": 0}
			).insert()
			user.add_roles(role)
			update_password(email, password)

	for name, specialty, user in DOCTORS:
		if not frappe.db.exists("Doctor", {"doctor_name": name}):
			frappe.get_doc({"doctype": "Doctor", "doctor_name": name, "specialty": specialty, "user": user}).insert()

	for name, cost, description in SERVICES:
		if not frappe.db.exists("Clinic Service", name):
			frappe.get_doc({"doctype": "Clinic Service", "service_name": name, "cost": cost, "description": description}).insert()

	for name, mobile, specialty in REFERRALS:
		if not frappe.db.exists("Referral Doctor", {"mobile": mobile}):
			frappe.get_doc({"doctype": "Referral Doctor", "doctor_name": name, "mobile": mobile, "specialty": specialty}).insert()

	patients = []
	for name, mobile, age, gender in PATIENTS:
		existing = frappe.db.get_value("Clinic Patient", {"mobile": mobile})
		patients.append(
			existing
			or frappe.get_doc({"doctype": "Clinic Patient", "patient_name": name, "mobile": mobile, "age": age, "gender": gender}).insert().name
		)

	if not frappe.db.count("Clinic Appointment"):
		doctors = frappe.get_all("Doctor", pluck="name", order_by="name")
		for i, patient in enumerate(patients):
			for offset, status in ((-7, "Completed"), (0, "Confirmed"), (3, "Scheduled")):
				frappe.get_doc(
					{
						"doctype": "Clinic Appointment",
						"patient": patient,
						"doctor": doctors[i % len(doctors)],
						"appointment_date": add_days(today(), offset),
						"appointment_time": f"{10 + i}:00:00",
						"status": status,
						"reason": "General check-up",
					}
				).insert()

	frappe.db.commit()
	return "Demo data ready"
