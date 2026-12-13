import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, get_time
from clinic_management.report_layout import track_layout_version, validate_layout


class ClinicSettings(Document):
	def validate(self):
		validate_layout(self.get("report_layout"))
		self.clinic_name = " ".join((self.clinic_name or "").split())
		if not self.clinic_name:
			frappe.throw(_("Enter the clinic name."))
		if not 5 <= cint(self.slot_minutes) <= 240:
			frappe.throw(_("Slot length must be between 5 and 240 minutes."))
		if get_time(self.closing_time) <= get_time(self.opening_time):
			frappe.throw(_("Closing time must be after opening time."))
		if bool(self.break_start) != bool(self.break_end):
			frappe.throw(_("Set both break start and break end, or neither."))
		if self.break_start and get_time(self.break_end) <= get_time(self.break_start):
			frappe.throw(_("Break end must be after break start."))

	def before_save(self):
		track_layout_version(self, "report_layout")
