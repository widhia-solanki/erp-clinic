import re

import frappe
from frappe.model.document import Document


GSTIN_PATTERN = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
PIN_PATTERN = re.compile(r"^[1-9][0-9]{5}$")


class DiagnosticCentre(Document):
	def validate(self):
		if self.gstin and not GSTIN_PATTERN.match(self.gstin):
			frappe.throw("Enter a valid Indian GSTIN for the diagnostic centre.")

		if self.pin_code and not PIN_PATTERN.match(self.pin_code):
			frappe.throw("Enter a valid 6 digit Indian PIN code.")

		if self.parent_centre and self.parent_centre == self.name:
			frappe.throw("Parent Centre cannot be the same as this centre.")

		if self.reporting_hub and self.reporting_hub == self.name:
			frappe.throw("Reporting Hub cannot be the same as this centre.")

		for row in self.get("operating_hours", []):
			if not row.closed and not row.emergency_24x7 and (not row.opens_at or not row.closes_at):
				frappe.throw(f"Opening and closing time are required for {row.day_of_week}.")

			if row.opens_at and row.closes_at and row.opens_at >= row.closes_at:
				frappe.throw(f"Closing time must be after opening time for {row.day_of_week}.")
