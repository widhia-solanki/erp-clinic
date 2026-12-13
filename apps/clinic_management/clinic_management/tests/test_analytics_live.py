"""Read-only integration checks against the installed clinic site."""
import unittest
from unittest.mock import patch
import frappe
from frappe.utils import today, add_days

from clinic_management.analytics import summary


class TestLiveAnalytics(unittest.TestCase):
	def setUp(self):
		self.original_user = frappe.session.user
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.set_user(self.original_user)

	def test_totals_match_database(self):
		data = summary(today(), today())
		rows = {r["doctype"]: r for r in data["records"]}
		self.assertEqual(len(rows), 9)
		for doctype, row in rows.items():
			if doctype != "Clinic Settings":
				self.assertEqual(row["total"], frappe.db.count(doctype), doctype)
		self.assertEqual(data["appointments"]["total"], sum(data["appointments"]["by_status"].values()))
		self.assertAlmostEqual(data["revenue"]["billed"], data["revenue"]["collected"] + data["revenue"]["pending"], places=2)

	def test_guest_cannot_read_analytics(self):
		frappe.set_user("Guest")
		# only_for deliberately bypasses role checks in Frappe's test mode.
		with patch.dict(frappe.local.flags, {"in_test": False}), self.assertRaises(frappe.PermissionError):
			summary()

	def test_registrations_count_without_appointments(self):
		# Registrations must come from Patient.creation, independently of visits.
		for days in (7, 30, 90):
			start = add_days(today(), 1 - days)
			data = summary(start, today())
			expected = frappe.db.sql("select count(*) from `tabClinic Patient` where creation >= %s and creation < %s", (start, add_days(today(), 1)))[0][0]
			self.assertEqual(data["patients"]["total"], frappe.db.count("Clinic Patient"))
			self.assertEqual(data["patients"]["registered_in_range"], expected)
			self.assertEqual(sum(r["registrations"] for r in data["daily"]), expected)
			self.assertEqual(len(data["daily"]), days)
			for row in data["daily"]:
				count = frappe.db.sql("select count(*) from `tabClinic Patient` where creation >= %s and creation < %s", (row["date"], add_days(row["date"], 1)))[0][0]
				self.assertEqual(row["registrations"], count)

	def test_invalid_periods_rejected(self):
		with self.assertRaises(frappe.ValidationError):
			summary("2026-11-15", "2026-11-01")
		with self.assertRaises(frappe.ValidationError):
			summary("2024-01-01", "2026-11-15")
