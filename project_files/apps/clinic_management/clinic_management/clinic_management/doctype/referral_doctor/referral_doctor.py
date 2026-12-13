import frappe
from frappe import _
from frappe.model.document import Document

from clinic_management.utils import validate_mobile


class ReferralDoctor(Document):
	def validate(self):
		self.doctor_name = " ".join((self.doctor_name or "").split())
		if len(self.doctor_name) < 2:
			frappe.throw(_("Enter the doctor's name."))

		self.mobile = validate_mobile(self.mobile)
		existing = frappe.db.get_value("Referral Doctor", {"mobile": self.mobile, "name": ("!=", self.name)})
		if existing:
			frappe.throw(_("A referral doctor with mobile {0} already exists ({1}).").format(self.mobile, existing))

		if not 0 <= (self.referral_percent or 0) <= 100:
			frappe.throw(_("Referral fee must be between 0 and 100 percent."))

		if self.age and not 18 <= int(self.age) <= 100:
			frappe.throw(_("Enter an age between 18 and 100, or leave it empty."))
