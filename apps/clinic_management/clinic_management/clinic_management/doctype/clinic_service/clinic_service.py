import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class ClinicService(Document):
	def validate(self):
		self.service_name = " ".join((self.service_name or "").split())
		if len(self.service_name) < 2:
			frappe.throw(_("Enter the service name."))
		if flt(self.gst_percent) < 0 or flt(self.gst_percent) > 100:
			frappe.throw(_("GST / tax must be between 0 and 100 percent."))
		if flt(self.cost) < 0 or flt(self.cost) > 10_000_000:
			frappe.throw(_("Enter a cost between ₹0 and ₹1,00,00,000."))
