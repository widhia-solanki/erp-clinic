import frappe
from frappe import _
from frappe.model.document import Document

from clinic_management.utils import DOCTOR, validate_mobile
from clinic_management.authorization import PROTECTED_DOCTOR, guard_doctor


class Doctor(Document):
	def as_dict(self, *args, **kwargs):
		data = super().as_dict(*args, **kwargs)
		for key in PROTECTED_DOCTOR:
			data.pop(key, None)
		return data

	def before_validate(self):
		guard_doctor(self)

	def before_save(self):
		previous = self.get_doc_before_save()
		if any(self.get(key) != (previous.get(key) if previous else None) for key in PROTECTED_DOCTOR):
			# The explicit signing audit replaces generic diffs of secret credentials.
			self.flags.ignore_version = True

	def validate(self):
		self.doctor_name = " ".join((self.doctor_name or "").split())
		if len(self.doctor_name) < 2:
			frappe.throw(_("Enter the doctor's name."))
		if self.mobile:
			self.mobile = validate_mobile(self.mobile)
		if self.user in ("Administrator", "Guest"):
			frappe.throw(_("Link the doctor's own login, not {0}.").format(self.user))

	def on_update(self):
		# A linked login needs the Clinic Doctor role to write reports.
		if self.user and DOCTOR not in frappe.get_roles(self.user):
			user = frappe.get_doc("User", self.user)
			# The Owner has no rights on User; only this one low-privilege role is added.
			user.flags.ignore_permissions = True
			user.add_roles(DOCTOR)
			frappe.msgprint(_("Added the {0} role to {1}.").format(DOCTOR, self.user), alert=True)
