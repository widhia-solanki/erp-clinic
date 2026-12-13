<script setup>
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { Button, Dropdown, Icon, PageHeader, PageHeaderTitle, TextInput, dialog, toast } from 'frappe-ui'
import { List, ListCell, ListHeader, ListHeaderCell, ListRow, ListRows } from 'frappe-ui/list'
import { db, deletePatient, errorText, fmtDate, perms } from '../lib/store'
import { bookAppointment } from '../lib/forms'
import EmptyState from '../components/EmptyState.vue'
import PageBody from '../components/PageBody.vue'
import PersonCell from '../components/PersonCell.vue'
import TableScroll from '../components/TableScroll.vue'

const query = ref('')
const rows = computed(() => {
	const q = query.value.trim().toLowerCase()
	return db.patients
		.filter((p) => !q || p.mobile.includes(q) || p.name.toLowerCase().includes(q) || p.id.toLowerCase().includes(q))
		.sort((a, b) => (a.createdOn < b.createdOn ? 1 : -1))
})

const router = useRouter()
const open = (p) => router.push({ name: 'patient', params: { id: p.id } })
const register = () => router.push({ name: 'patient-new' })
function confirmDelete(p) {
	dialog.danger({
		title: 'Permanently delete patient?',
		message: `Delete ${p.name} (${p.id})? Patient service and payment details will be removed. Delete appointments and reports individually first; a patient with linked records cannot be deleted.`,
		onConfirm: async () => {
			try {
				await deletePatient(p)
				toast.success('Patient deleted')
			} catch (e) {
				const message = errorText(e)
				if (message.startsWith("Delete this patient's")) {
					toast.error('Delete the linked appointments and reports shown in this patient’s history first.')
					router.push({ name: 'patient', params: { id: p.id } })
					return
				}
				toast.error(message)
			}
		},
	})
}

const rowActions = (p) => [
	{ label: perms.value.patientsEdit ? 'Open / edit' : 'Open', icon: perms.value.patientsEdit ? 'lucide-pencil' : 'lucide-external-link', onClick: () => open(p) },
	...(perms.value.apptEdit ? [{ label: 'Book appointment', icon: 'lucide-calendar-plus', onClick: () => bookAppointment(null, p.id) }] : []),
	...(perms.value.patientsDelete ? [{ label: 'Delete patient', icon: 'lucide-trash-2', theme: 'red', onClick: () => confirmDelete(p) }] : []),
]
const columns = ['6rem', 'minmax(0,1.4fr)', '8rem', '8rem', 'minmax(0,1.4fr)', '7rem', '3rem']
</script>

<template>
	<PageHeader>
		<PageHeaderTitle title="Patients" />
		<Button v-if="perms.patientsEdit" variant="solid" icon-left="lucide-plus" label="Register patient" @click="register()" />
	</PageHeader>

	<PageBody>
		<div class="flex flex-wrap items-center justify-between gap-3">
			<div class="w-full max-w-sm">
				<TextInput v-model="query" type="search" placeholder="Search by name, mobile or ID">
					<template #prefix><Icon name="lucide-search" class="size-4 text-ink-gray-5" /></template>
				</TextInput>
			</div>
			<p class="text-p-sm text-ink-gray-5">{{ rows.length }} {{ rows.length === 1 ? 'patient' : 'patients' }}</p>
		</div>

		<EmptyState
			v-if="!rows.length"
			icon="lucide-users"
			:title="query ? `No patients match “${query}”` : 'No patients yet'"
			:description="query ? 'Check the spelling, or search by mobile number or patient ID.' : 'Registered patients will appear here.'"
		>
			<Button v-if="query" label="Clear search" @click="query = ''" />
			<Button v-else-if="perms.patientsEdit" variant="solid" icon-left="lucide-plus" label="Register patient" @click="register()" />
		</EmptyState>
		<TableScroll v-else min-width="56rem">
			<List :columns="columns">
				<ListHeader>
					<ListHeaderCell>ID</ListHeaderCell>
					<ListHeaderCell>Patient</ListHeaderCell>
					<ListHeaderCell>Mobile</ListHeaderCell>
					<ListHeaderCell>Age / Gender</ListHeaderCell>
					<ListHeaderCell>Address</ListHeaderCell>
					<ListHeaderCell>Registered</ListHeaderCell>
					<ListHeaderCell />
				</ListHeader>
				<ListRows :items="rows" row-key="id" v-slot="{ item: p, value }">
					<ListRow :value="value" :route="{ name: 'patient', params: { id: p.id } }">
						<ListCell class="text-ink-gray-5">{{ p.id }}</ListCell>
						<ListCell><PersonCell :name="p.name" /></ListCell>
						<ListCell>{{ p.mobile }}</ListCell>
						<ListCell>{{ p.age }} yrs · {{ p.gender }}</ListCell>
						<ListCell><span class="truncate text-ink-gray-6">{{ p.address || '–' }}</span></ListCell>
						<ListCell class="text-ink-gray-6">{{ fmtDate(p.createdOn) }}</ListCell>
						<ListCell class="justify-end" @click.prevent.stop>
							<Dropdown v-if="rowActions(p).length" :options="rowActions(p)" :button="{ icon: 'lucide-more-horizontal', variant: 'ghost' }" />
						</ListCell>
					</ListRow>
				</ListRows>
			</List>
		</TableScroll>

		<p v-if="!perms.patientsEdit" class="flex items-center gap-1.5 text-p-sm text-ink-gray-5">
			<Icon name="lucide-info" class="size-4" /> Your login can view patients but not create or edit them.
		</p>
	</PageBody>
</template>
