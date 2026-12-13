from frappe.model.document import Document


class ReportAuthorization(Document):
	def as_dict(self, *args, **kwargs):
		data = super().as_dict(*args, **kwargs)
		for key in ("payload_json", "signature_reference", "pdf_reference"):
			data.pop(key, None)
		return data
