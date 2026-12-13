"""Permission-checked report previews and deterministic, searchable Chromium PDFs.

The JavaScript file used here is copied unchanged into the Vue build. Images and
fonts are embedded before Chromium starts; PDF rendering cannot access a network.
"""

import base64
import json
import mimetypes
import re
import threading
from io import BytesIO
from pathlib import Path

import frappe
from frappe import _
from frappe.utils import formatdate, getdate, nowtime

from clinic_management.report_layout import validate_layout
from clinic_management.utils import report_values

PUBLIC = Path(__file__).parent / "public"
PDF_SLOTS = threading.BoundedSemaphore(2)


def parse_object(value):
	try:
		result = json.loads(value) if isinstance(value, str) else value
	except ValueError:
		frappe.throw(_("Invalid report request."))
	if not isinstance(result, dict):
		frappe.throw(_("Invalid report request."))
	return result


def clinic_layout():
	settings = frappe.get_cached_doc("Clinic Settings")
	return validate_layout(settings.get("report_layout"))


def payload_for_report(report=None, draft=None):
	if report:
		doc = frappe.get_doc("Clinic Report", report)
		doc.check_permission("read")
	else:
		frappe.has_permission("Clinic Report", "create", throw=True)
		data = parse_object(draft)
		doc = frappe.get_doc({"doctype": "Clinic Report", **{key: data.get(key) for key in ("patient", "doctor", "template", "body", "report_date", "examination_name", "report_time", "accession_number", "referring_doctor")}})
		doc.check_signing_doctor()
	if not doc.patient or not doc.template:
		frappe.throw(_("Choose a patient and a report template."))
	frappe.get_doc("Clinic Patient", doc.patient).check_permission("read")
	frappe.get_doc("Doctor", doc.doctor).check_permission("read")
	template = frappe.get_doc("Report Template", doc.template)
	template.check_permission("read")
	values = report_values(doc.patient, doc.doctor, doc.report_date or getdate())
	values.update({
		"report_number": doc.name or "Draft",
		"accession_number": doc.get("accession_number") or doc.name or "Draft",
		"examination_name": doc.get("examination_name") or template.template_name,
		"report_time": str(doc.get("report_time") or "")[:5],
		"referring_doctor": doc.get("referring_doctor") or values.get("referring_doctor", ""),
		# A QR is only rendered when the clinic has supplied its own verification URL.
		"verification_url": doc.get("verification_url") or "",
	})
	# Draft previews and signing use the template's current design. Authorized PDFs
	# are served from their immutable stored bytes by the download endpoint.
	layout = validate_layout(doc.get("layout_snapshot")) if doc.get("authorization_status") == "Authorized" else None
	return {"layout": layout or validate_layout(template.layout_json) or clinic_layout(), "legacy": legacy_settings(), "body": doc.body or "", "values": values, "mode": "draft"}


def legacy_settings():
	from clinic_management.api import print_settings
	return print_settings()


def sample_values():
	from clinic_management.api import print_settings

	s = print_settings()
	return {"patient_name": "Ananya Reddy", "patient_id": "PAT-00004", "age": "34", "gender": "Female", "mobile": "9000012345", "blood_group": "B+", "address": "12, Green Park", "doctor": "Dr. Meera Shah", "doctor_name": "Dr. Meera Shah", "doctor_qualifications": "MD, DNB (Radiology)", "doctor_registration": "Reg. 12345 (sample)", "date": formatdate(getdate(), "dd MMM yyyy"), "report_date": formatdate(getdate(), "dd MMM yyyy"), "report_time": "10:30", "clinic": s["name"], "clinic_name": s["name"], "clinic_address": s["address"], "clinic_phone": s["phone"], "clinic_email": s["email"], "referring_doctor": "Dr. Arjun Rao", "examination_name": "Ultrasound Abdomen", "report_number": "SAMPLE-001", "accession_number": "ACC-2026-0042", "page_number": 1, "total_pages": 1, "verification_url": "https://example.org/report/SAMPLE-001"}


def payload_for_template(template=None, layout=None, body=None):
	frappe.has_permission("Report Template", "write", throw=True)
	doc = frappe.get_doc("Report Template", template) if template else None
	if doc:
		doc.check_permission("write")
	return {"layout": validate_layout(layout) if layout else (validate_layout(doc.layout_json) if doc else None) or clinic_layout(), "legacy": legacy_settings(), "body": body if body is not None else (doc.body if doc else ""), "values": sample_values(), "mode": "sample"}


@frappe.whitelist(methods=["POST"])
def preview_report(report=None, draft=None):
	if report:
		doc = frappe.get_doc("Clinic Report", report)
		doc.check_permission("read")
		if doc.authorization_status == "Authorized":
			return {"authorized_pdf": True, "report": doc.name}
	return payload_for_report(report, draft)


@frappe.whitelist(methods=["POST"])
def preview_template(template=None, layout=None, body=None):
	return payload_for_template(template, layout, body)


def image_data(url):
	if not url or url.startswith("data:image/"):
		return url
	if not re.match(r"^/(?:private/)?files/", url):
		frappe.throw(_("Upload the report image to the clinic before printing."))
	file = frappe.get_doc("File", {"file_url": url})
	file.check_permission("read")
	content = file.get_content()
	if isinstance(content, str):
		content = content.encode()
	if len(content) > 8_000_000:
		frappe.throw(_("A report image exceeds 8 MB. Upload a smaller image."))
	# SVG uploads may contain active content. Raster uploads and built-in QR SVGs only.
	mime = mimetypes.guess_type(url)[0]
	if mime == "image/svg+xml":
		from xml.etree import ElementTree
		try:
			tree = ElementTree.fromstring(content)
			for node in tree.iter():
				if node.tag.split("}")[-1].lower() in ("script", "foreignobject", "iframe", "object", "embed"):
					frappe.throw(_("Export this SVG logo as PNG before printing."))
				for key, value in node.attrib.items():
					if key.lower().startswith("on") or key.split("}")[-1] == "href" and not value.startswith("#"):
						frappe.throw(_("Export this SVG logo as PNG before printing."))
				if re.search(r"@import|url\(\s*['\"]?(?!#)", " ".join(node.attrib.values()) + (node.text or ""), re.I):
					frappe.throw(_("Export this SVG logo as PNG before printing."))
		except ElementTree.ParseError:
			frappe.throw(_("The SVG logo could not be read."))
		return "data:image/svg+xml;base64," + base64.b64encode(content).decode()
	if mime == "image/gif":
		from io import BytesIO
		from PIL import Image
		output = BytesIO(); Image.open(BytesIO(content)).convert("RGBA").save(output, "PNG")
		return "data:image/png;base64," + base64.b64encode(output.getvalue()).decode()
	if mime not in ("image/png", "image/jpeg", "image/webp"):
		frappe.throw(_("Use PNG, JPEG or WebP for report images."))
	return f"data:{mime};base64," + base64.b64encode(content).decode()


def pdf_document(payload):
	payload = json.loads(json.dumps(payload, default=str))
	if len(payload.get("body") or "") > 300_000:
		frappe.throw(_("Report content exceeds the PDF limit."))
	for region in ("header", "footer"):
		for element in (payload.get("layout") or {}).get(region, []):
			if element["kind"] == "image":
				element["src"] = image_data(element.get("src"))
	legacy = payload.get("legacy") or {}
	if legacy.get("logo"):
		legacy["logo"] = image_data(legacy["logo"])
	for region in ("header", "footer"):
		legacy[region] = re.sub(r'''src=["']([^"']+)["']''', lambda m: 'src="' + image_data(m[1]) + '"', legacy.get(region) or "")
	payload["fonts"] = {file.stem: "data:font/ttf;base64," + base64.b64encode(file.read_bytes()).decode() for file in (PUBLIC / "report-fonts").glob("*.ttf")}
	data = json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c")
	qr = (PUBLIC / "report-qr.js").read_text(encoding="utf-8")
	renderer = (PUBLIC / "report-renderer.js").read_text(encoding="utf-8")
	return f'''<!doctype html><html><head><meta charset="utf-8"><title>Diagnostic report</title></head><body style="margin:0"><main id="report"></main><script>{qr}</script><script>{renderer}</script><script>
ClinicReports.renderReport(document.getElementById('report'),{data}).then(r=>{{window.reportResult=r}}).catch(e=>{{window.reportError=e.message}});
</script></body></html>'''


def generate_pdf(payload):
	from playwright.sync_api import sync_playwright
	from pypdf import PdfReader, PdfWriter
	from pypdf.generic import RectangleObject

	html = pdf_document(payload)
	with PDF_SLOTS, sync_playwright() as playwright:
		browser = playwright.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])
		try:
			page = browser.new_page()
			page.route("**/*", lambda route: route.abort())
			page.emulate_media(media="print")
			page.set_content(html, wait_until="load", timeout=30000)
			page.wait_for_function("window.reportResult || window.reportError", timeout=30000)
			error = page.evaluate("window.reportError")
			if error:
				frappe.throw(error)
			dimensions = page.evaluate("({width: window.reportResult.width, height: window.reportResult.height})")
			content = page.pdf(prefer_css_page_size=True, print_background=True, display_header_footer=False, scale=1, margin={"top": "0", "right": "0", "bottom": "0", "left": "0"})
			# Chromium rounds its paper box to device pixels. Set exact ISO A4 boxes
			# without scaling or rasterizing the already positioned PDF content.
			writer = PdfWriter()
			writer.clone_document_from_reader(PdfReader(BytesIO(content)))
			width, height = dimensions["width"] * 72 / 25.4, dimensions["height"] * 72 / 25.4
			for sheet in writer.pages:
				for box in ("mediabox", "cropbox", "trimbox", "bleedbox"):
					setattr(sheet, box, RectangleObject([0, 0, width, height]))
			output = BytesIO(); writer.write(output)
			return output.getvalue()
		finally:
			browser.close()


def download(payload, filename):
	frappe.local.response.filename = re.sub(r"[^\w .-]", "_", filename)[:100] + ".pdf"
	frappe.local.response.filecontent = generate_pdf(payload)
	frappe.local.response.type = "download"
	frappe.local.response.content_type = "application/pdf"
	frappe.local.response.display_content_as = "attachment"


@frappe.whitelist(methods=["POST"])
def download_report_pdf(report=None, draft=None):
	if report:
		doc = frappe.get_doc("Clinic Report", report)
		doc.check_permission("read")
		if doc.authorization_status == "Authorized":
			from clinic_management.authorization import authorized_pdf
			frappe.local.response.update({"filename": re.sub(r"[^\w .-]", "_", doc.name) + ".pdf", "filecontent": authorized_pdf(doc), "type": "download", "content_type": "application/pdf", "display_content_as": "attachment"})
			return
	download(payload_for_report(report, draft), report or "Report preview")


@frappe.whitelist(methods=["POST"])
def download_template_pdf(template=None, layout=None, body=None):
	download(payload_for_template(template, layout, body), "Template sample")


@frappe.whitelist(allow_guest=True, methods=["GET", "POST"])
def secure_download_pdf(doctype, name, **kwargs):
	"""The Desk PDF route must obey the same authorization rules as /clinic."""
	if doctype == "Clinic Report":
		return download_report_pdf(report=name)
	from frappe.utils.print_format import download_pdf
	return download_pdf(doctype, name, **kwargs)


@frappe.whitelist(methods=["GET", "POST"])
def secure_download_multi_pdf(doctype, name=None, **kwargs):
	if doctype == "Clinic Report":
		frappe.throw(_("Download clinic reports individually to preserve their authorization records."))
	from frappe.utils.print_format import download_multi_pdf
	return download_multi_pdf(doctype, name=name, **kwargs)
