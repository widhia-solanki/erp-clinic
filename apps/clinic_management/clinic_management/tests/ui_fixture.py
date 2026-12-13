"""Synthetic fixtures for the local browser test. These functions are NOT whitelisted.

Only QA identities created here may be removed by cleanup. Never pass clinical data.
"""
import json
from pathlib import Path

import frappe
from frappe.utils import getdate
from frappe.utils.password import update_password


def setup():
	frappe.set_user("Administrator")
	nonce = frappe.generate_hash(length=10)
	users, doctors = [], []
	for index in (1, 2):
		user = f"qa-builder-{nonce}-{index}@example.invalid"
		frappe.get_doc({"doctype": "User", "email": user, "first_name": f"QA Builder Doctor {index}", "enabled": 1, "send_welcome_email": 0, "roles": [{"role": "Clinic Doctor"}]}).insert()
		update_password(user, "Temporary-QA-account-29!")
		doctor = frappe.get_doc({"doctype": "Doctor", "doctor_name": f"Dr. QA Builder {index}", "user": user, "status": "Active", "qualifications": "MD Radiology", "registration_number": f"QA-{nonce}-{index}", "designation": "Consultant Radiologist"}).insert()
		users.append(user); doctors.append(doctor.name)
	patient = frappe.get_doc({"doctype": "Clinic Patient", "patient_name": "Synthetic QA Builder " + nonce, "mobile": "9" + str(int(nonce, 36) % 10**9).zfill(9), "age": 34, "gender": "Female"}).insert()
	layout = json.loads((Path(__file__).parent / "fixtures" / "a4-layout.json").read_text())
	template = frappe.get_doc({"doctype": "Report Template", "template_name": "QA Builder " + nonce, "body": "# QA ULTRASOUND\n\n## Findings\nSynthetic observations for workflow verification.\n\n## Impression\nSynthetic test conclusion.", "status": "Enabled", "modality": "Ultrasound", "layout_json": json.dumps(layout)}).insert()
	report = frappe.get_doc({"doctype": "Clinic Report", "patient": patient.name, "doctor": doctors[0], "template": template.name, "report_date": getdate(), "examination_name": "Synthetic QA Ultrasound"}).insert()
	frappe.db.commit()
	return {"nonce": nonce, "users": users, "doctors": doctors, "patient": patient.name, "template": template.name, "report": report.name}


def cleanup(fixture):
	from clinic_management.authorization import private_path

	frappe.set_user("Administrator")
	fixture = json.loads(fixture) if isinstance(fixture, str) else fixture
	if not all(user.startswith("qa-builder-" + fixture["nonce"]) and user.endswith("@example.invalid") for user in fixture["users"]):
		raise ValueError("Refusing to clean non-QA identities")
	for name, user in zip(fixture["doctors"], fixture["users"]):
		if frappe.db.get_value("Doctor", name, "user") != user:
			raise ValueError("QA doctor identity changed")
	if not (frappe.db.get_value("Clinic Patient", fixture["patient"], "patient_name") or "").startswith("Synthetic QA Builder " + fixture["nonce"]):
		raise ValueError("Refusing to clean a non-QA patient")
	for record in frappe.get_all("Report Authorization", filters={"doctor": ["in", fixture["doctors"]]}, fields=["pdf_reference", "signature_reference"]):
		private_path("clinic-report-pdfs", record.pdf_reference).unlink(missing_ok=True)
		private_path("clinic-signatures", record.signature_reference).unlink(missing_ok=True)
	for name in fixture["doctors"]:
		doc = frappe.get_doc("Doctor", name)
		for reference in (doc.signature_ref, doc.stamp_ref):
			if reference:
				private_path("clinic-signatures", reference).unlink(missing_ok=True)
	# Test cleanup deliberately bypasses immutable production-document hooks after
	# verifying that every target is a synthetic fixture owned by these QA accounts.
	frappe.db.delete("Report Signing Event", {"doctor": ["in", fixture["doctors"]]})
	frappe.db.delete("Report Authorization", {"doctor": ["in", fixture["doctors"]]})
	frappe.db.delete("Clinic Report", {"doctor": ["in", fixture["doctors"]]})
	for file in frappe.get_all("File", filters={"file_name": "qa-builder-" + fixture["nonce"] + "-logo.png", "attached_to_doctype": "Clinic Settings", "attached_to_name": "Clinic Settings"}, pluck="name"):
		frappe.delete_doc("File", file, force=True)
	for name in fixture["doctors"]:
		frappe.delete_doc("Doctor", name, force=True)
	frappe.delete_doc("Report Template", fixture["template"], force=True)
	frappe.delete_doc("Clinic Patient", fixture["patient"], force=True)
	for user in fixture["users"]:
		frappe.delete_doc("User", user, force=True)
	frappe.db.commit()
	return {"cleaned": fixture["nonce"]}
