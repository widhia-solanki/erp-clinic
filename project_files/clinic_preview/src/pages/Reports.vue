<script setup>
import { computed, ref, watch } from 'vue'
import { Badge, Button, FormControl, Icon, PageHeader, PageHeaderTitle, TabList, TabPanel, TabTrigger, Tabs, dialog, toast } from 'frappe-ui'
import { List, ListCell, ListHeader, ListHeaderCell, ListRow, ListRows } from 'frappe-ui/list'
import EmptyState from '../components/EmptyState.vue'
import PageBody from '../components/PageBody.vue'
import ReportWriter from '../components/ReportWriter.vue'
import TableScroll from '../components/TableScroll.vue'
import { downloadStoredReport, previewStoredReport, printStoredReport } from '../lib/printReport'
import SignReportDialog from '../components/SignReportDialog.vue'
import { useRoute } from 'vue-router'
import * as api from '../lib/api'
import {
	addDays, apptVersion, badgeTheme, clinicName, deleteReport, errorText, fetchAnalytics, fetchAppointments, fetchReports, fmtDate, fmtTime,
	iso, me, perms, reportVersion, templateName, today, todayIso,
} from '../lib/store'

const print = () => window.print()
const tab = ref('appointments')
const from = ref(iso(addDays(today, -6)))
const to = ref(todayIso)
const presets = [
	{ label: 'Today', days: 0 },
	{ label: 'Last 7 days', days: 6 },
	{ label: 'Last 30 days', days: 29 },
]
const applyPreset = (days) => {
	from.value = iso(addDays(today, -days))
	to.value = todayIso
}
const activePreset = computed(() => presets.find((p) => to.value === todayIso && from.value === iso(addDays(today, -p.days)))?.label)
const badRange = computed(() => !from.value || !to.value || from.value > to.value)

// All three tables are read from the database for the chosen dates.
const APPT_CAP = 1000
const appointmentRows = ref([])
const analytics = ref(null)
const writtenRows = ref([])
const loading = ref(false)
const error = ref('')
watch(error, message => { if (message) toast.error(message) })
let request = 0
async function load() {
	if (badRange.value) return
	const mine = ++request
	loading.value = true
	error.value = ''
	try {
		const [appts, summary, written] = await Promise.all([
			fetchAppointments({ from: from.value, to: to.value, limit: APPT_CAP }),
			fetchAnalytics(from.value, to.value),
			perms.value.reportsWrite || perms.value.reportsDelete ? fetchReports({ from: from.value, to: to.value }) : [],
		])
		if (mine !== request) return
		appointmentRows.value = appts
		analytics.value = summary
		writtenRows.value = written
	} catch (e) {
		if (mine === request) error.value = errorText(e)
	} finally {
		if (mine === request) loading.value = false
	}
}
watch([from, to, apptVersion, reportVersion], load, { immediate: true })

const dailyRows = computed(() => analytics.value?.daily ?? [])
const sum = (key) => dailyRows.value.reduce((t, r) => t + r[key], 0)
const doctorRows = computed(() =>
	(analytics.value?.doctors ?? []).map((r) => ({
		doctor: r.doctor_name || r.doctor,
		appointments: r.appointments,
		completed: r.completed,
		unique: r.unique_patients,
		rate: r.completion_rate == null ? '–' : `${r.completion_rate}%`,
	})),
)

// Written reports (doctor and owner only).
const writerOpen = ref(false)
const signingOpen = ref(false), signingId = ref(''), verificationId = ref(''), verification = ref(null), verificationError = ref('')
const route = useRoute()
watch(() => route.query.verify, id => { if (id) { verificationId.value = String(id); verify() } }, {immediate:true})
async function verify() { verification.value = null; verificationError.value = ''; try { verification.value = await api.call('clinic_management.authorization.verify_report', { verification_id: verificationId.value }) } catch(e) { verificationError.value = e.message } }
watch(verificationError, message => { if (message) toast.error(message) })
function sign(r) { signingId.value = r.id; signingOpen.value = true }
const editing = ref(null)
const write = (report = null) => {
	editing.value = report
	writerOpen.value = true
}
function confirmDeleteReport(r) {
	dialog.danger({
		title: 'Permanently delete report?',
		message: `Delete ${r.patientName}'s report dated ${fmtDate(r.date)}? This cannot be undone.`,
		confirmLabel: 'Delete report',
		cancelLabel: 'Keep report',
		onConfirm: async () => {
			try {
				await deleteReport(r)
				toast.success('Report deleted')
			} catch (e) {
				toast.error(errorText(e))
			}
		},
	})
}
</script>

<template>
	<PageHeader>
		<PageHeaderTitle title="Reports" />
		<div class="flex items-center gap-2 print:hidden">
			<Button v-if="perms.reportsWrite" icon="lucide-file-pen-line" tooltip="Write report" aria-label="Write report" @click="write()" />
			<Button icon-left="lucide-printer" label="Print" @click="print" />
		</div>
	</PageHeader>

	<PageBody description="Print-ready summaries. Written reports are printed one at a time from the Written reports tab.">
		<div class="flex flex-wrap items-end gap-2 rounded-lg border border-outline-gray-1 p-3"><div class="max-w-sm flex-1"><FormControl v-model="verificationId" label="Verify an authorized report" placeholder="Enter the verification ID printed on the report" /></div><Button label="Verify" :disabled="!verificationId.trim()" @click="verify" /><p v-if="verification" class="w-full text-sm text-green-800">{{ verification.report }} · {{ verification.status }} · Version {{ verification.version }} · {{ verification.doctor }} · {{ verification.authorized_at }}<span v-if="verification.amended_by"> · Amended by {{ verification.amended_by }}</span><br><span class="break-all font-mono text-xs text-ink-gray-5">SHA-256: {{ verification.sha256 }}</span></p></div>
		<div class="flex flex-wrap items-end gap-3 print:hidden">
			<div class="w-44"><FormControl v-model="from" type="date" label="From" /></div>
			<div class="w-44"><FormControl v-model="to" type="date" label="To" /></div>
			<div class="flex flex-wrap gap-2">
				<Button v-for="p in presets" :key="p.label" :variant="activePreset === p.label ? 'subtle' : 'outline'" :label="p.label" @click="applyPreset(p.days)" />
			</div>
		</div>
		<p v-if="badRange" class="flex items-center gap-1.5 text-p-base text-ink-red-4">
			<Icon name="lucide-circle-alert" class="size-4" /> The “From” date is after the “To” date. Adjust one of them to see the report.
		</p>
		<p v-else-if="error" class="flex items-center gap-1.5 text-p-base text-ink-red-4" role="alert">
			<Icon name="lucide-circle-alert" class="size-4" /> {{ error }}
			<Button size="sm" variant="ghost" label="Try again" @click="load" />
		</p>
		<p v-else-if="loading && !analytics" class="text-p-sm text-ink-gray-5">Loading reports…</p>

		<Tabs v-else v-model="tab">
			<TabList>
				<TabTrigger value="appointments" label="Appointment summary" />
				<TabTrigger value="daily" label="Daily patient count" />
				<TabTrigger value="doctors" label="Doctor-wise appointments" />
				<TabTrigger v-if="perms.reportsWrite || perms.reportsDelete" value="written" label="Written reports" />
			</TabList>

			<TabPanel value="appointments" class="pt-4">
				<p class="mb-2 text-p-sm text-ink-gray-5">{{ fmtDate(from) }} to {{ fmtDate(to) }} · {{ clinicName }} · {{ appointmentRows.length }} appointments</p>
				<EmptyState v-if="!appointmentRows.length" icon="lucide-file-text" title="No appointments in this range" description="Pick a wider date range to see more." />
				<TableScroll v-else min-width="52rem"><List :columns="['7rem', '6rem', 'minmax(0,1fr)', '8rem', '9rem', 'minmax(0,1fr)', '6.5rem']">
					<ListHeader>
						<ListHeaderCell>Date</ListHeaderCell>
						<ListHeaderCell>Time</ListHeaderCell>
						<ListHeaderCell>Patient</ListHeaderCell>
						<ListHeaderCell>Mobile</ListHeaderCell>
						<ListHeaderCell>Doctor</ListHeaderCell>
						<ListHeaderCell>Reason</ListHeaderCell>
						<ListHeaderCell>Status</ListHeaderCell>
					</ListHeader>
					<ListRows :items="appointmentRows" row-key="id" v-slot="{ item: r, value }">
						<ListRow :value="value">
							<ListCell>{{ fmtDate(r.date) }}</ListCell>
							<ListCell>{{ fmtTime(r.time) }}</ListCell>
							<ListCell>{{ r.patientName }}</ListCell>
							<ListCell>{{ r.mobile }}</ListCell>
							<ListCell>{{ r.doctor }}</ListCell>
							<ListCell>{{ r.reason }}</ListCell>
							<ListCell><Badge :theme="badgeTheme(r.status)" :label="r.status" /></ListCell>
						</ListRow>
					</ListRows>
				</List></TableScroll>
				<p v-if="appointmentRows.length === APPT_CAP" class="mt-2 text-p-sm text-ink-gray-5">Showing the first {{ APPT_CAP }}. Choose a shorter date range to see the rest.</p>
			</TabPanel>

			<TabPanel value="daily" class="pt-4">
				<p class="mb-2 text-p-sm text-ink-gray-5">{{ fmtDate(from) }} to {{ fmtDate(to) }} · {{ clinicName }}</p>
				<TableScroll min-width="40rem"><List :columns="['8rem', '1fr', '1fr', '1fr', '1fr']">
					<ListHeader>
						<ListHeaderCell>Date</ListHeaderCell>
						<ListHeaderCell>Patients seen</ListHeaderCell>
						<ListHeaderCell>New registrations</ListHeaderCell>
						<ListHeaderCell>Appointments</ListHeaderCell>
						<ListHeaderCell>No-shows</ListHeaderCell>
					</ListHeader>
					<ListRows :items="dailyRows" row-key="date" v-slot="{ item: r, value }">
						<ListRow :value="value">
							<ListCell>{{ fmtDate(r.date) }}</ListCell>
							<ListCell>{{ r.completed }}</ListCell>
							<ListCell>{{ r.registrations }}</ListCell>
							<ListCell>{{ r.appointments }}</ListCell>
							<ListCell>{{ r.no_show }}</ListCell>
						</ListRow>
					</ListRows>
					<ListRow>
						<ListCell class="font-semibold">Total</ListCell>
						<ListCell class="font-semibold">{{ sum('completed') }}</ListCell>
						<ListCell class="font-semibold">{{ sum('registrations') }}</ListCell>
						<ListCell class="font-semibold">{{ sum('appointments') }}</ListCell>
						<ListCell class="font-semibold">{{ sum('no_show') }}</ListCell>
					</ListRow>
				</List></TableScroll>
			</TabPanel>

			<TabPanel value="doctors" class="pt-4">
				<p class="mb-2 text-p-sm text-ink-gray-5">{{ fmtDate(from) }} to {{ fmtDate(to) }} · {{ clinicName }}</p>
				<EmptyState v-if="!doctorRows.length" icon="lucide-stethoscope" title="No appointments in this range" description="Pick a wider date range to see doctor-wise numbers." />
				<TableScroll v-else min-width="40rem"><List :columns="['minmax(0,1fr)', '1fr', '1fr', '1fr', '1fr']">
					<ListHeader>
						<ListHeaderCell>Doctor</ListHeaderCell>
						<ListHeaderCell>Appointments</ListHeaderCell>
						<ListHeaderCell>Completed</ListHeaderCell>
						<ListHeaderCell>Unique patients</ListHeaderCell>
						<ListHeaderCell>Completion rate</ListHeaderCell>
					</ListHeader>
					<ListRows :items="doctorRows" row-key="doctor" v-slot="{ item: r, value }">
						<ListRow :value="value">
							<ListCell>{{ r.doctor }}</ListCell>
							<ListCell>{{ r.appointments }}</ListCell>
							<ListCell>{{ r.completed }}</ListCell>
							<ListCell>{{ r.unique }}</ListCell>
							<ListCell>{{ r.rate }}</ListCell>
						</ListRow>
					</ListRows>
				</List></TableScroll>
			</TabPanel>

			<TabPanel v-if="perms.reportsWrite || perms.reportsDelete" value="written" class="pt-4">
				<p class="mb-2 text-p-sm text-ink-gray-5">{{ fmtDate(from) }} to {{ fmtDate(to) }} · {{ writtenRows.length }} written {{ writtenRows.length === 1 ? 'report' : 'reports' }}</p>
				<EmptyState v-if="!writtenRows.length" icon="lucide-file-pen-line" title="No written reports in this range" description="Use the pen icon at the top right to write a report from a template.">
					<Button v-if="perms.reportsWrite" variant="solid" icon-left="lucide-file-pen-line" label="Write report" @click="write()" />
				</EmptyState>
				<TableScroll v-else min-width="64rem"><List :columns="['7rem', 'minmax(0,1fr)', 'minmax(0,1fr)', '9rem', '7rem', '13rem']">
					<ListHeader>
						<ListHeaderCell>Date</ListHeaderCell>
						<ListHeaderCell>Patient</ListHeaderCell>
						<ListHeaderCell>Template</ListHeaderCell>
						<ListHeaderCell>Doctor</ListHeaderCell>
						<ListHeaderCell>Authorization</ListHeaderCell>
						<ListHeaderCell />
					</ListHeader>
					<ListRows :items="writtenRows" row-key="id" v-slot="{ item: r, value }">
						<ListRow :value="value">
							<ListCell>{{ fmtDate(r.date) }}</ListCell>
							<ListCell>{{ r.patientName }}</ListCell>
							<ListCell>{{ templateName(r.templateId) }}</ListCell>
							<ListCell>{{ r.doctor }}</ListCell>
							<ListCell><Badge :theme="r.status==='Authorized'?'green':'orange'" :label="r.status==='Authorized'?'Authorized':'Draft'" /></ListCell>
							<ListCell class="justify-end gap-1 print:hidden">
								<Button v-if="perms.reportsWrite" size="sm" variant="ghost" icon="lucide-pencil" tooltip="Edit" :aria-label="`Edit report for ${r.patientName}`" @click="write(r)" />
								<Button size="sm" variant="ghost" icon="lucide-printer" tooltip="Print" :aria-label="`Print report for ${r.patientName}`" @click="printStoredReport(r)" />
								<Button size="sm" variant="ghost" icon="lucide-eye" tooltip="PDF preview" :aria-label="`Preview PDF for ${r.patientName}`" @click="previewStoredReport(r)" />
								<Button size="sm" variant="ghost" icon="lucide-download" :tooltip="r.status==='Authorized'?'Download final PDF':'Download watermarked draft'" :aria-label="`Download PDF for ${r.patientName}`" @click="downloadStoredReport(r)" />
								<Button v-if="r.status!=='Authorized' && me?.doctor===r.doctorId" size="sm" variant="ghost" icon="lucide-shield-check" tooltip="Sign & Finalize" :aria-label="`Sign report for ${r.patientName}`" @click="sign(r)" />
								<Button v-if="perms.reportsDelete && r.status!=='Authorized' && !r.revisedFrom" size="sm" variant="ghost" icon="lucide-trash-2" tooltip="Delete" :aria-label="`Delete report for ${r.patientName}`" @click="confirmDeleteReport(r)" />
							</ListCell>
						</ListRow>
					</ListRows>
				</List></TableScroll>
			</TabPanel>
		</Tabs>
	</PageBody>

	<ReportWriter v-if="perms.reportsWrite" v-model:open="writerOpen" :report="editing" />
	<SignReportDialog v-model:open="signingOpen" :report-id="signingId" @signed="reportVersion++" />
</template>
