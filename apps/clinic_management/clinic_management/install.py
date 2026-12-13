"""Install and migrate hooks. Everything here is idempotent, so it is safe on every migrate."""

import frappe

from clinic_management.utils import CLINIC_ROLES

DEFAULT_TEMPLATES = (
	(
		"Consultation report",
		"General consultation: complaints, findings, diagnosis and advice.",
		"CONSULTATION REPORT\n{{ clinic }}\n\nPatient: {{ patient_name }} ({{ patient_id }})\n"
		"Age / Gender: {{ age }} / {{ gender }}\nDate: {{ date }}\n\nPresenting complaints:\n\n\n"
		"Examination findings:\n\n\nDiagnosis:\n\n\nTreatment and advice:\n\n\nFollow-up:\n\n\n{{ doctor }}",
	),
	(
		"Imaging report",
		"For X-Ray, MRI, CT and sonography results.",
		"IMAGING REPORT\n{{ clinic }}\n\nPatient: {{ patient_name }} ({{ patient_id }})\n"
		"Age / Gender: {{ age }} / {{ gender }}\nDate: {{ date }}\n\nStudy:\n\n\nTechnique:\n\n\n"
		"Findings:\n\n\nImpression:\n\n\nRecommendation:\n\n\n{{ doctor }}",
	),
	(
		"Blank report",
		"Only the patient header. Write everything else yourself.",
		"{{ clinic }}\n\nPatient: {{ patient_name }} ({{ patient_id }})\nDate: {{ date }}\n\n\n\n{{ doctor }}",
	),
)


def before_install():
	ensure_roles()


def after_install():
	ensure_roles()
	set_india_defaults()
	ensure_settings()
	ensure_default_templates()
	mark_setup_complete()
	frappe.db.commit()


def after_migrate():
	ensure_roles()
	ensure_settings()
	ensure_default_templates()
	mark_setup_complete()


def mark_setup_complete():
	"""The app ships no setup wizard stages. Frappe still flags a freshly installed app as
	not set up, which sends /app into an endless setup-wizard reload loop, so mark it done."""
	if frappe.db.exists("Installed Application", {"app_name": "clinic_management", "is_setup_complete": 0}):
		frappe.db.set_value(
			"Installed Application",
			{"app_name": "clinic_management"},
			"is_setup_complete",
			1,
		)
		frappe.clear_cache()

	# Frappe points the desk home page at the wizard on a new site and only resets it when the
	# wizard finishes. Without this reset /app redirects to the wizard, which redirects back to /app.
	if frappe.db.get_default("desktop:home_page") == "setup-wizard":
		frappe.db.set_default("desktop:home_page", "workspace")
		frappe.clear_cache()


def ensure_settings():
	"""A Single doctype keeps no values until first saved, so store the field defaults once.
	They are set explicitly because Frappe v15 starts every new Time field at the current time.
	A flag (not a field value) marks this as done, because get_single_value falls back to defaults."""
	if frappe.db.get_default("clinic_settings_initialised"):
		return
	settings = frappe.get_single("Clinic Settings")
	for df in settings.meta.fields:
		if df.default:
			settings.set(df.fieldname, df.default)
	settings.save(ignore_permissions=True)
	frappe.db.set_default("clinic_settings_initialised", "1")


def ensure_roles():
	for role in CLINIC_ROLES:
		if not frappe.db.exists("Role", role):
			frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": 1}).insert(
				ignore_permissions=True
			)


def ensure_default_templates():
	if frappe.db.count("Report Template"):
		return  # the Owner manages templates once any exist
	for name, description, body in DEFAULT_TEMPLATES:
		frappe.get_doc(
			{
				"doctype": "Report Template",
				"template_name": name,
				"description": description,
				"body": body,
				"status": "Enabled",
			}
		).insert(ignore_permissions=True)


def set_india_defaults():
	"""India defaults, and skip Frappe's setup wizard (this app has no wizard steps)."""
	if frappe.db.exists("Currency", "INR"):
		frappe.db.set_value("Currency", "INR", "enabled", 1)

	settings = frappe.get_single("System Settings")
	settings.update(
		{
			"country": "India",
			"time_zone": "Asia/Kolkata",
			"language": settings.language or "en",
			"currency": "INR",
			"date_format": "dd-mm-yyyy",
			"time_format": "HH:mm",
			"number_format": "#,##,###.##",
			"float_precision": "2",
			"currency_precision": "2",
			"first_day_of_the_week": "Monday",
		}
	)
	settings.flags.ignore_mandatory = True
	settings.save(ignore_permissions=True)

	frappe.db.set_value("Installed Application", {"app_name": "frappe"}, "is_setup_complete", 1)
	frappe.db.set_single_value("System Settings", "setup_complete", 1)
