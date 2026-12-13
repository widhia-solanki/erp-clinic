import frappe
from frappe import _
from frappe.model.document import Document

from clinic_management.utils import validate_mobile


class ClinicPatient(Document):
	def validate(self):
		self.patient_name = " ".join((self.patient_name or "").split())
		if len(self.patient_name) < 2:
			frappe.throw(_("Enter the patient's full name."))

		self.mobile = validate_mobile(self.mobile)
		existing = frappe.db.get_value("Clinic Patient", {"mobile": self.mobile, "name": ("!=", self.name)})
		if existing:
			frappe.throw(_("A patient with mobile {0} already exists ({1}).").format(self.mobile, existing))

		if self.age is None or not 0 <= int(self.age) <= 120:
			frappe.throw(_("Enter a valid age between 0 and 120."))

		self.email = (self.email or "").strip()
		self.address = (self.address or "").strip()

		if self.payment_status == "Paid":
			if self.payment_mode not in ("Cash", "Online"):
				frappe.throw(_("Choose the mode of payment: Cash or Online."))
		else:
			self.payment_status = "Pending"
			self.payment_mode = ""

		seen = set()
		for row in list(self.services or []):
			if row.service in seen:
				self.remove(row)  # the same service twice is just one service
			seen.add(row.service)

		if self.referred_by and self.has_value_changed("referred_by"):
			if frappe.db.get_value("Referral Doctor", self.referred_by, "status") != "Active":
				frappe.throw(_("Referral doctor {0} is inactive.").format(self.referred_by))
