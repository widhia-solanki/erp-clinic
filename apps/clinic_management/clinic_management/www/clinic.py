"""Serves the clinic front end (a Vue single page app) at /clinic.

The app is built into public/clinic by the Docker image. Because it is served by Frappe
itself, it shares the login session with the API, so no CORS set-up or API keys are needed.
"""

import os

import frappe

no_cache = 1


def get_context(context):
	if frappe.session.user == "Guest":
		frappe.local.flags.redirect_location = "/login?redirect-to=/clinic"
		raise frappe.Redirect

	assets = frappe.get_app_path("clinic_management", "public", "clinic", "assets")
	files = sorted(os.listdir(assets)) if os.path.isdir(assets) else []
	prefix = "/assets/clinic_management/clinic/assets/"
	scripts = [f for f in files if f.startswith("clinic-") and f.endswith(".js")]
	styles = [f for f in files if f.startswith("clinic-") and f.endswith(".css")]
	if not scripts:
		frappe.throw("The clinic front end is not built. Rebuild the Docker image.", frappe.DoesNotExistError)

	context.no_cache = 1
	context.csrf_token = frappe.sessions.get_csrf_token()
	context.script_url = prefix + scripts[0]
	context.style_urls = [prefix + f for f in styles]
