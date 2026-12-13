// Data layer. Everything is read from and written to the Frappe backend (MariaDB) through
// src/lib/api.js. `db` is only a cache of the small reference lists (patients, doctors,
// referral doctors, services, templates); appointments, reports and analytics are fetched
// from the server when a screen needs them.
import { computed, reactive, ref } from 'vue'
import * as api from './api'

/* ---------- dates ---------- */
const pad = (n) => String(n).padStart(2, '0')
export const iso = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
export const parse = (s) => {
	const [y, m, d] = s.split('-').map(Number)
	return new Date(y, m - 1, d)
}
export const addDays = (d, n) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n)
export const today = new Date()
export const todayIso = iso(today)
export const fmtDate = (s) =>
	s ? parse(s).toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' }) : ''
export const fmtTime = (t) => {
	const [h, m] = t.split(':').map(Number)
	return `${h % 12 || 12}:${pad(m)} ${h < 12 ? 'am' : 'pm'}`
}
const dateOf = (v) => String(v ?? '').slice(0, 10)
const timeOf = (v) => String(v ?? '').slice(0, 5)

/* ---------- screens and permissions (the server decides, see clinic_management.api.me) ---------- */
export const PAGES = {
	dashboard: { label: 'Analytics', icon: 'lucide-layout-dashboard', group: 'clinic' },
	patients: { label: 'Patients', icon: 'lucide-users', group: 'clinic' },
	appointments: { label: 'Appointments', icon: 'lucide-calendar-check', group: 'clinic' },
	reports: { label: 'Reports', icon: 'lucide-file-text', group: 'clinic' },
	services: { label: 'Service and Cost', icon: 'lucide-indian-rupee', group: 'accounting' },
	referrals: { label: 'Referral Doctor', icon: 'lucide-user-plus', group: 'management' },
	templates: { label: 'Report Templates', icon: 'lucide-layout-template', group: 'management' },
	settings: { label: 'Settings', icon: 'lucide-settings', group: 'management' },
}
export const MODULES = {
	clinic: { label: 'Clinic', icon: 'lucide-hospital' },
	// Accounting and Management are dropdowns that start closed.
	accounting: { label: 'Accounting', icon: 'lucide-wallet', collapsible: true },
	management: { label: 'Management', icon: 'lucide-briefcase', collapsible: true },
}

export const me = ref(null)
export const clinicName = computed(() => me.value?.clinic_name || 'Clinic')
export const printInfo = computed(() => me.value?.print || {})
export const perms = computed(() => {
	const m = me.value
	const can = m?.can ?? {}
	return {
		label: (m?.roles ?? []).map((r) => r.replace(/^Clinic /, '')).join(' / ') || 'User',
		pages: (m?.pages ?? []).filter((p) => PAGES[p]),
		patientsEdit: !!can.edit_patients,
		patientsDelete: !!can.delete_patients,
		apptEdit: !!can.edit_appointments,
		appointmentsDelete: !!can.delete_appointments,
		reportsWrite: !!can.write_reports,
		reportsDelete: !!can.delete_reports,
		templatesEdit: !!can.edit_templates,
		servicesEdit: !!can.edit_services,
		referralsEdit: !!can.edit_referrals,
		settingsEdit: !!can.edit_settings,
	}
})
export const defaultPage = () => perms.value.pages[0]

/* ---------- cache of the reference lists ---------- */
export const db = reactive({ patients: [], doctors: [], referrals: [], services: [], templates: [] })
// Bumped after an appointment or report changes, so open screens fetch their lists again.
export const apptVersion = ref(0)
export const reportVersion = ref(0)

const mapPatient = (d) => ({
	id: d.name,
	name: d.patient_name,
	mobile: d.mobile,
	age: d.age,
	gender: d.gender,
	address: d.address || '',
	email: d.email || '',
	bloodGroup: d.blood_group || '',
	referredBy: d.referred_by || '',
	referredByName: d.referred_by_name || '',
	createdOn: dateOf(d.creation),
	paymentStatus: d.payment_status || 'Pending',
	paymentMode: d.payment_mode || '',
	services: (d.services || []).map((r) => r.service),
})
const mapDoctor = (d) => ({ id: d.name, name: d.doctor_name, specialty: d.specialty || '', active: d.status === 'Active' })
const mapReferral = (d) => ({
	id: d.name,
	name: d.doctor_name,
	mobile: d.mobile,
	age: d.age || null,
	gender: d.gender || '',
	specialty: d.specialty || '',
	clinic: d.clinic_or_hospital || '',
	email: d.email || '',
	address: d.address || '',
	feePercent: Number(d.referral_percent) || 0,
	active: d.status === 'Active',
})
const mapService = (d) => ({ id: d.name, name: d.service_name, cost: d.cost, gst: Number(d.gst_percent) || 0, description: d.description || '', active: d.status === 'Active' })
const mapTemplate = (d) => ({
	id: d.name,
	name: d.template_name,
	description: d.description || '',
	body: d.body || '',
	active: d.status === 'Enabled',
	layout: d.layout_json ? JSON.parse(d.layout_json) : null,
	modality: d.modality || '',
	isDefault: !!d.is_default,
	revision: d.layout_revision || 1,
})
const mapAppointment = (d) => ({
	id: d.name,
	patientId: d.patient,
	patientName: d.patient_name,
	mobile: d.mobile,
	doctorId: d.doctor,
	doctor: d.doctor_name,
	date: dateOf(d.appointment_date),
	time: timeOf(d.appointment_time),
	reason: d.reason || '',
	status: d.status,
})
const mapReport = (d) => ({
	id: d.name,
	patientId: d.patient,
	patientName: d.patient_name,
	templateId: d.template,
	doctorId: d.doctor,
	doctor: d.doctor_name,
	date: dateOf(d.report_date),
	body: d.body,
	modified: d.modified,
	status: d.authorization_status || 'Draft',
	version: d.report_version || 1,
	authorizedAt: d.authorized_at || '',
	revisedFrom: d.revised_from || '',
	examinationName: d.examination_name || '',
	reportTime: d.report_time || '',
	accessionNumber: d.accession_number || '',
	referringDoctor: d.referring_doctor || '',
	verificationUrl: d.verification_url || '',
})

const FIELDS = {
	patient: ['name', 'patient_name', 'mobile', 'age', 'gender', 'address', 'email', 'blood_group', 'referred_by', 'referred_by_name', 'payment_status', 'payment_mode', 'creation'],
	doctor: ['name', 'doctor_name', 'specialty', 'status'],
	referral: ['name', 'doctor_name', 'mobile', 'age', 'gender', 'specialty', 'clinic_or_hospital', 'email', 'address', 'status', 'referral_percent'],
	service: ['name', 'service_name', 'cost', 'gst_percent', 'description', 'status'],
	template: ['name', 'template_name', 'description', 'body', 'status', 'layout_json', 'modality', 'is_default', 'layout_revision'],
	appointment: ['name', 'patient', 'patient_name', 'mobile', 'doctor', 'doctor_name', 'appointment_date', 'appointment_time', 'reason', 'status'],
	report: ['name', 'patient', 'patient_name', 'template', 'doctor', 'doctor_name', 'report_date', 'authorization_status', 'report_version', 'authorized_at', 'revised_from'],
}

// Lists a role may not read (for example Reception and referral doctors) simply stay empty.
const optional = (promise) => promise.catch(() => [])

export async function loadReference() {
	const [patients, doctors, referrals, services, templates] = await Promise.all([
		api.list('Clinic Patient', { fields: FIELDS.patient, orderBy: 'creation desc' }),
		api.list('Doctor', { fields: FIELDS.doctor, orderBy: 'doctor_name asc' }),
		optional(api.list('Referral Doctor', { fields: FIELDS.referral, orderBy: 'doctor_name asc' })),
		optional(api.list('Clinic Service', { fields: FIELDS.service, orderBy: 'service_name asc' })),
		optional(api.list('Report Template', { fields: FIELDS.template, orderBy: 'template_name asc' })),
	])
	db.patients = patients.map(mapPatient)
	db.doctors = doctors.map(mapDoctor)
	db.referrals = referrals.map(mapReferral)
	db.services = services.map(mapService)
	db.templates = templates.map(mapTemplate)
}

/** Log-in check plus the reference lists. Called once before the app is shown. */
export async function init() {
	me.value = await api.call('clinic_management.api.me')
	await loadReference()
}

const upsert = (list, item) => {
	const i = list.findIndex((x) => x.id === item.id)
	if (i >= 0) list[i] = item
	else list.unshift(item)
	return item
}
const drop = (list, item) => {
	const i = list.findIndex((x) => x.id === item.id)
	if (i >= 0) list.splice(i, 1)
}

export const patientById = (id) => db.patients.find((p) => p.id === id)
export const patientName = (id) => patientById(id)?.name ?? id
export const activeDoctors = () => db.doctors.filter((d) => d.active)
export const templateName = (id) => db.templates.find((t) => t.id === id)?.name ?? id

/* ---------- fetchers ---------- */
export async function fetchAppointments({ from, to, status, order = 'asc', limit = 0 } = {}) {
	const filters = []
	if (from) filters.push(['appointment_date', '>=', from])
	if (to) filters.push(['appointment_date', '<=', to])
	if (status && status !== 'all') filters.push(['status', '=', status])
	const rows = await api.list('Clinic Appointment', {
		fields: FIELDS.appointment,
		filters,
		orderBy: `appointment_date ${order}, appointment_time ${order}`,
		limit,
	})
	return rows.map(mapAppointment)
}

export async function fetchReports({ from, to, limit = 0 } = {}) {
	const filters = []
	if (from) filters.push(['report_date', '>=', from])
	if (to) filters.push(['report_date', '<=', to])
	const rows = await api.list('Clinic Report', { fields: FIELDS.report, filters, orderBy: 'report_date desc, creation desc', limit })
	return rows.map(mapReport)
}

export const fetchReport = async (id) => mapReport(await api.get('Clinic Report', id))

/** A patient's appointments and (if the user may see reports) reports. `reports` is null otherwise. */
export async function fetchPatientHistory(patientId) {
	const h = await api.call('clinic_management.api.patient_history', { patient: patientId })
	return {
		appointments: h.appointments.map((a) =>
			mapAppointment({ ...a, patient: patientId, patient_name: patientName(patientId) }),
		),
		reports: h.reports ? h.reports.map((r) => mapReport({ ...r, patient: patientId, patient_name: patientName(patientId) })) : null,
	}
}

/** Free and taken time slots for a doctor on a date, from the clinic opening hours in Clinic Settings. */
export const fetchSlots = (doctorId, date) => api.call('clinic_management.api.available_slots', { doctor: doctorId, date })

/** Every number on the Analytics screen and the summary reports comes from this one call. */
export const fetchAnalytics = (from, to) => api.call('clinic_management.analytics.summary', { from_date: from, to_date: to })

/** The report text a template gives for a patient (filled in on the server). */
export const renderReportText = (template, patient, doctor, date, context = {}) =>
	api.call('clinic_management.api.render_report', { template, patient: patient || undefined, doctor: doctor || undefined, report_date: date, ...context })

/* ---------- report templates ---------- */
export const TEMPLATE_VARIABLES = [
	{ key: 'patient_name', label: 'Patient name', sample: 'Ananya Reddy' },
	{ key: 'patient_id', label: 'Patient ID', sample: 'PAT-00004' },
	{ key: 'age', label: 'Age', sample: '34' },
	{ key: 'gender', label: 'Gender', sample: 'Female' },
	{ key: 'mobile', label: 'Mobile', sample: '9000012345' },
	{ key: 'blood_group', label: 'Blood group', sample: 'B+' },
	{ key: 'address', label: 'Address', sample: '12, Green Park' },
	{ key: 'doctor', label: 'Doctor', sample: 'Dr. Meera Shah' },
	{ key: 'date', label: 'Report date', sample: '24 Oct 2026' },
	{ key: 'clinic', label: 'Clinic name', sample: 'City Care Clinic' },
	...[
		['report_date','Report date','17 Nov 2026'],['report_time','Examination time','10:30'],['referring_doctor','Referring doctor','Dr. Arjun Rao'],['examination_name','Examination name','Ultrasound Abdomen'],['accession_number','Accession number','ACC-2026-0042'],['report_number','Report number','SAMPLE-001'],['doctor_name','Doctor name','Dr. Meera Shah'],['doctor_registration','Registration number','Reg. 12345 (sample)'],['doctor_qualifications','Qualifications','MD, DNB (Radiology)'],['doctor_designation','Designation','Consultant Radiologist'],['clinic_name','Clinic name','City Care Clinic'],['clinic_address','Clinic address','12, Green Park, New Delhi'],['clinic_phone','Clinic phone','011 2345 6789'],['clinic_email','Clinic email','reports@example.org'],['page_number','Page number','1'],['total_pages','Total pages','1'],['verification_url','Verification URL','https://example.org/report/SAMPLE-001'],
	].map(([key,label,sample]) => ({key,label,sample})),
]
const VAR_PATTERN = /\{\{\s*([A-Za-z_]\w*)\s*\}\}/g
// Fills {{ variables }} for the template preview. The real fill-in happens on the server.
export const renderTemplate = (body, values) =>
	String(body ?? '').replace(VAR_PATTERN, (_, key) => String(values[key] ?? ''))
export const sampleValues = () => {
	const values = Object.fromEntries(TEMPLATE_VARIABLES.map((v) => [v.key, v.sample])), clinic = printInfo.value
	return { ...values, date: fmtDate(todayIso), report_date: fmtDate(todayIso), clinic: clinic.name || values.clinic, clinic_name: clinic.name || values.clinic_name, clinic_address: clinic.name ? clinic.address || '' : values.clinic_address, clinic_phone: clinic.name ? clinic.phone || '' : values.clinic_phone, clinic_email: clinic.name ? clinic.email || '' : values.clinic_email }
}

export const templateNameError = (value, selfId) => {
	const name = String(value).trim()
	if (name.length < 2) return 'Enter the template name.'
	if (db.templates.some((t) => t.id !== selfId && t.name.toLowerCase() === name.toLowerCase())) return 'A template with this name already exists.'
	return null
}
export const templateBodyError = (value) => {
	const body = String(value ?? '')
	if (!body.replace(/<[^>]*>/g, '').replace(/&nbsp;/g, ' ').trim()) return 'Write the template body.'
	const known = new Set(TEMPLATE_VARIABLES.map((v) => v.key))
	const unknown = [...new Set([...body.matchAll(VAR_PATTERN)].map((m) => m[1]).filter((k) => !known.has(k)))]
	return unknown.length ? `Unknown variable${unknown.length > 1 ? 's' : ''}: ${unknown.map((k) => `{{ ${k} }}`).join(', ')}` : null
}
export async function saveTemplate(v, existing) {
	const data = { template_name: v.name.trim(), description: (v.description || '').trim(), body: v.body, status: v.status === 'Disabled' ? 'Disabled' : 'Enabled', modality: v.modality || '', is_default: v.isDefault ? 1 : 0, layout_json: v.useClinicLayout ? '' : JSON.stringify(v.layout) }
	const doc = existing ? await api.update('Report Template', existing.id, data) : await api.insert('Report Template', data)
	const result = upsert(db.templates, mapTemplate(doc))
	if (result.isDefault) for (const t of db.templates) if (t.id !== result.id && t.modality === result.modality) t.isDefault = false
	return result
}
export async function toggleTemplate(t) {
	const doc = await api.update('Report Template', t.id, { status: t.active ? 'Disabled' : 'Enabled', is_default: t.active ? 0 : t.isDefault ? 1 : 0 })
	return upsert(db.templates, mapTemplate(doc))
}
export async function duplicateTemplate(t) {
	const name = await api.call('clinic_management.api.duplicate_template', { template: t.id }, { post: true })
	return upsert(db.templates, mapTemplate(await api.get('Report Template', name)))
}
export async function deleteTemplate(t) {
	await api.remove('Report Template', t.id)
	drop(db.templates, t)
}

/* ---------- patients ---------- */
export const BLOOD_GROUPS = ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-']
// Same clean-up as the server: spaces, dashes and a +91 / 91 / 0 prefix are ignored.
const normalizeMobile = (value) => {
	let digits = String(value ?? '').replace(/\D/g, '')
	if (digits.length === 12 && digits.startsWith('91')) digits = digits.slice(2)
	else if (digits.length === 11 && digits.startsWith('0')) digits = digits.slice(1)
	return digits
}
const MOBILE_HELP = 'Enter a valid 10-digit Indian mobile number (starts with 6, 7, 8 or 9).'
export const mobileError = (value, selfId) => {
	const mobile = normalizeMobile(value)
	if (!/^[6-9]\d{9}$/.test(mobile)) return MOBILE_HELP
	if (db.patients.some((p) => p.mobile === mobile && p.id !== selfId)) return 'A patient with this mobile number already exists.'
	return null
}
export const ageError = (value) => {
	const age = Number(value)
	return Number.isInteger(age) && age >= 0 && age <= 120 ? null : 'Enter a valid age between 0 and 120.'
}
export const patientNameError = (value) => (String(value).trim().length < 2 ? "Enter the patient's full name." : null)
export const emailError = (value) => {
	const email = String(value ?? '').trim()
	return email === '' || /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email) ? null : 'Enter a valid email address.'
}

export async function savePatient(v, existing) {
	const data = {
		patient_name: v.name.trim(),
		mobile: normalizeMobile(v.mobile),
		age: Number(v.age),
		gender: v.gender,
		address: (v.address || '').trim(),
		email: (v.email || '').trim(),
		blood_group: v.bloodGroup || '',
		referred_by: v.referredBy || null,
		services: (v.services || []).map((service) => ({ service })),
		payment_status: v.paymentStatus === 'Paid' ? 'Paid' : 'Pending',
		payment_mode: v.paymentStatus === 'Paid' ? v.paymentMode : '',
	}
	const doc = existing ? await api.update('Clinic Patient', existing.id, data) : await api.insert('Clinic Patient', data)
	return upsert(db.patients, mapPatient(doc))
}

export async function deletePatient(patient) {
	const result = await api.call('clinic_management.api.delete_patient', { patient: patient.id }, { post: true })
	if (result?.deleted !== patient.id) throw new Error('The server did not confirm patient deletion. Refresh and try again.')
	drop(db.patients, patient)
	apptVersion.value++
	reportVersion.value++
	return result
}

/** The list call does not return child rows, so the services of one patient are read here. */
export async function fetchPatientServices(id) {
	return (await api.get('Clinic Patient', id)).services?.map((r) => r.service) ?? []
}

/* ---------- appointments ---------- */
export const STATUSES = ['Scheduled', 'Confirmed', 'Completed', 'Cancelled', 'No-show']

export async function saveAppointment(v, existing) {
	const data = {
		patient: v.patient,
		doctor: v.doctor,
		appointment_date: v.date,
		appointment_time: v.time,
		reason: (v.reason || '').trim() || 'General check-up',
	}
	const doc = existing ? await api.update('Clinic Appointment', existing.id, data) : await api.insert('Clinic Appointment', data)
	apptVersion.value++
	return mapAppointment(doc)
}
export async function setApptStatus(a, status) {
	await api.call('clinic_management.api.set_appointment_status', { appointment: a.id, status }, { post: true })
	a.status = status
	apptVersion.value++
}
export const confirmAppt = (a) => setApptStatus(a, 'Confirmed')
export const noShowAppt = (a) => setApptStatus(a, 'No-show')
export const cancelAppt = (a) => setApptStatus(a, 'Cancelled')
export const completeAppt = (a) => setApptStatus(a, 'Completed')
export async function deleteAppointment(a) {
	const result = await api.call('clinic_management.api.delete_appointment', { appointment: a.id }, { post: true })
	if (result?.deleted !== a.id) throw new Error('The server did not confirm appointment deletion. Refresh and try again.')
	apptVersion.value++
}

/* ---------- patient reports ---------- */
export const reportError = (v) => {
	if (!v.patient) return 'Choose the patient this report is for.'
	if (!v.template) return 'Choose a template.'
	if (!v.doctor) return 'Choose the doctor.'
	if (!String(v.body ?? '').replace(/<[^>]*>/g, '').replace(/&nbsp;/g, ' ').trim()) return 'The report is empty.'
	return null
}
export async function saveReport(v, existing) {
	const error = reportError(v)
	if (error) throw new Error(error)
	const data = { patient: v.patient, template: v.template, doctor: v.doctor, report_date: v.date, body: v.body.trim(), examination_name: v.examinationName || '', report_time: v.reportTime || '', accession_number: v.accessionNumber || '', referring_doctor: v.referringDoctor || '', verification_url: v.verificationUrl || '' }
	const doc = existing ? await api.update('Clinic Report', existing.id, data) : await api.insert('Clinic Report', data)
	reportVersion.value++
	return mapReport(doc)
}
export async function deleteReport(r) {
	const result = await api.call('clinic_management.api.delete_report', { report: r.id }, { post: true })
	if (result?.deleted !== r.id) throw new Error('The server did not confirm report deletion. Refresh and try again.')
	reportVersion.value++
}

/* ---------- services and cost ---------- */
export const formatCost = (n) => `₹${Number(n).toLocaleString('en-IN', { minimumFractionDigits: 0, maximumFractionDigits: 2 })}`
export const serviceNameError = (value, selfId) => {
	const name = String(value).trim()
	if (name.length < 2) return 'Enter the service name.'
	if (db.services.some((s) => s.id !== selfId && s.name.toLowerCase() === name.toLowerCase())) return 'A service with this name already exists.'
	return null
}
export const costError = (value) => {
	const text = String(value).replace(/[,\s₹]/g, '')
	if (text === '' || !/^\d+(\.\d{1,2})?$/.test(text)) return 'Enter an amount in rupees, for example 1500 or 1500.50.'
	if (Number(text) > 10000000) return 'Amount is too large.'
	return null
}
/** Percent fields (GST, referral fee): empty means 0, otherwise 0 to 100 with up to 2 decimals. */
export const percentError = (value) => {
	const text = String(value ?? '').trim()
	if (text === '') return null
	if (!/^\d+(\.\d{1,2})?$/.test(text) || Number(text) > 100) return 'Enter a percentage between 0 and 100.'
	return null
}
const toPercent = (value) => Number(String(value ?? '').trim() || 0)

/** Bill for a set of service ids: subtotal, GST per the services, and the referral fee (percent of subtotal). */
export function billFor(serviceIds, referralId) {
	const lines = serviceIds
		.map((id) => db.services.find((s) => s.id === id))
		.filter(Boolean)
		.map((s) => ({ id: s.id, name: s.name, cost: s.cost, gstPercent: s.gst, gst: (s.cost * s.gst) / 100 }))
	const subtotal = lines.reduce((n, l) => n + l.cost, 0)
	const gst = lines.reduce((n, l) => n + l.gst, 0)
	const referral = referralId ? db.referrals.find((r) => r.id === referralId) : null
	const feePercent = referral?.feePercent ?? 0
	const fee = (subtotal * feePercent) / 100
	const round = (n) => Math.round(n * 100) / 100
	return { lines, subtotal: round(subtotal), gst: round(gst), feePercent, fee: round(fee), referralName: referral?.name ?? '', total: round(subtotal + gst + fee) }
}

export async function saveService(v, existing) {
	const data = {
		gst_percent: toPercent(v.gst),
		service_name: v.name.trim(),
		cost: Number(String(v.cost).replace(/[,\s₹]/g, '')),
		description: (v.description || '').trim(),
		status: v.status === 'Inactive' ? 'Inactive' : 'Active',
	}
	const doc = existing ? await api.update('Clinic Service', existing.id, data) : await api.insert('Clinic Service', data)
	return upsert(db.services, mapService(doc))
}
export async function toggleService(s) {
	const doc = await api.update('Clinic Service', s.id, { status: s.active ? 'Inactive' : 'Active' })
	return upsert(db.services, mapService(doc))
}
export async function deleteService(s) {
	await api.remove('Clinic Service', s.id)
	drop(db.services, s)
}

/* ---------- referral doctors ---------- */
export const referralNameError = (value) => (String(value).trim().length < 2 ? "Enter the doctor's name." : null)
export const referralMobileError = (value, selfId) => {
	const mobile = normalizeMobile(value)
	if (!/^[6-9]\d{9}$/.test(mobile)) return MOBILE_HELP
	if (db.referrals.some((r) => r.id !== selfId && r.mobile === mobile)) return 'A referral doctor with this mobile number already exists.'
	return null
}
export const referralAgeError = (value) => {
	if (String(value).trim() === '') return null // age is optional
	const age = Number(value)
	return Number.isInteger(age) && age >= 18 && age <= 100 ? null : 'Enter an age between 18 and 100, or leave it empty.'
}
export const referralEmailError = (value) => {
	const email = String(value).trim()
	return email === '' || /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email) ? null : 'Enter a valid email address.'
}
export async function saveReferral(v, existing) {
	const data = {
		doctor_name: v.name.trim(),
		mobile: normalizeMobile(v.mobile),
		age: String(v.age ?? '').trim() === '' ? null : Number(v.age),
		gender: v.gender,
		specialty: (v.specialty || '').trim(),
		clinic_or_hospital: (v.clinic || '').trim(),
		email: (v.email || '').trim(),
		address: (v.address || '').trim(),
		referral_percent: toPercent(v.feePercent),
		status: v.status === 'Inactive' ? 'Inactive' : 'Active',
	}
	const doc = existing ? await api.update('Referral Doctor', existing.id, data) : await api.insert('Referral Doctor', data)
	return upsert(db.referrals, mapReferral(doc))
}
export async function toggleReferral(r) {
	const doc = await api.update('Referral Doctor', r.id, { status: r.active ? 'Inactive' : 'Active' })
	return upsert(db.referrals, mapReferral(doc))
}
export async function deleteReferral(r) {
	await api.remove('Referral Doctor', r.id)
	drop(db.referrals, r)
}

/* ---------- clinic settings (name, contact, logo, report header and footer) ---------- */
export const fetchSettings = () => api.get('Clinic Settings', 'Clinic Settings')
export const uploadLogo = (file) => api.upload(file)
export async function saveReportLayout(v) {
	await api.update('Clinic Settings', 'Clinic Settings', {
		report_layout: JSON.stringify(v),
	})
	me.value = await api.call('clinic_management.api.me')
}

export const fetchTemplateVersions = (doctype, name) => api.call('clinic_management.report_layout.versions', { doctype, name })
export async function restoreTemplateVersion(doctype, name, revision) {
	const doc = await api.call('clinic_management.report_layout.restore', { doctype, name, revision }, { post: true })
	if (doctype === 'Report Template') return upsert(db.templates, mapTemplate(doc))
	me.value = await api.call('clinic_management.api.me'); return doc
}
export const authorizeReport = (report, password, modified) => api.call('clinic_management.authorization.sign_report', { report, password, modified }, { post: true })
export const amendReport = (report, reason) => api.call('clinic_management.authorization.amend_report', { report, reason }, { post: true })
export async function saveSettings(v) {
	await api.update('Clinic Settings', 'Clinic Settings', {
		clinic_name: v.name.trim(),
		clinic_phone: v.phone.trim(),
		clinic_email: v.email.trim(),
		clinic_address: v.address.trim(),
		logo: v.logo || '',
	})
	// Reload who-am-I so the sidebar name and the report letterhead show the new values.
	me.value = await api.call('clinic_management.api.me')
}

/* ---------- display helpers ---------- */
const BADGE = { Completed: 'green', Confirmed: 'green', Scheduled: 'blue', Cancelled: 'amber', 'No-show': 'red' }
export const badgeTheme = (status) => BADGE[status] ?? 'gray'
export const pct = (a, b) => (b ? Math.round((a / b) * 100) : null)

/** Message from a thrown error, for toasts. */
export const errorText = (e) => (e instanceof Error ? e.message : String(e))
