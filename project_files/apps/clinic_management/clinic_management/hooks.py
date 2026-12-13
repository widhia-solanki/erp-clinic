app_name = "clinic_management"
app_title = "Clinic Management"
app_publisher = "MyERP"
app_description = "Low-cost clinic management on plain Frappe (no ERPNext)"
app_email = "admin@example.com"
app_license = "gpl-3.0"
required_apps = ["frappe"]

# Roles, India defaults, default report templates and clinic settings.
before_install = "clinic_management.install.before_install"
after_install = "clinic_management.install.after_install"
after_migrate = "clinic_management.install.after_migrate"

permission_query_conditions = {"Report Signing Event": "clinic_management.authorization.audit_query"}
doc_events = {
	"Report Signing Event": {"before_insert": "clinic_management.authorization.protect_audit", "before_validate": "clinic_management.authorization.protect_audit", "validate": "clinic_management.authorization.protect_audit", "on_trash": "clinic_management.authorization.protect_audit"},
	"Report Authorization": {"before_insert": "clinic_management.authorization.protect_audit", "before_validate": "clinic_management.authorization.protect_audit", "validate": "clinic_management.authorization.protect_audit", "on_trash": "clinic_management.authorization.protect_audit"},
	"Clinic Report": {"on_trash": "clinic_management.authorization.prevent_signed_delete"},
}

override_whitelisted_methods = {
	"frappe.utils.print_format.download_pdf": "clinic_management.report_pdf.secure_download_pdf",
	"frappe.utils.print_format.download_multi_pdf": "clinic_management.report_pdf.secure_download_multi_pdf",
}
after_request = ["clinic_management.authorization.private_response"]
