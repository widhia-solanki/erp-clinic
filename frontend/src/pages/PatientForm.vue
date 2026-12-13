<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { onBeforeRouteLeave, useRoute, useRouter } from 'vue-router'
import { Avatar, Badge, Breadcrumbs, Button, FormControl, Icon, PageHeader, dialog, toast } from 'frappe-ui'
import { List, ListCell, ListHeader, ListHeaderCell, ListRow, ListRows } from 'frappe-ui/list'
import EmptyState from '../components/EmptyState.vue'
import PageBody from '../components/PageBody.vue'
import ReportWriter from '../components/ReportWriter.vue'
import TableScroll from '../components/TableScroll.vue'
import { bookAppointment } from '../lib/forms'
import { printStoredReport } from '../lib/printReport'
import {
	BLOOD_GROUPS, ageError, apptVersion, badgeTheme, billFor, db, deleteAppointment, deletePatient, deleteReport, emailError, errorText, fetchPatientHistory, fetchPatientServices, fmtDate, fmtTime, formatCost, mobileError,
	patientById, patientNameError, perms, reportVersion, savePatient, templateName, todayIso,
} from '../lib/store'

const route = useRoute()
const router = useRouter()

const isNew = computed(() => route.name === 'patient-new')
const patient = computed(() => (isNew.value ? null : patientById(route.params.id)))
const notFound = computed(() => !isNew.value && !patient.value)
const readOnly = computed(() => !perms.value.patientsEdit)

// The select controls need a real value for "none", so '' is stored as 'none' while editing.
const NONE = 'none'
const blank = () => ({ name: '', mobile: '', age: '', gender: 'Male', bloodGroup: NONE, email: '', address: '', referredBy: NONE, services: [], paymentStatus: 'Pending', paymentMode: 'Cash' })
const fromPatient = (p) => ({
	name: p.name,
	mobile: p.mobile,
	age: String(p.age),
	gender: p.gender,
	bloodGroup: p.bloodGroup || NONE,
	email: p.email || '',
	address: p.address || '',
	referredBy: p.referredBy || NONE,
	services: [...(p.services || [])],
	paymentStatus: p.paymentStatus || 'Pending',
	paymentMode: p.paymentMode || 'Cash',
})

const form = reactive(blank())
const baseline = ref(JSON.stringify(blank()))
const submitted = ref(false)
let deletingPatient = false

function load() {
	Object.assign(form, patient.value ? fromPatient(patient.value) : blank())
	baseline.value = JSON.stringify(form)
	submitted.value = false
}
watch(() => [route.name, route.params.id], load, { immediate: true })
// Existing patients: read their services from the server and treat them as the saved state.
watch(
	() => patient.value?.id,
	async (id) => {
		if (!id) return
		try {
			const services = await fetchPatientServices(id)
			if (patient.value?.id !== id) return
			const wasClean = JSON.stringify(form) === baseline.value
			form.services = services
			if (wasClean) baseline.value = JSON.stringify(form)
		} catch (e) {
			toast.error(errorText(e))
		}
	},
	{ immediate: true },
)
const pickedService = ref(NONE)
const serviceOptions = computed(() => [
	{ label: 'Select a service to add', value: NONE },
	...db.services
		.filter((s) => s.active && !form.services.includes(s.id))
		.sort((a, b) => a.name.localeCompare(b.name))
		.map((s) => ({ label: `${s.name} (${formatCost(s.cost)}${s.gst ? ` + ${s.gst}% GST` : ''})`, value: s.id })),
])
const addService = (id) => {
	if (id && id !== NONE && !form.services.includes(id)) form.services = [...form.services, id]
	pickedService.value = NONE
}
const removeService = (id) => {
	form.services = form.services.filter((s) => s !== id)
}
// Total = services + GST + the referral doctor's percentage of the services total.
const bill = computed(() => billFor(form.services, form.referredBy === NONE ? '' : form.referredBy))
const paymentStatusOptions = ['Pending', 'Paid'].map((v) => ({ label: v, value: v }))
const paymentModeOptions = ['Cash', 'Online'].map((v) => ({ label: v, value: v }))

const dirty = computed(() => JSON.stringify(form) !== baseline.value)
const initial = computed(() => JSON.parse(baseline.value))

// Validation. An error shows once the field was edited or after the first Save attempt.
const rules = {
	name: (v) => patientNameError(v),
	mobile: (v) => mobileError(v, patient.value?.id),
	age: (v) => (String(v).trim() === '' ? 'Enter the age.' : ageError(v)),
	email: (v) => emailError(v),
}
const errors = computed(() =>
	Object.fromEntries(Object.entries(rules).map(([k, fn]) => [k, fn(form[k])])),
)
const shown = (k) => ((submitted.value || form[k] !== initial.value[k]) && errors.value[k]) || undefined
const valid = computed(() => Object.values(errors.value).every((e) => !e))

const submitting = ref(false)
async function save() {
	submitted.value = true
	if (!valid.value) {
		toast.error('Please fix the highlighted fields')
		return
	}
	const values = {
		...form,
		bloodGroup: form.bloodGroup === NONE ? '' : form.bloodGroup,
		referredBy: form.referredBy === NONE ? '' : form.referredBy,
	}
	submitting.value = true
	try {
		const saved = await savePatient(values, patient.value)
		if (isNew.value) {
			baseline.value = JSON.stringify(form) // not dirty any more, so leaving does not prompt
			toast.success('Patient registered')
			router.replace({ name: 'patient', params: { id: saved.id } })
		} else {
			toast.success('Patient updated')
			load()
		}
	} catch (e) {
		toast.error(errorText(e)) // for example a duplicate mobile number found by the server
	} finally {
		submitting.value = false
	}
}
const discard = () => load()

function confirmPatientDelete() {
	const current = patient.value
	if (!current) return
	dialog.danger({
		title: 'Permanently delete patient?',
		message: `Delete ${current.name} (${current.id})? Patient service and payment details will be removed. Delete appointments and reports individually first; a patient with linked records cannot be deleted.`,
		onConfirm: async () => {
			deletingPatient = true
			try {
				await deletePatient(current)
				baseline.value = JSON.stringify(form)
				toast.success('Patient deleted')
				await router.replace({ name: 'patients' })
			} catch (e) {
				deletingPatient = false
				const message = errorText(e)
				toast.error(
					message.startsWith("Delete this patient's")
						? 'Delete the linked appointments and reports below first, then delete this patient.'
						: message,
				)
			}
		},
	})
}

function confirmAppointmentDelete(appointment) {
	dialog.danger({
		title: 'Permanently delete appointment?',
		message: `Delete ${patient.value?.name}'s appointment on ${fmtDate(appointment.date)} at ${fmtTime(appointment.time)}? This cannot be undone.`,
		confirmLabel: 'Delete appointment',
		cancelLabel: 'Keep appointment',
		onConfirm: async () => {
			try {
				await deleteAppointment(appointment)
				toast.success('Appointment deleted')
			} catch (e) {
				toast.error(errorText(e))
			}
		},
	})
}

function confirmReportDelete(report) {
	dialog.danger({
		title: 'Permanently delete report?',
		message: `Delete ${patient.value?.name}'s report dated ${fmtDate(report.date)}? This cannot be undone.`,
		confirmLabel: 'Delete report',
		cancelLabel: 'Keep report',
		onConfirm: async () => {
			try {
				await deleteReport(report)
				toast.success('Report deleted')
			} catch (e) {
				toast.error(errorText(e))
			}
		},
	})
}

onBeforeRouteLeave(() => {
	if (deletingPatient) return true
	if (!readOnly.value && dirty.value) return window.confirm('You have unsaved changes. Leave without saving?')
})

const genderOptions = ['Male', 'Female', 'Other'].map((g) => ({ label: g, value: g }))
const bloodOptions = [{ label: 'Not known', value: NONE }, ...BLOOD_GROUPS.map((b) => ({ label: b, value: b }))]
const referralOptions = computed(() => {
	const options = db.referrals
		.filter((r) => r.active || r.id === initial.value.referredBy)
		.sort((a, b) => a.name.localeCompare(b.name))
		.map((r) => ({ label: r.specialty ? `${r.name} (${r.specialty})` : r.name, value: r.id }))
	// A login that cannot read referral doctors (Reception) still sees the current one.
	const current = patient.value?.referredBy
	if (current && !options.some((o) => o.value === current)) options.push({ label: patient.value.referredByName || current, value: current })
	return [{ label: 'Walk-in / none', value: NONE }, ...options]
})

// Patient history, read from the database (existing patients only).
const history = ref({ appointments: [], reports: null })
const historyError = ref('')
let historyRequest = 0
async function loadHistory() {
	const id = patient.value?.id
	if (!id) {
		history.value = { appointments: [], reports: null }
		return
	}
	const mine = ++historyRequest
	try {
		const result = await fetchPatientHistory(id)
		if (mine === historyRequest) {
			history.value = result
			historyError.value = ''
		}
	} catch (e) {
		if (mine === historyRequest) historyError.value = errorText(e)
	}
}
watch(() => [patient.value?.id, apptVersion.value, reportVersion.value], loadHistory, { immediate: true })

const appts = computed(() => history.value.appointments)
const nextAppt = computed(() =>
	appts.value
		.filter((a) => a.date >= todayIso && ['Scheduled', 'Confirmed'].includes(a.status))
		.sort((a, b) => (a.date + a.time < b.date + b.time ? -1 : 1))[0],
)
const referrer = computed(() => (patient.value?.referredBy ? { name: patient.value.referredByName || patient.value.referredBy } : null))

// Reports written for this patient (Owner and Doctor only; Reception never sees them).
const canReport = computed(() => !!patient.value && perms.value.reportsWrite)
const canViewReports = computed(() => !!patient.value && (perms.value.reportsWrite || perms.value.reportsDelete))
const reports = computed(() => history.value.reports ?? [])
const writerOpen = ref(false)
const editingReport = ref(null)
const writeReport = (report = null) => {
	editingReport.value = report
	writerOpen.value = true
}

const crumbs = computed(() => [
	{ label: 'Patients', route: { name: 'patients' } },
	{ label: isNew.value ? 'New patient' : patient.value?.name ?? 'Not found' },
])
</script>

<template>
	<PageHeader>
		<Breadcrumbs :items="crumbs" />
		<div v-if="!notFound && (!readOnly || (patient && perms.patientsDelete))" class="flex items-center gap-2">
			<Button v-if="patient && perms.patientsDelete" variant="outline" theme="red" icon-left="lucide-trash-2" label="Delete patient" @click="confirmPatientDelete" />
			<Button v-if="!readOnly && dirty" variant="ghost" label="Discard" @click="discard" />
			<Button v-if="!readOnly" variant="solid" icon-left="lucide-save" :label="isNew ? 'Register patient' : 'Save changes'" :disabled="(!isNew && !dirty) || submitting" :loading="submitting" @click="save" />
		</div>
		<Button
			v-else-if="!notFound && perms.apptEdit"
			variant="solid"
			icon-left="lucide-calendar-plus"
			label="Book appointment"
			@click="bookAppointment(null, patient.id)"
		/>
	</PageHeader>

	<PageBody v-if="notFound">
		<EmptyState icon="lucide-user-x" title="Patient not found" description="This patient may have been removed, or the link is wrong.">
			<Button label="Back to patients" @click="router.push({ name: 'patients' })" />
		</EmptyState>
	</PageBody>

	<PageBody v-else-if="isNew && readOnly">
		<EmptyState icon="lucide-lock" title="Your login can’t register patients" description="Ask the clinic owner to give your login the Owner or Reception role.">
			<Button label="Back to patients" @click="router.push({ name: 'patients' })" />
		</EmptyState>
	</PageBody>

	<PageBody v-else>
		<div class="grid grid-cols-1 gap-6 lg:grid-cols-3">
			<form class="space-y-6 lg:col-span-2" novalidate @submit.prevent="save">
				<section class="space-y-4 rounded-lg border border-outline-gray-1 p-5">
					<h2 class="flex items-center gap-2 text-lg-semibold text-ink-gray-9"><Icon name="lucide-user" class="size-4 text-ink-gray-6" /> Personal details</h2>
					<FormControl v-model="form.name" label="Full name" required :disabled="readOnly" :error="shown('name')" placeholder="For example Ananya Reddy" />
					<div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
						<FormControl v-model="form.mobile" label="Mobile" required :disabled="readOnly" :error="shown('mobile')" description="10 digits. Used for quick search and WhatsApp." placeholder="9000012345" />
						<FormControl v-model="form.age" label="Age" required :disabled="readOnly" :error="shown('age')" description="In years." />
						<FormControl v-model="form.gender" type="select" label="Gender" :options="genderOptions" :disabled="readOnly" />
						<FormControl v-model="form.bloodGroup" type="select" label="Blood group" :options="bloodOptions" :disabled="readOnly" />
					</div>
				</section>

				<section class="space-y-4 rounded-lg border border-outline-gray-1 p-5">
					<h2 class="flex items-center gap-2 text-lg-semibold text-ink-gray-9"><Icon name="lucide-map-pin" class="size-4 text-ink-gray-6" /> Contact</h2>
					<FormControl v-model="form.email" label="Email" :disabled="readOnly" :error="shown('email')" placeholder="Optional" />
					<FormControl v-model="form.address" type="textarea" label="Address" :disabled="readOnly" :rows="3" />
				</section>

				<section class="space-y-3 rounded-lg border border-outline-gray-1 p-5">
					<h2 class="flex items-center gap-2 text-lg-semibold text-ink-gray-9"><Icon name="lucide-stethoscope" class="size-4 text-ink-gray-6" /> Services</h2>
					<p class="text-p-sm text-ink-gray-5">Choose each service the patient has brought.</p>
					<FormControl
						v-if="!readOnly"
						v-model="pickedService"
						type="select"
						label="Add service"
						:options="serviceOptions"
						@update:model-value="addService"
					/>
					<p v-if="!db.services.length" class="text-p-sm text-ink-gray-5">No services yet. The owner can add them under Service and Cost.</p>
					<ul v-if="bill.lines.length" class="divide-y divide-outline-gray-1 rounded-md border border-outline-gray-1 text-p-base">
						<li v-for="l in bill.lines" :key="l.id" class="flex items-center justify-between gap-3 px-3 py-2">
							<span class="min-w-0 truncate text-ink-gray-8">{{ l.name }}</span>
							<span class="flex items-center gap-2 tabular-nums">
								{{ formatCost(l.cost) }}<span v-if="l.gstPercent" class="text-p-sm text-ink-gray-5">+ {{ l.gstPercent }}% GST</span>
								<Button v-if="!readOnly" size="sm" variant="ghost" icon="lucide-x" :aria-label="`Remove ${l.name}`" @click="removeService(l.id)" />
							</span>
						</li>
					</ul>
					<dl v-if="bill.lines.length" class="space-y-1 text-p-base">
						<div class="flex justify-between gap-3"><dt class="text-ink-gray-5">Services</dt><dd class="tabular-nums">{{ formatCost(bill.subtotal) }}</dd></div>
						<div class="flex justify-between gap-3"><dt class="text-ink-gray-5">GST / tax</dt><dd class="tabular-nums">{{ formatCost(bill.gst) }}</dd></div>
						<div v-if="bill.feePercent" class="flex justify-between gap-3">
							<dt class="text-ink-gray-5">Referral fee ({{ bill.feePercent }}% to {{ bill.referralName }})</dt>
							<dd class="tabular-nums">{{ formatCost(bill.fee) }}</dd>
						</div>
						<div class="flex justify-between gap-3 border-t border-outline-gray-1 pt-2 text-lg-semibold text-ink-gray-9"><dt>Total cost</dt><dd class="tabular-nums">{{ formatCost(bill.total) }}</dd></div>
					</dl>
					<div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
						<FormControl v-model="form.paymentStatus" type="select" label="Payment status" :options="paymentStatusOptions" :disabled="readOnly" />
						<FormControl v-if="form.paymentStatus === 'Paid'" v-model="form.paymentMode" type="select" label="Mode of payment" :options="paymentModeOptions" :disabled="readOnly" />
					</div>
				</section>

				<section class="space-y-4 rounded-lg border border-outline-gray-1 p-5">
					<h2 class="flex items-center gap-2 text-lg-semibold text-ink-gray-9"><Icon name="lucide-user-plus" class="size-4 text-ink-gray-6" /> Referral</h2>
					<FormControl v-model="form.referredBy" type="select" label="Referred by" :options="referralOptions" :disabled="readOnly" description="The referral doctor who sent this patient, if any." />
				</section>

				<p v-if="readOnly" class="flex items-center gap-1.5 text-p-sm text-ink-gray-5">
					<Icon name="lucide-info" class="size-4" /> Your login can view this patient but not edit the details.
				</p>
				<!-- Enter inside a field submits the form. -->
				<button type="submit" class="hidden" tabindex="-1" aria-hidden="true" />
			</form>

			<aside class="space-y-4">
				<div class="rounded-lg border border-outline-gray-1 p-5">
					<div class="flex items-center gap-3">
						<Avatar :label="form.name || '?'" size="2xl" theme="blue" />
						<div class="min-w-0">
							<p class="truncate text-lg-semibold text-ink-gray-9">{{ form.name || 'New patient' }}</p>
							<p class="text-p-sm text-ink-gray-5">{{ patient ? patient.id : 'ID is assigned on save' }}</p>
						</div>
					</div>
					<dl v-if="patient" class="mt-4 space-y-3 text-p-base">
						<div class="flex justify-between gap-3"><dt class="text-ink-gray-5">Registered</dt><dd>{{ fmtDate(patient.createdOn) }}</dd></div>
						<div class="flex justify-between gap-3">
							<dt class="text-ink-gray-5">Next appointment</dt>
							<dd class="text-right">{{ nextAppt ? `${nextAppt.date === todayIso ? 'Today' : fmtDate(nextAppt.date)}, ${fmtTime(nextAppt.time)}` : 'None booked' }}</dd>
						</div>
						<div v-if="referrer" class="flex justify-between gap-3"><dt class="text-ink-gray-5">Referred by</dt><dd class="text-right">{{ referrer.name }}</dd></div>
					</dl>
					<Button
						v-if="patient && perms.apptEdit"
						class="mt-4 w-full"
						icon-left="lucide-calendar-plus"
						label="Book appointment"
						@click="bookAppointment(null, patient.id)"
					/>
					<Button
						v-if="canReport"
						class="w-full"
						:class="perms.apptEdit ? 'mt-2' : 'mt-4'"
						icon-left="lucide-file-pen-line"
						label="Write report"
						@click="writeReport()"
					/>
				</div>
			</aside>
		</div>

		<template v-if="patient">
			<section class="space-y-3">
				<h2 class="text-lg-semibold text-ink-gray-9">Appointments</h2>
				<EmptyState v-if="!appts.length" icon="lucide-calendar-x" title="No appointments yet" description="Booked appointments for this patient will show here." />
				<TableScroll v-else min-width="44rem">
					<List :columns="perms.appointmentsDelete ? ['8rem', '6rem', '10rem', 'minmax(0,1fr)', '6.5rem', '3rem'] : ['8rem', '6rem', '10rem', 'minmax(0,1fr)', '6.5rem']">
						<ListHeader>
							<ListHeaderCell>Date</ListHeaderCell>
							<ListHeaderCell>Time</ListHeaderCell>
							<ListHeaderCell>Doctor</ListHeaderCell>
							<ListHeaderCell>Reason</ListHeaderCell>
							<ListHeaderCell>Status</ListHeaderCell>
							<ListHeaderCell v-if="perms.appointmentsDelete" />
						</ListHeader>
						<ListRows :items="appts" row-key="id" v-slot="{ item: a, value }">
							<ListRow :value="value">
								<ListCell>{{ a.date === todayIso ? 'Today' : fmtDate(a.date) }}</ListCell>
								<ListCell>{{ fmtTime(a.time) }}</ListCell>
								<ListCell>{{ a.doctor }}</ListCell>
								<ListCell><span class="truncate text-ink-gray-6">{{ a.reason }}</span></ListCell>
								<ListCell><Badge :theme="badgeTheme(a.status)" :label="a.status" /></ListCell>
								<ListCell v-if="perms.appointmentsDelete" class="justify-end">
									<Button size="sm" variant="ghost" icon="lucide-trash-2" tooltip="Delete appointment" :aria-label="`Delete appointment on ${fmtDate(a.date)} at ${fmtTime(a.time)}`" @click="confirmAppointmentDelete(a)" />
								</ListCell>
							</ListRow>
						</ListRows>
					</List>
				</TableScroll>
			</section>

			<section v-if="canViewReports" class="space-y-3">
				<div class="flex items-center justify-between gap-3">
					<h2 class="text-lg-semibold text-ink-gray-9">Reports</h2>
					<Button v-if="canReport" icon-left="lucide-file-pen-line" label="Write report" @click="writeReport()" />
				</div>
				<EmptyState v-if="!reports.length" icon="lucide-file-text" title="No reports yet" description="Reports written for this patient from a template will show here.">
					<Button v-if="canReport" variant="solid" icon-left="lucide-file-pen-line" label="Write report" @click="writeReport()" />
				</EmptyState>
				<TableScroll v-else min-width="40rem">
					<List :columns="['8rem', 'minmax(0,1fr)', '10rem', '6rem']">
						<ListHeader>
							<ListHeaderCell>Date</ListHeaderCell>
							<ListHeaderCell>Template</ListHeaderCell>
							<ListHeaderCell>Doctor</ListHeaderCell>
							<ListHeaderCell />
						</ListHeader>
						<ListRows :items="reports" row-key="id" v-slot="{ item: r, value }">
							<ListRow :value="value">
								<ListCell>{{ fmtDate(r.date) }}</ListCell>
								<ListCell>{{ templateName(r.templateId) }}</ListCell>
								<ListCell>{{ r.doctor }}</ListCell>
								<ListCell class="justify-end gap-1">
									<Button v-if="canReport" size="sm" variant="ghost" icon="lucide-pencil" tooltip="Edit" :aria-label="`Edit report of ${fmtDate(r.date)}`" @click="writeReport(r)" />
									<Button size="sm" variant="ghost" icon="lucide-printer" tooltip="Print" :aria-label="`Print report of ${fmtDate(r.date)}`" @click="printStoredReport(r)" />
									<Button v-if="perms.reportsDelete" size="sm" variant="ghost" icon="lucide-trash-2" tooltip="Delete report" :aria-label="`Delete report of ${fmtDate(r.date)}`" @click="confirmReportDelete(r)" />
								</ListCell>
							</ListRow>
						</ListRows>
					</List>
				</TableScroll>
			</section>
		</template>
	</PageBody>

	<ReportWriter v-if="canReport" v-model:open="writerOpen" :report="editingReport" :patient-id="patient.id" />
</template>
