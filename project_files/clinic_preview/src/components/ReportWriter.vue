<script setup>
// Dialog for writing (or editing) a patient report from a template.
import { computed, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { Button, Dialog, FormControl, Icon, toast } from 'frappe-ui'
import { downloadStoredReport } from '../lib/printReport'
import SignReportDialog from './SignReportDialog.vue'
import ReportBodyEditor from './ReportBodyEditor.vue'
import * as api from '../lib/api'
import { fontBase, renderReport } from '../lib/reportLayout'
import {
	activeDoctors,
	amendReport,
	db,
	errorText,
	fetchReport,
	me,
	renderReportText,
	reportError,
	reportVersion,
	saveReport,
	todayIso,
} from '../lib/store'

// `patientId` is set when the dialog is opened from a patient's own form: the patient is then fixed.
const props = defineProps({ open: Boolean, report: Object, patientId: String })
const emit = defineEmits(['update:open'])

const NONE = 'none' // the select controls need a real value for "nothing chosen"
const form = reactive({
	template: '',
	patient: NONE,
	doctor: NONE,
	date: todayIso,
	body: '',
	examinationName: '',
	reportTime: '',
	accessionNumber: '',
	referringDoctor: '',
	verificationUrl: '',
})
const savedReport = ref(null),
	signingOpen = ref(false),
	amendmentOpen = ref(false),
	amendmentReason = ref('')
const authorized = computed(() => savedReport.value?.status === 'Authorized')
const edited = ref(false) // true once the text was typed in or an existing report was opened
const filling = ref(false) // true while the code (not the user) is changing the body
const loading = ref(false)
const saving = ref(false)
const error = ref('')
const layoutError = ref('')
watch(error, message => { if (message) toast.error(message) })
const liveError = computed(() => reportError({
	...form,
	patient: form.patient === NONE ? '' : form.patient,
	doctor: form.doctor === NONE ? '' : form.doctor,
}))
let validationTimer
let validationTicket = 0
watch(() => [props.open, authorized.value, form.patient, form.doctor, form.template, form.date, form.body, form.examinationName, form.reportTime, form.accessionNumber, form.referringDoctor], () => {
	clearTimeout(validationTimer)
	const mine = ++validationTicket
	layoutError.value = ''
	if (!props.open || authorized.value || liveError.value) return
	validationTimer = setTimeout(async () => {
		const root = document.createElement('div')
		root.style.cssText = 'position:fixed;left:-10000px;top:0;visibility:hidden;pointer-events:none'
		document.body.append(root)
		try {
			const payload = await api.call('clinic_management.report_pdf.preview_report', {
				draft: JSON.stringify({ patient: form.patient, doctor: form.doctor, template: form.template, body: form.body, report_date: form.date, examination_name: form.examinationName, report_time: form.reportTime, accession_number: form.accessionNumber, referring_doctor: form.referringDoctor }),
			}, { post: true })
			if (mine === validationTicket) await renderReport(root, { ...payload, fontBase })
		} catch (e) {
			if (mine === validationTicket) layoutError.value = /\[element:[^\]]+\]/.test(errorText(e)) ? 'Text in the report letterhead is too long. Ask an administrator to adjust its text box in Report Templates.' : errorText(e)
		} finally {
			root.remove()
		}
	}, 500)
})
onBeforeUnmount(() => { clearTimeout(validationTimer); validationTicket++ })

const templateOptions = computed(() =>
	db.templates
		.filter((t) => t.active || t.id === props.report?.templateId)
		.sort((a, b) => Number(b.isDefault) - Number(a.isDefault) || a.name.localeCompare(b.name))
		.map((t) => ({ label: t.name, value: t.id }))
)
const patientOptions = computed(() => [
	{ label: 'Choose a patient', value: NONE },
	...db.patients
		.slice()
		.sort((a, b) => a.name.localeCompare(b.name))
		.map((p) => ({ label: `${p.name} (${p.mobile})`, value: p.id })),
])
const doctorOptions = computed(() => {
	const list = activeDoctors()
	const current = props.report && db.doctors.find((d) => d.id === props.report.doctorId)
	const all = current && !list.includes(current) ? [...list, current] : list
	return [{ label: 'Choose a doctor', value: NONE }, ...all.map((d) => ({ label: d.name, value: d.id }))]
})
// A doctor signs their own reports; only the Owner can pick someone else.
const doctorLocked = computed(
	() =>
		!!me.value?.doctor &&
		!me.value.roles.includes('Clinic Owner') &&
		!me.value.roles.includes('System Manager')
)

// The server fills the template in with the patient's details.
let fillRequest = 0
let openRequest = 0
async function fill() {
	const mine = ++fillRequest
	if (!form.template) {
		filling.value = true
		form.body = ''
		filling.value = false
		edited.value = false
		return
	}
	loading.value = true
	error.value = ''
	try {
		const text = await renderReportText(
			form.template,
			form.patient === NONE ? '' : form.patient,
			form.doctor === NONE ? '' : form.doctor,
			form.date,
			{
				examination_name: form.examinationName,
				report_time: form.reportTime,
				referring_doctor: form.referringDoctor,
				accession_number: form.accessionNumber,
			}
		)
		if (mine !== fillRequest) return
		filling.value = true
		form.body = text
		filling.value = false
		edited.value = false
	} catch (e) {
		if (mine === fillRequest) error.value = errorText(e)
	} finally {
		if (mine === fillRequest) loading.value = false
	}
}

// Start fresh every time the dialog opens.
watch(
	() => props.open,
	async (open) => {
		const currentOpen = ++openRequest
		if (!open) { fillRequest++; return }
		error.value = ''
		const r = props.report
		savedReport.value = r
		Object.assign(form, {
			template: r?.templateId ?? templateOptions.value[0]?.value ?? '',
			patient: r?.patientId ?? props.patientId ?? NONE,
			doctor: r?.doctorId ?? me.value?.doctor ?? activeDoctors()[0]?.id ?? NONE,
			date: r?.date ?? todayIso,
			body: r?.body ?? '',
			examinationName: r?.examinationName || '',
			reportTime: r?.reportTime || new Date().toTimeString().slice(0, 5),
			accessionNumber: r?.accessionNumber || '',
			referringDoctor: r?.referringDoctor || '',
			verificationUrl: r?.verificationUrl || '',
		})
		if (!r) return fill()
		edited.value = true
		if (r) {
			// Report lists carry no text, so read the saved report.
			loading.value = true
			try {
				const full = await fetchReport(r.id)
				if (currentOpen !== openRequest) return
				savedReport.value = full
				filling.value = true
				form.body = full.body
				Object.assign(form, {
					examinationName: full.examinationName,
					reportTime: full.reportTime,
					accessionNumber: full.accessionNumber,
					referringDoctor: full.referringDoctor,
					verificationUrl: full.verificationUrl,
				})
				filling.value = false
			} catch (e) {
				if (currentOpen === openRequest) error.value = errorText(e)
			} finally {
				if (currentOpen === openRequest) loading.value = false
			}
		}
	},
	{ immediate: true }
)

// Changing the template, patient, doctor or date refills the text until the doctor starts typing.
watch(
	() => [
		form.template,
		form.patient,
		form.doctor,
		form.date,
		form.examinationName,
		form.reportTime,
		form.referringDoctor,
		form.accessionNumber,
	],
	() => {
		if (props.open && !edited.value) fill()
	}
)
watch(
	() => form.body,
	() => {
		if (!filling.value) edited.value = true
	},
	{ flush: 'sync' } // must run while `filling` is still true
)

async function save(mode) {
	if (authorized.value) return
	const values = {
		...form,
		patient: form.patient === NONE ? '' : form.patient,
		doctor: form.doctor === NONE ? '' : form.doctor,
	}
	error.value = reportError(values) ?? ''
	if (error.value) return
	saving.value = true
	try {
		const saved = await saveReport(values, savedReport.value)
		savedReport.value = saved
		toast.success(props.report ? 'Report updated' : 'Report saved')
		if (mode === 'sign') {
			signingOpen.value = true
			return
		}
		emit('update:open', false)
	} catch (e) {
		error.value = errorText(e)
	} finally {
		saving.value = false
	}
}
function signed() { reportVersion.value++; emit('update:open', false) }
function updateWriterOpen(value) {
	if (!signingOpen.value && !amendmentOpen.value) emit('update:open', value)
}
async function amend() {
	saving.value = true
	try {
		const result = await amendReport(savedReport.value.id, amendmentReason.value)
		const full = await fetchReport(result.report)
		savedReport.value = full
		filling.value = true
		Object.assign(form, {
			template: full.templateId,
			patient: full.patientId,
			doctor: full.doctorId,
			date: full.date,
			body: full.body,
			examinationName: full.examinationName,
			reportTime: full.reportTime,
			accessionNumber: full.accessionNumber,
			referringDoctor: full.referringDoctor,
		})
		filling.value = false
		edited.value = true
		amendmentOpen.value = false
		reportVersion.value++
		toast.success('Amendment created as a new draft. Fresh authorization is required.')
	} catch (e) {
		error.value = errorText(e)
	} finally {
		saving.value = false
	}
}
</script>

<template>
	<Dialog
		:open="open && !signingOpen && !amendmentOpen"
		size="3xl"
		:title="report ? 'Edit report' : 'Write report'"
		icon="lucide-file-pen-line"
		@update:open="updateWriterOpen"
	>
		<div class="space-y-4">
			<p v-if="!authorized && !loading && liveError" role="alert" class="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{{ liveError }}</p>
			<p v-if="!authorized && layoutError" role="alert" class="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{{ layoutError }}</p>
			<div
				class="rounded-md p-3 text-sm"
				:class="authorized ? 'bg-green-50 text-green-800' : 'bg-amber-50 text-amber-800'"
			>
				<b>{{ authorized ? 'Authorized / Signed' : 'Draft — Not authorized' }}</b
				><span v-if="savedReport"> · {{ savedReport.id }} · Version {{ savedReport.version }}</span>
				<p class="mt-1">
					{{
						authorized
							? 'This signed version is locked. Create an amendment for corrections.'
							: 'Draft PDFs are watermarked. The responsible doctor must authorize this report before official release.'
					}}
				</p>
			</div>
			<div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
				<FormControl
					v-model="form.template"
					type="select"
					label="Template"
					:options="templateOptions"
					:disabled="authorized"
				/>
				<FormControl
					v-model="form.patient"
					type="select"
					label="Patient"
					required
					:options="patientOptions"
					:disabled="!!patientId || authorized"
				/>
				<FormControl
					v-model="form.doctor"
					type="select"
					label="Doctor"
					required
					:options="doctorOptions"
					:disabled="doctorLocked || authorized"
				/>
				<FormControl v-model="form.date" type="date" label="Report date" :disabled="authorized" />
				<FormControl
					v-model="form.examinationName"
					label="Examination name"
					:disabled="authorized"
				/><FormControl
					v-model="form.reportTime"
					type="time"
					label="Examination time"
					:disabled="authorized"
				/><FormControl
					v-model="form.accessionNumber"
					label="Accession number"
					:disabled="authorized"
				/><FormControl
					v-model="form.referringDoctor"
					label="Referring doctor"
					:disabled="authorized"
				/>
			</div>

			<div class="space-y-2">
				<ReportBodyEditor v-model="form.body" label="Report body" :disabled="loading || authorized" />
				<p
					v-if="edited && !report"
					class="flex flex-wrap items-center gap-2 text-p-sm text-ink-gray-5"
				>
					<Icon name="lucide-info" class="size-4" /> You edited the text, so changing the options
					above won’t change it.
					<Button
						size="sm"
						variant="ghost"
						icon-left="lucide-refresh-cw"
						label="Refill from template"
						@click="fill"
					/>
				</p>
			</div>

		</div>

		<template #actions>
			<div class="flex flex-wrap justify-end gap-2">
				<Button label="Cancel" @click="emit('update:open', false)" />
				<template v-if="authorized"
					><Button
						label="Create amendment"
						:disabled="loading"
						icon-left="lucide-file-pen-line"
						@click="amendmentOpen = true" /><Button
						variant="solid"
						label="Download final PDF"
						icon-left="lucide-download"
						@click="downloadStoredReport(savedReport)"
				/></template>
				<template v-else
					><Button
						icon-left="lucide-save"
						label="Save draft"
						:loading="saving"
						@click="save(false)" /><Button
						variant="solid"
						icon-left="lucide-shield-check"
						label="Sign & Finalize Report"
						:disabled="!me?.doctor || form.doctor !== me.doctor"
						:loading="saving"
						@click="save('sign')"
				/></template>
			</div>
		</template>
	</Dialog>
	<SignReportDialog v-model:open="signingOpen" :report-id="savedReport?.id" @signed="signed" />
	<Dialog v-model:open="amendmentOpen" title="Create a revised report" size="lg"
		><p class="mb-4 text-sm text-ink-gray-6">
			The original signed report is preserved. The revised report starts as a draft and requires fresh
			PIN authorization.
		</p>
		<FormControl
			v-model="amendmentReason"
			type="textarea"
			label="Reason for amendment"
			aria-label="Reason for amendment"
			:rows="3"
			required />
		<template #actions
			><div class="flex justify-end gap-2">
				<Button label="Cancel" @click="amendmentOpen = false" /><Button
					variant="solid"
					label="Create draft amendment"
					:disabled="amendmentReason.trim().length < 5"
					:loading="saving"
					@click="amend"
				/></div></template
	></Dialog>
</template>
