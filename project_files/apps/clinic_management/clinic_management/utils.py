"""Shared helpers: roles, mobile numbers and report template rendering."""

import re

import frappe
from frappe import _
from frappe.utils import formatdate

OWNER = "Clinic Owner"
DOCTOR = "Clinic Doctor"
RECEPTION = "Clinic Reception"
CLINIC_ROLES = (OWNER, DOCTOR, RECEPTION)

# Roles that may see centre-wide analytics (docs/PLAN.md section 4; Reception is open question Q9).
ANALYTICS_ROLES = (OWNER, DOCTOR, "System Manager")

MOBILE_PATTERN = re.compile(r"^[6-9]\d{9}$")


def normalize_mobile(value: str | None) -> str:
	"""Return a 10 digit Indian mobile number. Spaces, dashes and a +91 / 91 / 0 prefix are removed."""
	digits = re.sub(r"\D", "", value or "")
	if len(digits) == 12 and digits.startswith("91"):
		digits = digits[2:]
	elif len(digits) == 11 and digits.startswith("0"):
		digits = digits[1:]
	return digits


def validate_mobile(value: str | None, label: str = "Mobile") -> str:
	mobile = normalize_mobile(value)
	if not MOBILE_PATTERN.match(mobile):
		frappe.throw(_("{0}: enter a valid 10 digit Indian mobile number.").format(_(label)))
	return mobile


# ---------- report templates ----------

# The variables a Report Template body may use, written as {{ name }}.
TEMPLATE_VARIABLES = (
	("patient_name", "Patient name"),
	("patient_id", "Patient ID"),
	("age", "Age"),
	("gender", "Gender"),
	("mobile", "Mobile"),
	("blood_group", "Blood group"),
	("address", "Address"),
	("doctor", "Doctor"),
	("date", "Report date"),
	("clinic", "Clinic name"),
	("report_date", "Report date"),
	("report_time", "Examination time"),
	("referring_doctor", "Referring doctor"),
	("examination_name", "Examination name"),
	("accession_number", "Accession number"),
	("report_number", "Report number"),
	("doctor_name", "Doctor name"),
	("doctor_registration", "Doctor registration number"),
	("doctor_qualifications", "Doctor qualifications"),
	("doctor_designation", "Doctor designation"),
	("clinic_name", "Clinic name"),
	("clinic_address", "Clinic address"),
	("clinic_phone", "Clinic phone"),
	("clinic_email", "Clinic email"),
	("page_number", "Page number"),
	("total_pages", "Total pages"),
	("verification_url", "Verification URL"),
)
VARIABLE_KEYS = frozenset(key for key, _label in TEMPLATE_VARIABLES)
VAR_PATTERN = re.compile(r"\{\{\s*([A-Za-z_]\w*)\s*\}\}")


def unknown_variables(body: str | None) -> list[str]:
	found = dict.fromkeys(m.group(1) for m in VAR_PATTERN.finditer(body or ""))
	return [key for key in found if key not in VARIABLE_KEYS]


def render_template(body: str | None, values: dict) -> str:
	"""Fill {{ variables }}. This is plain text substitution, not Jinja, so a template
	can never run code. Missing values and unknown names become empty text."""

	def replace(match):
		key = match.group(1)
		return str(values.get(key, "") if values.get(key) is not None else "")

	return VAR_PATTERN.sub(replace, body or "")


def report_values(patient: str | None, doctor: str | None, report_date=None) -> dict:
	"""Values for the template variables. Callers must check permissions first."""
	p = (
		frappe.db.get_value(
			"Clinic Patient",
			patient,
			["name", "patient_name", "age", "gender", "mobile", "blood_group", "address"],
			as_dict=True,
		)
		if patient
		else None
	) or frappe._dict()
	d = (frappe.db.get_value("Doctor", doctor, ["doctor_name", "qualifications", "registration_number", "designation"], as_dict=True) if doctor else None) or frappe._dict()
	s = frappe.get_cached_doc("Clinic Settings")
	values = {key: "" for key, _label in TEMPLATE_VARIABLES}
	values.update({
		"patient_name": p.patient_name or "",
		"patient_id": p.name or "",
		"age": "" if p.age is None else str(p.age),
		"gender": p.gender or "",
		"mobile": p.mobile or "",
		"blood_group": p.blood_group or "",
		"address": p.address or "",
		"doctor": d.doctor_name or "",
		"doctor_name": d.doctor_name or "",
		"doctor_qualifications": d.qualifications or "",
		"doctor_registration": d.registration_number or "",
		"doctor_designation": d.designation or "",
		"date": formatdate(report_date, "dd MMM yyyy") if report_date else "",
		"report_date": formatdate(report_date, "dd MMM yyyy") if report_date else "",
		"clinic": s.clinic_name or "",
		"clinic_name": s.clinic_name or "",
		"clinic_address": s.clinic_address or "",
		"clinic_phone": s.clinic_phone or "",
		"clinic_email": s.clinic_email or "",
		"referring_doctor": (frappe.db.get_value("Clinic Patient", patient, "referred_by_name") if patient else "") or "",
	})
	return values


def doctor_for_user(user: str | None = None) -> str | None:
	"""The Doctor record linked to a user login, if any."""
	return frappe.db.get_value("Doctor", {"user": user or frappe.session.user}, "name")
