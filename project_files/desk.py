# Copyright (c) 2015, Frappe Technologies Pvt. Ltd. and Contributors
# License: MIT. See LICENSE
import os

no_cache = 1

import json
import re
from urllib.parse import urlencode

import frappe
import frappe.sessions
from frappe import _
from frappe.utils.jinja_globals import is_rtl

SCRIPT_TAG_PATTERN = re.compile(r"\<script[^<]*\</script\>")
CLOSING_SCRIPT_TAG_PATTERN = re.compile(r"</script\>")


def get_context(context):
	if frappe.request.path == "/desk":
		frappe.redirect("/desk/imaging-centre")
		return
	starlink_routes = {"/desk/patients":"/desk/imaging-centre/patients", "/desk/patient":"/desk/imaging-centre/patients", "/desk/branches":"/desk/imaging-centre/branches", "/desk/branch":"/desk/imaging-centre/branches", "/desk/employees":"/desk/imaging-centre/employees", "/desk/employee":"/desk/imaging-centre/employees", "/desk/departments":"/desk/imaging-centre/departments", "/desk/department":"/desk/imaging-centre/departments", "/desk/cost-centers":"/desk/imaging-centre/cost-centers", "/desk/cost-center":"/desk/imaging-centre/cost-centers", "/desk/accounts":"/desk/imaging-centre/accounts", "/desk/account":"/desk/imaging-centre/accounts"}
	if frappe.request.path in starlink_routes:
		frappe.redirect(starlink_routes[frappe.request.path])
		return
	blocked_starlink_routes = {"/desk/imaging-studies", "/desk/imaging-study", "/desk/item", "/desk/customer", "/desk/supplier", "/desk/sales-order", "/desk/purchase-order", "/desk/sales-invoice", "/desk/purchase-invoice", "/desk/stock-entry", "/desk/delivery-note", "/desk/purchase-receipt", "/desk/quotation", "/desk/lead", "/desk/opportunity", "/desk/warehouse", "/desk/material-request", "/desk/bom", "/desk/work-order", "/desk/project", "/desk/task", "/desk/asset", "/desk/quality-inspection", "/desk/website", "/desk/user", "/desk/module-def", "/desk/doctype", "/desk/custom-field", "/desk/property-setter"}
	if frappe.request.path in blocked_starlink_routes:
		frappe.redirect("/desk/imaging-centre/patients")
		return
	if frappe.session.user == "Guest":
		frappe.response["status_code"] = 403
		frappe.msgprint(_("Log in to access this page."))
		frappe.redirect(f"/login?{urlencode({'redirect-to': frappe.request.path})}")

	elif frappe.session.data.user_type == "Website User":
		frappe.throw(_("You are not permitted to access this page."), frappe.PermissionError)

	try:
		boot = frappe.sessions.get()
	except Exception as e:
		raise frappe.SessionBootFailed from e

	# this needs commit
	csrf_token = frappe.sessions.get_csrf_token()

	hooks = frappe.get_hooks()
	app_include_js = hooks.get("app_include_js", []) + frappe.conf.get("app_include_js", [])
	app_include_css = hooks.get("app_include_css", []) + frappe.conf.get("app_include_css", [])
	app_include_icons = hooks.get("app_include_icons", [])

	if frappe.get_system_settings("enable_telemetry") and os.getenv("FRAPPE_SENTRY_DSN"):
		app_include_js.append("sentry.bundle.js")

	context.update(
		{
			"no_cache": 1,
			"build_version": frappe.utils.get_build_version(),
			"app_include_js": app_include_js,
			"app_include_css": app_include_css,
			"app_include_icons": app_include_icons,
			"layout_direction": "rtl" if is_rtl() else "ltr",
			"lang": frappe.local.lang,
			"sounds": hooks["sounds"],
			"boot": boot,
			"desk_theme": boot.get("desk_theme") or "Light",
			"csrf_token": csrf_token,
			"google_analytics_id": frappe.conf.get("google_analytics_id"),
			"google_analytics_anonymize_ip": frappe.conf.get("google_analytics_anonymize_ip"),
			"app_name": (
				frappe.get_website_settings("app_name") or frappe.get_system_settings("app_name") or "Frappe"
			),
		}
	)

	return context
