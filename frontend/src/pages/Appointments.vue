<script setup>
import { computed, ref, watch } from 'vue'
import { Badge, Button, Dropdown, FormControl, Icon, PageHeader, PageHeaderTitle, TabButtons, dialog, toast } from 'frappe-ui'
import { List, ListCell, ListHeader, ListHeaderCell, ListRow, ListRows } from 'frappe-ui/list'
import {
	STATUSES, apptVersion, badgeTheme, cancelAppt, completeAppt, confirmAppt, deleteAppointment, errorText, fetchAppointments, fmtDate, fmtTime,
	noShowAppt, perms, todayIso,
} from '../lib/store'
import { bookAppointment } from '../lib/forms'
import EmptyState from '../components/EmptyState.vue'
import PageBody from '../components/PageBody.vue'
import PersonCell from '../components/PersonCell.vue'
import TableScroll from '../components/TableScroll.vue'

const LIMIT = 80
const when = ref('all')
const status = ref('all')
const whenOptions = [
	{ label: 'Today and upcoming', value: 'upcoming' },
	{ label: 'Past', value: 'past' },
	{ label: 'All dates', value: 'all' },
]
const statusOptions = [{ label: 'All statuses', value: 'all' }, ...STATUSES.map((s) => ({ label: s, value: s }))]

// The filters are applied by the database; only the first LIMIT rows are fetched.
const rows = ref([])
const loading = ref(true)
const loadError = ref('')
watch(loadError, message => { if (message) toast.error(message) })
let request = 0
async function load() {
	const mine = ++request
	loading.value = true
	loadError.value = ''
	try {
		const upcoming = when.value === 'upcoming'
		const result = await fetchAppointments({
			from: upcoming ? todayIso : undefined,
			// "Past" stops at yesterday: today's appointments belong to "Today and upcoming".
			to: when.value === 'past' ? new Date(Date.now() - 864e5).toLocaleDateString('en-CA') : undefined,
			status: status.value,
			order: upcoming ? 'asc' : 'desc',
			limit: LIMIT,
		})
		if (mine === request) rows.value = result
	} catch (e) {
		if (mine === request) loadError.value = errorText(e)
	} finally {
		if (mine === request) loading.value = false
	}
}
watch([when, status, apptVersion], load, { immediate: true })

const filtered = computed(() => when.value !== 'all' || status.value !== 'all')
const resetFilters = () => {
	when.value = 'all'
	status.value = 'all'
}
const whenLabel = (d) => (d === todayIso ? 'Today' : fmtDate(d))

function confirmDelete(a) {
	dialog.danger({
		title: 'Permanently delete appointment?',
		message: `Delete ${a.patientName}'s appointment on ${fmtDate(a.date)} at ${fmtTime(a.time)}? This cannot be undone.`,
		confirmLabel: 'Delete appointment',
		cancelLabel: 'Keep appointment',
		onConfirm: () => change(deleteAppointment, a, 'Appointment deleted'),
	})
}

async function change(action, a, done) {
	try {
		await action(a)
		toast.success(done)
	} catch (e) {
		toast.error(errorText(e))
	}
}

const actions = (a) => {
	const result = []
	if (perms.value.apptEdit && ['Scheduled', 'Confirmed'].includes(a.status)) {
		const canClose = a.date <= todayIso
		result.push(
			...(a.status === 'Scheduled' ? [{ label: 'Confirm', icon: 'lucide-check', onClick: () => change(confirmAppt, a, 'Marked as confirmed') }] : []),
			...(canClose
				? [
					{ label: 'Complete', icon: 'lucide-check-circle', onClick: () => change(completeAppt, a, 'Marked as completed') },
					{ label: 'Mark no-show', icon: 'lucide-user-x', onClick: () => change(noShowAppt, a, 'Marked as no-show') },
				  ]
				: []),
			{ label: 'Edit', icon: 'lucide-pencil', onClick: () => bookAppointment(a) },
			{
				label: 'Cancel appointment',
				icon: 'lucide-x',
				theme: 'red',
				onClick: () =>
					dialog.danger({
						title: 'Cancel appointment',
						message: `Cancel ${a.patientName}'s appointment on ${fmtDate(a.date)} at ${fmtTime(a.time)}?`,
						confirmLabel: 'Cancel appointment',
						cancelLabel: 'Keep',
						onConfirm: () => cancelAppt(a).then(() => toast.success('Appointment cancelled')),
					}),
			},
		)
	}
	if (perms.value.appointmentsDelete) {
		result.push({ label: 'Delete appointment', icon: 'lucide-trash-2', theme: 'red', onClick: () => confirmDelete(a) })
	}
	return result
}
const columns = ['7rem', '6rem', 'minmax(0,1.3fr)', '9.5rem', 'minmax(0,1fr)', '6.5rem', '3rem']
</script>

<template>
	<PageHeader>
		<PageHeaderTitle title="Appointments" />
		<Button v-if="perms.apptEdit" variant="solid" icon-left="lucide-plus" label="Book appointment" @click="bookAppointment()" />
	</PageHeader>

	<PageBody>
		<div class="flex flex-wrap items-center justify-between gap-3">
			<div class="flex flex-wrap items-center gap-3">
				<TabButtons v-model="when" :options="whenOptions" />
				<div class="w-44"><FormControl v-model="status" type="select" :options="statusOptions" /></div>
				<Button v-if="filtered" variant="ghost" icon-left="lucide-x" label="Reset" @click="resetFilters" />
			</div>
			<p class="text-p-sm text-ink-gray-5">{{ rows.length }} {{ rows.length === 1 ? 'appointment' : 'appointments' }}</p>
		</div>

		<p v-if="loadError" class="flex items-center gap-1.5 text-p-base text-ink-red-4" role="alert">
			<Icon name="lucide-circle-alert" class="size-4" /> {{ loadError }}
			<Button size="sm" variant="ghost" label="Try again" @click="load" />
		</p>
		<p v-else-if="loading && !rows.length" class="text-p-sm text-ink-gray-5">Loading appointments…</p>
		<EmptyState
			v-else-if="!rows.length"
			icon="lucide-calendar-x"
			title="No appointments for this filter"
			description="Try a different date range or status."
		>
			<Button v-if="filtered" label="Reset filters" @click="resetFilters" />
			<Button v-else-if="perms.apptEdit" variant="solid" icon-left="lucide-plus" label="Book appointment" @click="bookAppointment()" />
		</EmptyState>
		<TableScroll v-else min-width="52rem">
			<List :columns="columns">
				<ListHeader>
					<ListHeaderCell>Date</ListHeaderCell>
					<ListHeaderCell>Time</ListHeaderCell>
					<ListHeaderCell>Patient</ListHeaderCell>
					<ListHeaderCell>Doctor</ListHeaderCell>
					<ListHeaderCell>Reason</ListHeaderCell>
					<ListHeaderCell>Status</ListHeaderCell>
					<ListHeaderCell />
				</ListHeader>
				<ListRows :items="rows" row-key="id" v-slot="{ item: a, value }">
					<ListRow :value="value">
						<ListCell :class="a.date === todayIso ? 'font-medium text-ink-gray-9' : ''">{{ whenLabel(a.date) }}</ListCell>
						<ListCell>{{ fmtTime(a.time) }}</ListCell>
						<ListCell><PersonCell :name="a.patientName" /></ListCell>
						<ListCell>{{ a.doctor }}</ListCell>
						<ListCell><span class="truncate text-ink-gray-6">{{ a.reason }}</span></ListCell>
						<ListCell><Badge :theme="badgeTheme(a.status)" :label="a.status" /></ListCell>
						<ListCell class="justify-end">
							<Dropdown v-if="actions(a).length" :options="actions(a)" :button="{ icon: 'lucide-more-horizontal', variant: 'ghost' }" />
						</ListCell>
					</ListRow>
				</ListRows>
			</List>
		</TableScroll>

		<p v-if="rows.length === LIMIT" class="text-p-sm text-ink-gray-5">Showing the first {{ LIMIT }}. Narrow the filters to see others.</p>
		<p v-if="!perms.apptEdit" class="flex items-center gap-1.5 text-p-sm text-ink-gray-5">
			<Icon name="lucide-info" class="size-4" /> Your login can view appointments but not change them.
		</p>
	</PageBody>
</template>
