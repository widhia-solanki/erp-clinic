"""Run with bench --site <site> run-tests --app clinic_management.

All identities and medical text in these tests are synthetic fixtures.
"""

import hashlib
import json
from io import BytesIO
from pathlib import Path

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils.password import update_password
from PIL import Image, ImageDraw

from clinic_management import authorization as auth
from clinic_management.report_layout import restore, validate_layout, versions


class TestReportAuthorization(FrappeTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.layout = json.loads((Path(__file__).parent / "fixtures" / "a4-layout.json").read_text())
		self.users = []
		self.doctors = []
		for index in (1, 2):
			user = f"qa-sign-{index}-{frappe.generate_hash(length=6)}@example.invalid"
			frappe.get_doc({"doctype": "User", "email": user, "first_name": f"QA Doctor {index}", "enabled": 1, "send_welcome_email": 0, "roles": [{"role": "Clinic Doctor"}]}).insert(ignore_permissions=True)
			update_password(user, "QA-account-password-29!")
			doctor = frappe.get_doc({"doctype": "Doctor", "doctor_name": f"Dr. QA {index}", "status": "Active", "user": user, "qualifications": "MD (Radiology)", "registration_number": f"QA-{index}", "designation": "Radiologist"}).insert(ignore_permissions=True)
			image = Image.new("RGBA", (600, 180), (255, 255, 255, 0)); draw = ImageDraw.Draw(image); draw.line([(30, 110), (100, 30), (140, 120), (220, 70), (350, 100), (540, 60)], fill=(20, 40, 100, 255), width=4)
			data = BytesIO(); image.save(data, "PNG")
			with auth.authorization_mutation():
				doctor.signature_ref = auth.store_private("clinic-signatures", data.getvalue(), "png")
				doctor.signing_pin_hash = auth.hash_pin("5284"); doctor.signature_active = 1; doctor.save(ignore_permissions=True)
			self.users.append(user); self.doctors.append(doctor)
		self.template = frappe.get_doc({"doctype": "Report Template", "template_name": "QA Imaging " + frappe.generate_hash(length=8), "body": "# {{ examination_name }}\n\n## Findings\nSynthetic test observations.\n\n## Impression\nSynthetic test conclusion.", "status": "Enabled", "modality": "MRI", "layout_json": json.dumps(self.layout)}).insert(ignore_permissions=True)
		self.patient = frappe.get_doc({"doctype": "Clinic Patient", "patient_name": "Synthetic QA Patient", "mobile": "9" + str(int(frappe.generate_hash(length=8), 36) % 10**9).zfill(9), "age": 34, "gender": "Female"}).insert(ignore_permissions=True)
		self.reports = [frappe.get_doc({"doctype": "Clinic Report", "patient": self.patient.name, "doctor": doctor.name, "template": self.template.name, "report_date": "2026-11-17", "body": "# MRI TEST\n\n## Findings\nSynthetic QA observations.\n\n## Impression\nSynthetic QA conclusion."}).insert(ignore_permissions=True) for doctor in self.doctors]

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_pin_hash_is_salted_and_verifies(self):
		first, second = auth.hash_pin("5284"), auth.hash_pin("5284")
		self.assertNotEqual(first, second)
		self.assertTrue(auth.verify_pin("5284", first))
		self.assertFalse(auth.verify_pin("1111", first))
		self.assertFalse(auth.verify_pin("5284x", first))
		for key in auth.PROTECTED_DOCTOR:
			self.assertNotIn(key, self.doctors[0].as_dict())
		for version in frappe.get_all("Version", filters={"ref_doctype": "Doctor", "docname": self.doctors[0].name}, pluck="data"):
			self.assertNotIn("signing_pin_hash", version)
			self.assertNotIn("signature_ref", version)

	def test_wrong_doctor_and_lockout_are_audited(self):
		frappe.set_user(self.users[0])
		other = self.reports[1]
		self.assertFalse(auth.sign_report(other.name, "5284", str(other.modified))["ok"])
		report = self.reports[0]
		for _ in range(5):
			self.assertFalse(auth.sign_report(report.name, "0000", str(report.modified))["ok"])
		self.assertFalse(auth.sign_report(report.name, "5284", str(report.modified))["ok"])
		self.assertTrue(frappe.db.get_value("Doctor", self.doctors[0].name, "pin_locked_until"))
		self.assertEqual(frappe.db.count("Report Signing Event", {"report": report.name, "outcome": ["in", ["Failed", "Locked"]]}), 6)
		self.assertEqual(frappe.db.get_value("Clinic Report", report.name, "authorization_status"), "Draft")

	def test_reset_requires_account_identity_and_deactivates(self):
		frappe.set_user(self.users[0])
		self.assertFalse(auth.set_signing_pin("incorrect account password", "6438")["ok"])
		result = auth.set_signing_pin("QA-account-password-29!", "6438")
		self.assertTrue(result["ok"])
		self.assertFalse(result["profile"]["active"])
		self.assertTrue(auth.set_signature_active(1, "6438")["ok"])
		self.assertNotIn("signing_pin_hash", auth.my_signing_profile())

	def test_client_cannot_forge_signing_fields_or_change_credentials(self):
		report = self.reports[0]
		report.authorization_status = "Authorized"
		with self.assertRaises(frappe.PermissionError):
			report.save(ignore_permissions=True)
		doctor = self.doctors[0]
		doctor.signature_active = 0
		with self.assertRaises(frappe.PermissionError):
			doctor.save(ignore_permissions=True)

	def test_invalid_report_is_rejected_without_exposing_pin(self):
		frappe.set_user(self.users[0])
		result = auth.sign_report("QA-does-not-exist", "5284", "invalid-review")
		self.assertFalse(result["ok"])
		self.assertNotIn("5284", json.dumps(result))

	def test_authorized_pdf_is_immutable_and_amendment_needs_fresh_signing(self):
		frappe.set_user(self.users[0]); report = self.reports[0]
		stale = auth.sign_report(report.name, "5284", "stale-version")
		self.assertFalse(stale["ok"])
		result = auth.sign_report(report.name, "5284", str(report.modified))
		self.assertTrue(result["ok"], result)
		report.reload(); self.assertEqual(report.authorization_status, "Authorized")
		pdf = auth.authorized_pdf(report)
		self.assertTrue(pdf.startswith(b"%PDF-"))
		from pypdf import PdfReader
		for page in PdfReader(BytesIO(pdf)).pages:
			self.assertAlmostEqual(float(page.mediabox.width) * 25.4 / 72, 210, places=4)
			self.assertAlmostEqual(float(page.mediabox.height) * 25.4 / 72, 297, places=4)
		self.assertEqual(auth.verify_report(result["verification_id"])["sha256"], hashlib.sha256(pdf).hexdigest())
		report.body = "Modified after authorization"
		with self.assertRaises(frappe.PermissionError):
			report.save()
		report.reload()
		amendment = frappe.get_doc("Clinic Report", auth.amend_report(report.name, "QA correction to observations")["report"])
		self.assertEqual(amendment.report_version, 2)
		self.assertEqual(amendment.authorization_status, "Draft")
		self.assertFalse(amendment.authorization_record)
		self.assertEqual(auth.authorized_pdf(frappe.get_doc("Clinic Report", report.name)), pdf)
		with self.assertRaises(frappe.ValidationError):
			frappe.delete_doc("Clinic Report", report.name, ignore_permissions=True)

	def test_draft_uses_latest_template_layout_when_printed_and_signed(self):
		from clinic_management.report_pdf import payload_for_report
		frappe.set_user(self.users[0]); report = self.reports[0]
		updated = json.loads(json.dumps(self.layout))
		updated["header"][0]["text"] = "Latest QA letterhead"
		self.template.layout_json = json.dumps(updated)
		self.template.save()
		self.assertEqual(payload_for_report(report.name)["layout"]["header"][0]["text"], "Latest QA letterhead")
		result = auth.sign_report(report.name, "5284", str(report.modified))
		self.assertTrue(result["ok"], result)
		report.reload()
		self.assertEqual(json.loads(report.layout_snapshot)["header"][0]["text"], "Latest QA letterhead")

	def test_rich_text_report_pdf_keeps_formatted_content(self):
		from clinic_management.report_pdf import generate_pdf, payload_for_report
		from pypdf import PdfReader
		frappe.set_user(self.users[0])
		payload = payload_for_report(self.reports[0].name)
		payload["body"] = "<h1>QA formatted report</h1><p><strong>Bold finding</strong> and <em>italic note</em>.</p><ul><li>First observation</li></ul>"
		text = " ".join(page.extract_text() for page in PdfReader(BytesIO(generate_pdf(payload))).pages)
		self.assertIn("Bold finding", text.replace("ﬁ", "fi"))
		self.assertIn("First observation", text)

	def test_layout_bounds_and_server_owned_history(self):
		validate_layout(self.layout)
		bad = json.loads(json.dumps(self.layout)); bad["header"][0]["x"] = 200
		with self.assertRaises(frappe.ValidationError):
			validate_layout(bad)
		original = self.template.body; self.template.body += "\nAdditional test text"; self.template.save()
		previous = versions("Report Template", self.template.name)
		self.assertTrue(previous)
		restored = restore("Report Template", self.template.name, previous[-1]["revision"])
		self.assertEqual(restored["body"], original)
