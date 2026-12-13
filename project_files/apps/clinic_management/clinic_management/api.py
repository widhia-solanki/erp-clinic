"""Clinic API for the front end. Call as /api/method/clinic_management.api.<name>.

Plain create / read / update / delete goes through Frappe's REST API (/api/resource/<DocType>),
which applies the same role permissions and validation. These endpoints cover the rest.
"""

import datetime

import frappe
from frappe import _
from frappe.utils import cint, get_time, getdate, now_datetime

from clinic_management.utils import (
	CLINIC_ROLES,
	DOCTOR,
	OWNER,
	RECEPTION,
	TEMPLATE_VARIABLES,
	doctor_for_user,
	normalize_mobile,
	render_template,
	report_values,
)

# Screens per role, matching docs/PLAN.md section 4 and the preview app.
ROLE_PAGES = {
	OWNER: ["dashboard", "patients", "appointments", "reports", "services", "referrals", "templates", "settings"],
	DOCTOR: ["dashboard", "patients", "appointments", "reports", "settings"],
	RECEPTION: ["patients", "appointments"],
}


def print_settings():
	"""Clinic details printed in the header and footer of reports."""
	s = frappe.get_cached_doc("Clinic Settings")
	return {
		"name": s.clinic_name or "",
		"phone": s.clinic_phone or "",
		"email": s.clinic_email or "",
		"address": s.clinic_address or "",
		"logo": s.logo or "",
		"header": s.report_header or "",
		"footer": s.report_footer or "",
		"layout": s.get("report_layout") or "",
	}


@frappe.whitelist(methods=["GET"])
def me():
	"""Who is logged in, their clinic roles, the screens they may open and what they may change."""
	roles = set(frappe.get_roles())
	if "System Manager" in roles:
		roles.add(OWNER)
	pages = []
	for role in CLINIC_ROLES:
		if role in roles:
			pages += [p for p in ROLE_PAGES[role] if p not in pages]

	def can(doctype, ptype):
		return bool(frappe.has_permission(doctype, ptype))

	return {
		"user": frappe.session.user,
		"full_name": frappe.utils.get_fullname(frappe.session.user),
		"roles": [r for r in CLINIC_ROLES if r in roles],
		"doctor": doctor_for_user(),
		"clinic_name": frappe.db.get_single_value("Clinic Settings", "clinic_name"),
		"print": print_settings(),
		"pages": pages,
		"can": {
			"edit_patients": can("Clinic Patient", "write"),
			"delete_patients": can("Clinic Patient", "delete"),
			"edit_appointments": can("Clinic Appointment", "write"),
			"delete_appointments": can("Clinic Appointment", "delete"),
			"write_reports": can("Clinic Report", "create"),
			"delete_reports": can("Clinic Report", "delete"),
			"edit_templates": can("Report Template", "write"),
			"edit_services": can("Clinic Service", "write"),
			"edit_referrals": can("Referral Doctor", "write"),
			"edit_settings": can("Clinic Settings", "write"),
		},
	}


@frappe.whitelist(methods=["GET"])
def search_patients(query: str = "", limit: int = 20):
	"""Quick search by mobile (digits) or by name."""
	query = (query or "").strip()
	limit = min(max(cint(limit) or 20, 1), 100)
	fields = ["name", "patient_name", "mobile", "age", "gender"]
	if not query:
		return frappe.get_list("Clinic Patient", fields=fields, order_by="modified desc", limit=limit)
	digits = normalize_mobile(query)
	if digits and digits == "".join(query.split()).lstrip("+"):
		filters = {"mobile": ("like", f"{digits}%")}
		return frappe.get_list("Clinic Patient", filters=filters, fields=fields, order_by="mobile", limit=limit)
	return frappe.get_list(
		"Clinic Patient",
		or_filters={"patient_name": ("like", f"%{query}%"), "name": ("like", f"%{query}%")},
		fields=fields,
		order_by="patient_name",
		limit=limit,
	)


@frappe.whitelist(methods=["GET"])
def patient_history(patient: str):
	"""A patient's appointments, and their reports if the user may see reports."""
	frappe.get_doc("Clinic Patient", patient).check_permission("read")
	appointments = frappe.get_list(
		"Clinic Appointment",
		filters={"patient": patient},
		fields=["name", "appointment_date", "appointment_time", "doctor", "doctor_name", "reason", "status"],
		order_by="appointment_date desc, appointment_time desc",
		limit=500,
	)
	reports = None  # None tells the front end the user may not see reports at all
	if frappe.has_permission("Clinic Report", "read"):
		reports = frappe.get_list(
			"Clinic Report",
			filters={"patient": patient},
			fields=["name", "report_date", "template", "doctor", "doctor_name", "modified"],
			order_by="report_date desc, creation desc",
			limit=500,
		)
	return {"appointments": appointments, "reports": reports}


@frappe.whitelist(methods=["POST"])
def delete_patient(patient: str):
	"""Delete a patient only after their appointments and reports have been deleted individually."""
	doc = frappe.get_doc("Clinic Patient", patient)
	doc.check_permission("delete")
	appointments = frappe.get_all("Clinic Appointment", filters={"patient": patient}, pluck="name")
	reports = frappe.get_all("Clinic Report", filters={"patient": patient}, pluck="name")
	if appointments or reports:
		appointment_label = ", ".join(appointments) or _("none")
		report_label = ", ".join(reports) or _("none")
		frappe.throw(
			_("Delete this patient's {0} appointment(s) ({1}) and {2} report(s) ({3}) individually before deleting the patient.").format(
				len(appointments), appointment_label, len(reports), report_label
			)
		)
	frappe.delete_doc("Clinic Patient", patient)
	if frappe.db.exists("Clinic Patient", patient):
		frappe.throw(_("The patient was not deleted. Please try again."), title=_("Delete failed"))
	return {"deleted": patient}


def _delete_individual(doctype: str, name: str):
	"""Delete one record using its DocType permission and return only after it is gone."""
	doc = frappe.get_doc(doctype, name)
	doc.check_permission("delete")
	frappe.delete_doc(doctype, name)
	if frappe.db.exists(doctype, name):
		frappe.throw(_("The record was not deleted. Please try again."), title=_("Delete failed"))
	return {"deleted": name}


@frappe.whitelist(methods=["POST"])
def delete_appointment(appointment: str):
	"""Permanently delete one appointment, without changing its patient or other records."""
	return _delete_individual("Clinic Appointment", appointment)


@frappe.whitelist(methods=["POST"])
def delete_report(report: str):
	"""Permanently delete one report, without changing its patient or other records."""
	return _delete_individual("Clinic Report", report)


@frappe.whitelist(methods=["GET"])
def available_slots(doctor: str, date: str):
	"""The day's time slots for a doctor, from Clinic Settings, marked free or taken."""
	if not frappe.has_permission("Clinic Appointment", "read"):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	date = getdate(date)
	s = frappe.get_cached_doc("Clinic Settings")
	step = datetime.timedelta(minutes=cint(s.slot_minutes) or 30)
	start = datetime.datetime.combine(date, get_time(s.opening_time))
	close = datetime.datetime.combine(date, get_time(s.closing_time))
	break_start = datetime.datetime.combine(date, get_time(s.break_start)) if s.break_start else None
	break_end = datetime.datetime.combine(date, get_time(s.break_end)) if s.break_end else None

	taken = {
		get_time(t).strftime("%H:%M")
		for t in frappe.get_all(
			"Clinic Appointment",
			filters={"doctor": doctor, "appointment_date": date, "status": ("!=", "Cancelled")},
			pluck="appointment_time",
		)
	}
	now = now_datetime()
	slots = []
	t = start
	while t + step <= close:
		in_break = break_start and break_end and t < break_end and t + step > break_start
		if not in_break:
			key = t.strftime("%H:%M")
			reason = "booked" if key in taken else "past" if t < now else None
			slots.append({"time": key, "available": reason is None, "reason": reason})
		t += step
	return slots


@frappe.whitelist(methods=["POST"])
def set_appointment_status(appointment: str, status: str):
	"""Confirm, complete, cancel or mark no-show. Needs write permission on the appointment."""
	allowed = frappe.get_meta("Clinic Appointment").get_field("status").options.split("\n")
	if status not in allowed:
		frappe.throw(_("Unknown status {0}.").format(status))
	doc = frappe.get_doc("Clinic Appointment", appointment)
	doc.check_permission("write")
	doc.status = status
	doc.save()
	return {"name": doc.name, "status": doc.status}


@frappe.whitelist(methods=["GET"])
def template_variables():
	return [{"key": key, "label": label} for key, label in TEMPLATE_VARIABLES]


@frappe.whitelist(methods=["GET", "POST"])
def render_report(template: str, patient: str | None = None, doctor: str | None = None, report_date=None, report_time=None, examination_name=None, referring_doctor=None, accession_number=None):
	"""The report text a template gives for a patient, to show in the report editor."""
	if not frappe.has_permission("Clinic Report", "create"):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	frappe.get_doc("Report Template", template).check_permission("read")
	if patient:
		frappe.get_doc("Clinic Patient", patient).check_permission("read")
	body = frappe.db.get_value("Report Template", template, "body")
	doctor = doctor or doctor_for_user()
	values = report_values(patient, doctor, report_date or getdate())
	values["examination_name"] = examination_name or frappe.db.get_value("Report Template", template, "template_name") or ""
	values["report_time"] = str(report_time or "")[:5]
	values["referring_doctor"] = referring_doctor or values.get("referring_doctor", "")
	values["accession_number"] = accession_number or ""
	return render_template(body, values)


@frappe.whitelist(methods=["POST"])
def duplicate_template(template: str):
	"""Copy a template. The copy starts disabled so it can be edited before doctors see it."""
	source = frappe.get_doc("Report Template", template)
	source.check_permission("read")
	frappe.has_permission("Report Template", "create", throw=True)
	name = f"{source.template_name} (copy)"
	n = 2
	while frappe.db.exists("Report Template", name):
		name = f"{source.template_name} (copy {n})"
		n += 1
	copy = frappe.copy_doc(source)
	copy.template_name = name
	copy.status = "Disabled"
	copy.is_default = 0
	copy.insert()
	return copy.name


@frappe.whitelist(methods=["GET"])
def doctors(active_only: int = 1):
	"""Doctors for booking and report forms (any clinic role may read them)."""
	filters = {"status": "Active"} if cint(active_only) else {}
	return frappe.get_list(
		"Doctor", filters=filters, fields=["name", "doctor_name", "specialty", "status"], order_by="doctor_name"
	)


@frappe.whitelist(methods=["GET"])
def doctor_profiles():
	frappe.has_permission("Doctor", "write", throw=True)
	return {
		"doctors": frappe.get_all("Doctor", fields=["name", "doctor_name", "user", "status", "specialty", "qualifications", "designation", "registration_number"], order_by="doctor_name"),
		"accounts": frappe.get_all("User", filters={"enabled": 1, "name": ["not in", ["Administrator", "Guest"]]}, fields=["name", "full_name"], order_by="full_name"),
	}
