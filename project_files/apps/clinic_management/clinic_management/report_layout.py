"""Validation and version history for the shared millimetre layout schema."""

import json
import math
import re

import frappe
from frappe import _
from frappe.utils import now

MODALITIES = ("Ultrasound", "Obstetric Ultrasound", "Colour Doppler", "X-Ray", "CT", "MRI", "General Imaging")
FONTS = ("Report Sans", "Report Serif", "Report Mono")
SNAPSHOT_FIELDS = ("template_name", "description", "body", "layout_json", "modality", "is_default", "status")


def validate_layout(value):
	if not value:
		return None
	try:
		layout = json.loads(value) if isinstance(value, str) else value
	except (TypeError, ValueError):
		frappe.throw(_("The report layout is not valid JSON."))
	if not isinstance(layout, dict) or layout.get("version") != 2:
		frappe.throw(_("Import a version 2 report layout."))
	page = layout.get("page")
	if not isinstance(page, dict) or page.get("orientation") not in ("portrait", "landscape"):
		frappe.throw(_("Choose A4 portrait or landscape."))

	def number(data, key, minimum, maximum):
		value = data.get(key)
		if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not minimum <= value <= maximum:
			frappe.throw(_("Invalid layout value: {0} must be between {1} and {2}.").format(key, minimum, maximum))
		return value

	margins = page.get("margins", {})
	for side in ("top", "right", "bottom", "left"):
		number(margins, side, 5, 30)
	header = number(page, "headerHeight", 0, 100)
	footer = number(page, "footerHeight", 0, 90)
	signature = number(page, "signatureHeight", 32, 50)
	gap = number(page, "gap", 2, 10)
	width, height = (297, 210) if page["orientation"] == "landscape" else (210, 297)
	if height - margins["top"] - margins["bottom"] - header - footer - signature - 3 * gap < 40:
		frappe.throw(_("Leave at least 40 mm between the header and footer for report content."))
	number(page, "fontSize", 8, 20)
	number(page, "lineHeight", 1.1, 2.5)
	if page.get("fontFamily") not in FONTS:
		frappe.throw(_("Choose one of the embedded report fonts."))
	ids = set()
	image_size = 0
	for region, region_height in (("header", header), ("footer", footer), ("signature", signature)):
		elements = layout.get(region)
		if not isinstance(elements, list) or len(elements) > 100:
			frappe.throw(_("A report region may contain at most 100 elements."))
		for element in elements:
			if not isinstance(element, dict) or element.get("kind") not in ("text", "image", "line", "rect", "ellipse", "qr", "signature"):
				frappe.throw(_("Unsupported report element."))
			key = element.get("id")
			if not isinstance(key, str) or not key or key in ids:
				frappe.throw(_("Every report element must have a unique ID."))
			ids.add(key)
			x = number(element, "x", 0, width)
			y = number(element, "y", 0, height)
			w = number(element, "w", 1, width)
			h = number(element, "h", 0.2, height)
			if x + w > width - margins["left"] - margins["right"] + 0.02 or y + h > region_height + 0.02:
				frappe.throw(_("Keep every element inside its allocated header or footer region."))
			number(element, "fontSize", 5, 72)
			number(element, "lineHeight", 1, 3)
			number(element, "opacity", 0, 1)
			if element.get("fontFamily") not in FONTS:
				frappe.throw(_("Choose one of the embedded report fonts."))
			if len(str(element.get("text", ""))) > 20000:
				frappe.throw(_("A header or footer text block is too long."))
			src = element.get("src", "")
			if not isinstance(src, str) or (src and not re.match(r"^(?:/(?:private/)?files/|data:image/(?:png|jpeg|webp);base64,)", src, re.I)):
				frappe.throw(_("Upload report images to this clinic. Remote image URLs are not supported."))
			image_size += len(src)
			if element["kind"] == "signature" and (region != "signature" or w < 65 or h < 32 or element["opacity"] != 1):
				frappe.throw(_("Keep the doctor signature block visible in the reserved signature area (at least 65 × 32 mm)."))
	if not any(e["kind"] == "signature" for e in layout["signature"]):
		frappe.throw(_("A report template must include a Doctor Signature Block."))
	if image_size > 16_000_000:
		frappe.throw(_("The combined report images exceed 16 MB. Upload smaller image files."))
	return layout


def track_layout_version(doc, field="layout_json"):
	"""Keep server-owned snapshots. A restored snapshot becomes a new revision."""
	previous = doc.get_doc_before_save()
	fields = SNAPSHOT_FIELDS if doc.doctype == "Report Template" else (field,)
	if previous and not any(doc.get(key) != previous.get(key) for key in fields):
		doc.layout_revision = previous.layout_revision or 1
		doc.layout_history = previous.layout_history
		return
	history = json.loads((previous.layout_history if previous else None) or "[]")
	if previous:
		history.append({"revision": previous.layout_revision or 1, "saved_at": str(previous.modified), "saved_by": previous.modified_by, "data": {key: previous.get(key) for key in fields}})
	doc.layout_revision = (previous.layout_revision or 1) + 1 if previous else 1
	doc.layout_history = json.dumps(history[-30:], ensure_ascii=False)


@frappe.whitelist(methods=["GET"])
def versions(doctype, name):
	if doctype not in ("Report Template", "Clinic Settings"):
		frappe.throw(_("Unsupported document."))
	doc = frappe.get_doc(doctype, name)
	doc.check_permission("write")
	return json.loads(doc.layout_history or "[]")


@frappe.whitelist(methods=["POST"])
def restore(doctype, name, revision):
	if doctype not in ("Report Template", "Clinic Settings"):
		frappe.throw(_("Unsupported document."))
	doc = frappe.get_doc(doctype, name)
	doc.check_permission("write")
	version = next((v for v in json.loads(doc.layout_history or "[]") if v["revision"] == int(revision)), None)
	if not version:
		frappe.throw(_("This template version is no longer available."))
	for key, value in version["data"].items():
		doc.set(key, value)
	doc.save()
	return doc.as_dict()
