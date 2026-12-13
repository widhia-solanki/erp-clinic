"""Doctor-specific handwritten signatures and a PIN authorization workflow.

PINs supplement an authenticated doctor session. Private source images have no
File URL and are served only to their owner. Official PDFs are immutable snapshots.
This is an authorization record, not a certificate-based digital signature.
"""

import base64
import hashlib
import hmac
import json
import re
import secrets
import functools
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import timedelta
from io import BytesIO
from pathlib import Path

import frappe
from frappe import _
from frappe.utils import cint, get_datetime, now_datetime

from clinic_management.utils import doctor_for_user
from frappe.recorder import do_not_record

_MUTATION = ContextVar("clinic_authorization_mutation", default=False)
PROTECTED_DOCTOR = ("signature_ref", "stamp_ref", "signing_pin_hash", "signature_active", "pin_failures", "pin_locked_until")
PROTECTED_REPORT = ("authorization_status", "authorized_at", "signed_by", "authorization_record", "report_version", "revised_from", "amendment_reason", "amended_by", "layout_snapshot")
REPORT_CONTENT = ("body", "patient", "patient_name", "template", "doctor", "doctor_name", "report_date", "report_time", "examination_name", "accession_number", "referring_doctor", "verification_url")


def sensitive_endpoint(function):
	"""Do not allow exceptions or profiling to persist PIN-bearing stack frames."""
	@functools.wraps(function)
	@do_not_record
	def wrapped(*args, **kwargs):
		for key in ("password", "new_password"):
			if getattr(frappe.local, "form_dict", None) and key in frappe.form_dict:
				frappe.form_dict[key] = "********"
		try:
			return function(*args, **kwargs)
		except Exception as error:
			try:
				frappe.db.rollback()
			except Exception:
				pass
			message = str(error) if isinstance(error, (frappe.ValidationError, frappe.PermissionError, frappe.AuthenticationError)) else _("The signing request could not be completed. Check your profile and report layout, then try again.")
			try:
				report = kwargs.get("report") or (args[0] if function.__name__ == "sign_report" and args else None)
				if report and not frappe.db.exists("Clinic Report", report):
					report = None
				audit(function.__name__, doctor_for_user(), report=report, outcome="Failed", detail=type(error).__name__)
			except Exception:
				# A failed audit write must never propagate a PIN-bearing exception stack.
				try:
					frappe.db.rollback()
				except Exception:
					pass
				frappe.logger("clinic_authorization").error("Signing request failed; audit storage unavailable")
			return {"ok": False, "message": message}
	return wrapped


@contextmanager
def authorization_mutation():
	token = _MUTATION.set(True)
	try:
		yield
	finally:
		_MUTATION.reset(token)


def guard_doctor(doc):
	if _MUTATION.get():
		return
	previous = doc.get_doc_before_save()
	for key in PROTECTED_DOCTOR:
		old = previous.get(key) if previous else None
		if (doc.get(key) or "") != (old or ""):
			frappe.throw(_("Manage signing credentials through Signature & Security."), frappe.PermissionError)
	if previous and doc.user != previous.user:
		# Relinking a doctor account cannot transfer a former account's signing key.
		for key in PROTECTED_DOCTOR:
			doc.set(key, 0 if key in ("signature_active", "pin_failures") else "")
	if doc.user and frappe.db.exists("Doctor", {"user": doc.user, "name": ["!=", doc.name or ""]}):
		frappe.throw(_("This login is already linked to another doctor."))


def guard_report(doc):
	if _MUTATION.get():
		return
	previous = doc.get_doc_before_save()
	if previous and previous.authorization_status == "Authorized":
		if any(doc.get(k) != previous.get(k) for k in REPORT_CONTENT + PROTECTED_REPORT):
			frappe.throw(_("A signed report is immutable. Create an amendment and authorize it again."), frappe.PermissionError)
	for key in PROTECTED_REPORT:
		default = "Draft" if key == "authorization_status" else 1 if key == "report_version" else ""
		old = previous.get(key) if previous else default
		if (doc.get(key) or default) != (old or default):
			frappe.throw(_("Report authorization fields can only be changed by the signing service."), frappe.PermissionError)


def own_doctor(lock=False):
	if frappe.session.user == "Guest":
		frappe.throw(_("Log in to your doctor account."), frappe.PermissionError)
	name = doctor_for_user()
	if not name:
		frappe.throw(_("Your account is not linked to a Doctor profile. Ask the clinic owner to link your login."))
	if lock:
		frappe.db.sql("select name from `tabDoctor` where name=%s for update", name)
	doc = frappe.get_doc("Doctor", name)
	if doc.user != frappe.session.user or doc.status != "Active":
		frappe.throw(_("An active doctor profile linked to this login is required."), frappe.PermissionError)
	return doc


def audit(action, doctor=None, report=None, outcome="Success", detail=""):
	with authorization_mutation():
		frappe.get_doc({"doctype": "Report Signing Event", "action": action, "doctor": doctor, "report": report, "actor": frappe.session.user, "event_time": now_datetime(), "outcome": outcome, "detail": detail[:500], "ip_address": str(getattr(frappe.local, "request_ip", "") or "")[:45]}).insert(ignore_permissions=True)


def hash_pin(value):
	if not re.fullmatch(r"[0-9]{4}", str(value or "")):
		frappe.throw(_("Use exactly four digits for the signing PIN."))
	salt = secrets.token_bytes(16)
	derived = hashlib.scrypt(value.encode(), salt=salt, n=32768, r=8, p=1, dklen=32, maxmem=64 * 1024 * 1024)
	return "scrypt$32768$" + salt.hex() + "$" + derived.hex()


def verify_pin(value, encoded):
	if not re.fullmatch(r"[0-9]{4}", str(value or "")) or not encoded:
		return False
	try:
		algorithm, cost, salt, expected = encoded.split("$")
		if algorithm != "scrypt" or cost != "32768":
			return False
		actual = hashlib.scrypt(value.encode(), salt=bytes.fromhex(salt), n=32768, r=8, p=1, dklen=32, maxmem=64 * 1024 * 1024)
		return hmac.compare_digest(actual, bytes.fromhex(expected))
	except (TypeError, ValueError):
		return False


def pin_check(doctor, password, report=None, action="Sign"):
	now = now_datetime()
	if doctor.pin_locked_until and get_datetime(doctor.pin_locked_until) > now:
		audit(action, doctor.name, report, "Locked", "Temporary PIN lockout")
		return {"ok": False, "message": _("Signing is temporarily locked. Try again after {0}.").format(str(doctor.pin_locked_until))}
	if doctor.pin_locked_until:
		doctor.pin_failures = 0
		doctor.pin_locked_until = None
	if not verify_pin(password, doctor.signing_pin_hash):
		doctor.pin_failures = cint(doctor.pin_failures) + 1
		if doctor.pin_failures >= 5:
			doctor.pin_locked_until = now + timedelta(minutes=15)
		with authorization_mutation():
			doctor.save(ignore_permissions=True)
		audit(action, doctor.name, report, "Failed", "Incorrect signing PIN")
		return {"ok": False, "message": _("Incorrect PIN. After five failed attempts, signing is locked for 15 minutes.")}
	return None


def private_path(directory, reference):
	if not re.fullmatch(r"[a-f0-9]{48}\.(png|pdf)", reference or ""):
		frappe.throw(_("The private signing asset is unavailable."))
	return Path(frappe.get_site_path("private", directory, reference))


def private_bytes(directory, reference):
	try:
		return private_path(directory, reference).read_bytes()
	except OSError:
		frappe.throw(_("The private signing asset is unavailable. Contact the clinic administrator."))


def store_private(directory, data, extension):
	reference = secrets.token_hex(24) + "." + extension
	path = private_path(directory, reference)
	path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
	path.write_bytes(data)
	path.chmod(0o600)
	# Files do not survive a failed transaction.
	frappe.db.after_rollback.add(lambda: path.unlink(missing_ok=True))
	return reference


def signature_data(reference):
	return "data:image/png;base64," + base64.b64encode(private_bytes("clinic-signatures", reference)).decode() if reference else ""


def profile_data(doc):
	return {"doctor": doc.name, "doctor_name": doc.doctor_name, "designation": doc.designation or "", "qualifications": doc.qualifications or "", "registration_number": doc.registration_number or "", "specialty": doc.specialty or "", "has_signature": bool(doc.signature_ref), "has_stamp": bool(doc.stamp_ref), "pin_set": bool(doc.signing_pin_hash), "active": bool(doc.signature_active), "locked_until": doc.pin_locked_until or ""}


@frappe.whitelist(methods=["GET"])
def my_signing_profile():
	return profile_data(own_doctor())


@frappe.whitelist(methods=["POST"])
def update_signing_profile(doctor_name, qualifications="", registration_number="", designation="", specialty=""):
	doc = own_doctor(lock=True)
	for key, value in {"doctor_name": doctor_name, "qualifications": qualifications, "registration_number": registration_number, "designation": designation, "specialty": specialty}.items():
		doc.set(key, str(value or "").strip()[:140])
	doc.save(ignore_permissions=True)
	audit("Profile updated", doc.name)
	return profile_data(doc)


@frappe.whitelist(methods=["POST"])
def upload_signature(kind="signature", crop=None, max_width=1600):
	from PIL import Image, ImageOps, UnidentifiedImageError

	doc = own_doctor(lock=True)
	if kind not in ("signature", "stamp"):
		frappe.throw(_("Choose signature or stamp."))
	file = frappe.request.files.get("file")
	if not file:
		frappe.throw(_("Choose a PNG, JPG or WebP image."))
	content = file.stream.read(4_000_001)
	if len(content) > 4_000_000:
		frappe.throw(_("Signature images must be smaller than 4 MB."))
	try:
		image = Image.open(BytesIO(content))
		if image.format not in ("PNG", "JPEG", "WEBP") or image.width * image.height > 20_000_000:
			frappe.throw(_("Use a PNG, JPG or WebP image up to 20 megapixels."))
		image = ImageOps.exif_transpose(image).convert("RGBA")
		if crop:
			box = json.loads(crop) if isinstance(crop, str) else crop
			if not isinstance(box, list) or len(box) != 4 or not all(isinstance(v, (int, float)) and 0 <= v <= 1 for v in box) or box[0] >= box[2] or box[1] >= box[3]:
				frappe.throw(_("Invalid signature crop."))
			image = image.crop((int(box[0] * image.width), int(box[1] * image.height), max(1, int(box[2] * image.width)), max(1, int(box[3] * image.height))))
		if image.width < 20 or image.height < 10:
			frappe.throw(_("The cropped signature is too small."))
		if kind == "signature":
			visible = Image.alpha_composite(Image.new("RGBA", image.size, "white"), image).convert("L")
			if sum(visible.histogram()[:235]) < 10:
				frappe.throw(_("Upload a visible handwritten signature on a transparent or light background."))
		maximum = min(2400, max(400, cint(max_width)))
		image.thumbnail((maximum, maximum), Image.Resampling.LANCZOS)
		output = BytesIO(); image.save(output, format="PNG", optimize=True)
	except (OSError, UnidentifiedImageError, Image.DecompressionBombError):
		frappe.throw(_("The uploaded image could not be read."))
	with authorization_mutation():
		doc.set("signature_ref" if kind == "signature" else "stamp_ref", store_private("clinic-signatures", output.getvalue(), "png"))
		doc.signature_active = 0
		doc.save(ignore_permissions=True)
	audit("Signature replaced" if kind == "signature" else "Stamp replaced", doc.name)
	return profile_data(doc)


@frappe.whitelist(methods=["GET"])
def signature_preview(kind="signature"):
	doc = own_doctor()
	if kind not in ("signature", "stamp"):
		frappe.throw(_("Invalid signing asset."))
	reference = doc.signature_ref if kind == "signature" else doc.stamp_ref
	if not reference:
		frappe.throw(_("No image has been registered."))
	frappe.local.response.update({"type": "download", "filename": kind + ".png", "filecontent": private_bytes("clinic-signatures", reference), "content_type": "image/png", "display_content_as": "inline"})
	frappe.local.no_cache = 1


@frappe.whitelist(methods=["POST"])
def remove_signature(kind="signature"):
	doc = own_doctor(lock=True)
	if kind not in ("signature", "stamp"):
		frappe.throw(_("Invalid signing asset."))
	with authorization_mutation():
		doc.set("signature_ref" if kind == "signature" else "stamp_ref", "")
		doc.signature_active = 0
		doc.save(ignore_permissions=True)
	audit("Signature removed" if kind == "signature" else "Stamp removed", doc.name)
	return profile_data(doc)


@frappe.whitelist(methods=["POST"])
@sensitive_endpoint
def set_signing_pin(password, new_password):
	"""Account password reauthentication is mandatory for initial PIN and every reset.

	Parameter names contain 'password' so Frappe's request-log masking applies.
	"""
	from frappe.utils.password import check_password

	doc = own_doctor(lock=True)
	key = "clinic-pin-reset:" + frappe.session.user
	attempts = cint(frappe.cache.get_value(key))
	if attempts >= 5:
		audit("PIN reset", doc.name, outcome="Locked", detail="Account reauthentication rate limit")
		return {"ok": False, "message": _("Too many identity verification attempts. Try again in 15 minutes.")}
	try:
		check_password(frappe.session.user, password)
	except frappe.AuthenticationError:
		frappe.cache.set_value(key, attempts + 1, expires_in_sec=900)
		audit("PIN reset", doc.name, outcome="Failed", detail="Account reauthentication failed")
		return {"ok": False, "message": _("Your account password could not be verified.")}
	with authorization_mutation():
		doc.signing_pin_hash = hash_pin(new_password)
		doc.pin_failures = 0; doc.pin_locked_until = None
		doc.signature_active = 0
		doc.save(ignore_permissions=True)
	frappe.cache.delete_value(key)
	audit("PIN reset", doc.name, detail="Identity verified with account password")
	return {"ok": True, "profile": profile_data(doc)}


@frappe.whitelist(methods=["POST"])
@sensitive_endpoint
def set_signature_active(active, password):
	doc = own_doctor(lock=True)
	failed = pin_check(doc, password, action="Signature activation")
	if failed:
		return failed
	if cint(active) and not (doc.signature_ref and doc.registration_number and doc.qualifications):
		frappe.throw(_("Upload your signature and complete your qualifications and registration number first."))
	with authorization_mutation():
		doc.signature_active = cint(active); doc.pin_failures = 0; doc.pin_locked_until = None; doc.save(ignore_permissions=True)
	audit("Signature activated" if doc.signature_active else "Signature deactivated", doc.name)
	return {"ok": True, "profile": profile_data(doc)}


@frappe.whitelist(methods=["POST"])
@sensitive_endpoint
def sign_report(report, password, modified=None):
	frappe.db.sql("select name from `tabClinic Report` where name=%s for update", report)
	doc = frappe.get_doc("Clinic Report", report); doc.check_permission("write")
	doctor = own_doctor(lock=True)
	if doc.doctor != doctor.name:
		audit("Sign", doctor.name, report, "Failed", "Authenticated doctor is not the responsible doctor")
		return {"ok": False, "message": _("Only the responsible doctor can sign this report using their own login.")}
	if doc.authorization_status == "Authorized":
		return {"ok": False, "message": _("This report is already authorized. Create an amendment for corrections.")}
	if not modified or str(doc.modified) != str(modified):
		audit("Sign", doctor.name, report, "Failed", "Stale report review")
		return {"ok": False, "message": _("The report changed after review. Reopen and review the latest saved report before signing.")}
	failed = pin_check(doctor, password, report)
	if failed:
		return failed
	if not (doctor.signature_active and doctor.signature_ref and doctor.registration_number and doctor.qualifications):
		audit("Sign", doctor.name, report, "Failed", "Signing profile incomplete or inactive")
		return {"ok": False, "message": _("Complete and activate your signature in Settings → Signature & Security first.")}
	from clinic_management.report_pdf import generate_pdf, payload_for_report

	authorized_at = now_datetime(); verification_id = secrets.token_hex(12)
	payload = payload_for_report(report)
	payload["mode"] = "authorized"
	payload["authorization"] = {"signature": signature_data(doctor.signature_ref), "stamp": signature_data(doctor.stamp_ref), "doctor_name": doctor.doctor_name, "qualifications": doctor.qualifications, "registration": doctor.registration_number, "designation": doctor.designation or "", "authorized_at": str(authorized_at).split(".")[0], "version": doc.report_version or 1, "verification_id": verification_id}
	payload["values"]["verification_url"] = frappe.utils.get_url("/clinic") + "#/reports?verify=" + verification_id
	content = generate_pdf(payload)
	digest = hashlib.sha256(content).hexdigest()
	with authorization_mutation():
		record = frappe.get_doc({"doctype": "Report Authorization", "report": doc.name, "doctor": doctor.name, "authorized_at": authorized_at, "report_version": doc.report_version or 1, "verification_id": verification_id, "signature_reference": doctor.signature_ref, "pdf_reference": store_private("clinic-report-pdfs", content, "pdf"), "pdf_sha256": digest, "payload_json": json.dumps(payload, ensure_ascii=False, default=str)}).insert(ignore_permissions=True)
		doc.layout_snapshot = json.dumps(payload["layout"], ensure_ascii=False)
		doc.authorization_status = "Authorized"; doc.signed_by = doctor.name; doc.authorized_at = authorized_at; doc.authorization_record = record.name; doc.save()
		doctor.pin_failures = 0; doctor.pin_locked_until = None; doctor.save(ignore_permissions=True)
	audit("Sign", doctor.name, report, detail="Authorized version " + str(doc.report_version or 1))
	return {"ok": True, "report": doc.name, "verification_id": verification_id, "authorized_at": str(authorized_at)}


def authorized_pdf(doc):
	doc.check_permission("read")
	if doc.authorization_status != "Authorized" or not doc.authorization_record:
		frappe.throw(_("This report has not been authorized."), frappe.PermissionError)
	record = frappe.get_doc("Report Authorization", doc.authorization_record)
	content = private_bytes("clinic-report-pdfs", record.pdf_reference)
	if not hmac.compare_digest(hashlib.sha256(content).hexdigest(), record.pdf_sha256):
		frappe.throw(_("The authorized PDF failed its integrity check. Contact the clinic administrator."))
	audit("PDF accessed", doc.doctor, doc.name)
	return content


@frappe.whitelist(methods=["POST"])
def amend_report(report, reason):
	frappe.db.sql("select name from `tabClinic Report` where name=%s for update", report)
	doc = frappe.get_doc("Clinic Report", report); doc.check_permission("write")
	frappe.has_permission("Clinic Report", "create", throw=True)
	if doc.authorization_status != "Authorized":
		frappe.throw(_("Only authorized reports require amendments."))
	if len(str(reason or "").strip()) < 5:
		frappe.throw(_("Enter the reason for the amendment (at least five characters)."))
	if doc.amended_by:
		return {"report": doc.amended_by}
	with authorization_mutation():
		copy = frappe.get_doc({"doctype": "Clinic Report", **{key: doc.get(key) for key in REPORT_CONTENT}, "layout_snapshot": doc.layout_snapshot, "authorization_status": "Draft", "report_version": (doc.report_version or 1) + 1, "revised_from": doc.name, "amendment_reason": str(reason).strip()[:2000]})
		copy.insert(); doc.amended_by = copy.name; doc.save()
	audit("Amendment created", doc.doctor, copy.name, detail="Revises " + doc.name)
	return {"report": copy.name}


@frappe.whitelist(methods=["GET"])
def signing_history():
	doc = own_doctor()
	return frappe.get_all("Report Signing Event", filters={"doctor": doc.name}, fields=["name", "action", "report", "actor", "event_time", "outcome", "detail"], order_by="event_time desc", limit_page_length=100)


@frappe.whitelist(methods=["GET"])
def verify_report(verification_id):
	if frappe.session.user == "Guest":
		frappe.throw(_("Log in to verify clinic reports."), frappe.PermissionError)
	record = frappe.get_doc("Report Authorization", {"verification_id": verification_id})
	doc = frappe.get_doc("Clinic Report", record.report); doc.check_permission("read")
	return {"report": doc.name, "status": doc.authorization_status, "doctor": doc.doctor_name, "authorized_at": record.authorized_at, "version": record.report_version, "sha256": record.pdf_sha256, "amended_by": doc.amended_by or ""}


def audit_query(user=None):
	user = user or frappe.session.user
	if "Clinic Owner" in frappe.get_roles(user) or "System Manager" in frappe.get_roles(user):
		return ""
	return "`tabReport Signing Event`.actor = " + frappe.db.escape(user)


def protect_audit(doc, method=None):
	if not _MUTATION.get():
		frappe.throw(_("Authorization and audit records are immutable."), frappe.PermissionError)


def prevent_signed_delete(doc, method=None):
	if doc.authorization_status == "Authorized" or doc.revised_from or doc.amended_by:
		frappe.throw(_("Signed reports and their amendments must be preserved."))


@frappe.whitelist(methods=["POST"])
def refresh_draft_layout(report):
	frappe.db.sql("select name from `tabClinic Report` where name=%s for update", report)
	doc = frappe.get_doc("Clinic Report", report); doc.check_permission("write")
	if doc.authorization_status == "Authorized":
		frappe.throw(_("A signed layout is immutable. Create an amendment first."))
	template = frappe.get_doc("Report Template", doc.template); template.check_permission("read")
	from clinic_management.report_layout import validate_layout
	value = template.layout_json or frappe.db.get_single_value("Clinic Settings", "report_layout") or ""
	validate_layout(value)
	with authorization_mutation():
		doc.layout_snapshot = value; doc.save()
	audit("Draft layout refreshed", doc.doctor, doc.name)
	return {"report": doc.name}


def private_response(response, request=None):
	method = str((getattr(frappe.local, "form_dict", None) or {}).get("cmd", ""))
	if method.startswith(("clinic_management.authorization.", "clinic_management.report_pdf.")):
		response.headers["Cache-Control"] = "private, no-store, max-age=0"
		response.headers["Pragma"] = "no-cache"
		response.headers["Expires"] = "0"
