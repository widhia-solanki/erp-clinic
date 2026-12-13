import frappe
from frappe import _
from frappe.model.document import Document

from clinic_management.utils import DOCTOR, OWNER, doctor_for_user, render_template, report_values
from clinic_management.report_layout import validate_layout
from frappe.utils import nowtime
from clinic_management.authorization import guard_report


class ClinicReport(Document):
	def before_print(self, print_settings=None):
		frappe.throw(_("Use the clinic A4 preview or PDF download action. This preserves draft markings and authorized signatures."))

	def before_validate(self):
		guard_report(self)
		if not self.doctor:
			self.doctor = doctor_for_user()
		if not self.report_time:
			self.report_time = nowtime()

	def validate(self):
		self.check_signing_doctor()
		previous = self.get_doc_before_save()
		if previous and previous.authorization_status == "Authorized":
			self.patient_name = previous.patient_name
			self.doctor_name = previous.doctor_name
			return

		self.patient_name = frappe.db.get_value("Clinic Patient", self.patient, "patient_name")
		if not self.patient_name:
			frappe.throw(_("Patient {0} does not exist.").format(self.patient))
		self.doctor_name = frappe.db.get_value("Doctor", self.doctor, "doctor_name")

		template = frappe.db.get_value("Report Template", self.template, ["body", "status", "layout_json", "template_name"], as_dict=True)
		if not template:
			frappe.throw(_("Template {0} does not exist.").format(self.template))
		if template.status != "Enabled" and (self.is_new() or self.has_value_changed("template")):
			frappe.throw(_("Template {0} is disabled.").format(self.template))

		if (self.is_new() and not self.revised_from) or (not self.is_new() and self.has_value_changed("template")):
			self.layout_snapshot = template.layout_json or frappe.db.get_single_value("Clinic Settings", "report_layout") or ""
		validate_layout(self.layout_snapshot)
		if not self.examination_name:
			self.examination_name = template.template_name
		values = report_values(self.patient, self.doctor, self.report_date)
		values.update({"examination_name": self.examination_name, "report_time": str(self.report_time)[:5], "referring_doctor": self.referring_doctor or values.get("referring_doctor", ""), "accession_number": self.accession_number or "", "report_number": self.name or ""})
		self.body = render_template(self.body or template.body, values)
		self.body = (self.body or "").strip()
		if not self.body:
			frappe.throw(_("The report is empty."))

	def check_signing_doctor(self):
		"""A doctor writes reports under their own name. The Owner may pick any doctor."""
		if not self.doctor:
			frappe.throw(
				_("Choose the doctor. Your login is not linked to a Doctor record yet; ask the clinic owner.")
			)
		roles = frappe.get_roles()
		if DOCTOR in roles and OWNER not in roles and "System Manager" not in roles:
			own = doctor_for_user()
			if self.doctor != own:
				frappe.throw(_("You can only write reports under your own name."), frappe.PermissionError)
