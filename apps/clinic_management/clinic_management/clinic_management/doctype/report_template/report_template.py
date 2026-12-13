import frappe
from frappe import _
from frappe.model.document import Document

from clinic_management.utils import unknown_variables
from clinic_management.report_layout import MODALITIES, track_layout_version, validate_layout


class ReportTemplate(Document):
	def validate(self):
		self.template_name = " ".join((self.template_name or "").split())
		if len(self.template_name) < 2:
			frappe.throw(_("Enter the template name."))
		if not (self.body or "").strip():
			frappe.throw(_("Write the template body."))
		unknown = unknown_variables(self.body)
		if unknown:
			frappe.throw(
				_("Unknown variable(s): {0}").format(", ".join("{{ " + key + " }}" for key in unknown)),
				title=_("Check the template"),
			)
		validate_layout(self.layout_json)
		if self.modality and self.modality not in MODALITIES:
			frappe.throw(_("Choose a supported imaging modality."))
		if self.is_default and (not self.modality or self.status != "Enabled"):
			frappe.throw(_("A default template must be enabled and have an imaging modality."))

	def before_save(self):
		track_layout_version(self)

	def on_update(self):
		if self.is_default:
			# Serialize default changes within a modality in this transaction.
			frappe.db.sql("select name from `tabReport Template` where modality=%s for update", self.modality)
			frappe.db.sql("update `tabReport Template` set is_default=0 where modality=%s and name!=%s", (self.modality, self.name))
