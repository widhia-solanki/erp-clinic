import re

import frappe
from frappe.model.document import Document


MOBILE_PATTERN = re.compile(r"^[6-9][0-9]{9}$")


class DiagnosticPatient(Document):
	def validate(self):
		if self.mobile and not MOBILE_PATTERN.match(self.mobile):
			frappe.throw("Enter a valid 10 digit Indian mobile number.")

		if self.aadhaar_last_4_digits and not re.match(r"^[0-9]{4}$", self.aadhaar_last_4_digits):
			frappe.throw("Store only the last 4 Aadhaar digits.")

