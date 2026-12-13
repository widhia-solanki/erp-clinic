<script setup>
import { computed, ref } from 'vue'
import { Badge, Button, Dropdown, Icon, PageHeader, PageHeaderTitle, TextInput, dialog, toast } from 'frappe-ui'
import { List, ListCell, ListHeader, ListHeaderCell, ListRow, ListRows } from 'frappe-ui/list'
import EmptyState from '../components/EmptyState.vue'
import PageBody from '../components/PageBody.vue'
import PersonCell from '../components/PersonCell.vue'
import TableScroll from '../components/TableScroll.vue'
import {
	db, deleteReferral, errorText, percentError, perms, referralAgeError, referralEmailError, referralMobileError, referralNameError,
	saveReferral, toggleReferral,
} from '../lib/store'

const query = ref('')
const rows = computed(() => {
	const q = query.value.trim().toLowerCase()
	return db.referrals
		.filter((r) => !q || [r.name, r.mobile, r.specialty, r.clinic].some((v) => v.toLowerCase().includes(q)))
		.sort((a, b) => a.name.localeCompare(b.name))
})

function openForm(r) {
	dialog.prompt({
		title: r ? 'Edit referral doctor' : 'Add referral doctor',
		confirmLabel: 'Save',
		fields: [
			{ name: 'name', label: 'Name', required: true, defaultValue: r?.name, validate: referralNameError },
			{
				name: 'mobile',
				label: 'Mobile',
				required: true,
				description: '10 digits.',
				defaultValue: r?.mobile,
				validate: (v) => referralMobileError(v, r?.id),
			},
			{ name: 'age', label: 'Age', defaultValue: r?.age != null ? String(r.age) : undefined, validate: referralAgeError },
			{
				name: 'gender',
				type: 'select',
				label: 'Gender',
				options: ['Male', 'Female', 'Other'].map((g) => ({ label: g, value: g })),
				defaultValue: r?.gender ?? 'Male',
			},
			{ name: 'specialty', label: 'Specialty', placeholder: 'For example Orthopaedics', defaultValue: r?.specialty },
			{ name: 'clinic', label: 'Clinic / Hospital', defaultValue: r?.clinic },
			{ name: 'email', label: 'Email', defaultValue: r?.email, validate: referralEmailError },
			{ name: 'address', type: 'textarea', label: 'Address', defaultValue: r?.address },
			{
				name: 'feePercent',
				label: 'Referral fee (%)',
				description: 'Percent of the services total, added to the patient total when this doctor referred the patient.',
				defaultValue: r?.feePercent ? String(r.feePercent) : undefined,
				validate: percentError,
			},
			{
				name: 'status',
				type: 'select',
				label: 'Status',
				options: ['Active', 'Inactive'].map((v) => ({ label: v, value: v })),
				defaultValue: r && !r.active ? 'Inactive' : 'Active',
			},
		],
		onConfirm: async ({ values }) => {
			await saveReferral(values, r) // a server error is shown in the dialog
			toast.success(r ? 'Referral doctor updated' : 'Referral doctor added')
		},
	})
}

const rowActions = (r) => [
	{ label: 'Edit', icon: 'lucide-pencil', onClick: () => openForm(r) },
	{
		label: r.active ? 'Mark inactive' : 'Mark active',
		icon: r.active ? 'lucide-eye-off' : 'lucide-eye',
		onClick: async () => {
			try {
				await toggleReferral(r)
				toast.success(r.active ? 'Marked active' : 'Marked inactive')
			} catch (e) {
				toast.error(errorText(e))
			}
		},
	},
	{
		label: 'Delete',
		icon: 'lucide-trash-2',
		theme: 'red',
		onClick: () =>
			dialog.danger({
				title: 'Delete referral doctor',
				message: `Delete ${r.name}? This cannot be undone.`,
				onConfirm: async () => {
					await deleteReferral(r)
					toast.success('Referral doctor deleted')
				},
			}),
	},
]
const columns = ['minmax(0,1.2fr)', 'minmax(0,1fr)', 'minmax(0,1.2fr)', '8rem', '6.5rem', 'minmax(0,1.2fr)', '6.5rem', '3rem']
</script>

<template>
	<PageHeader>
		<PageHeaderTitle title="Referral Doctor" />
		<Button v-if="perms.referralsEdit" variant="solid" icon-left="lucide-plus" label="Add referral doctor" @click="openForm()" />
	</PageHeader>

	<PageBody description="Doctors who refer patients to the centre.">
		<div class="flex flex-wrap items-center justify-between gap-3">
			<div class="w-full max-w-sm">
				<TextInput v-model="query" type="search" placeholder="Search name, mobile, specialty or clinic">
					<template #prefix><Icon name="lucide-search" class="size-4 text-ink-gray-5" /></template>
				</TextInput>
			</div>
			<p class="text-p-sm text-ink-gray-5">{{ rows.length }} {{ rows.length === 1 ? 'doctor' : 'doctors' }}</p>
		</div>

		<EmptyState
			v-if="!rows.length"
			icon="lucide-user-plus"
			:title="query ? `No referral doctors match “${query}”` : 'No referral doctors yet'"
			:description="query ? 'Try a name, mobile number, specialty or clinic.' : 'Add the doctors who send patients your way.'"
		>
			<Button v-if="query" label="Clear search" @click="query = ''" />
			<Button v-else-if="perms.referralsEdit" variant="solid" icon-left="lucide-plus" label="Add referral doctor" @click="openForm()" />
		</EmptyState>
		<TableScroll v-else min-width="72rem">
			<List :columns="columns">
				<ListHeader>
					<ListHeaderCell>Name</ListHeaderCell>
					<ListHeaderCell>Specialty</ListHeaderCell>
					<ListHeaderCell>Clinic / Hospital</ListHeaderCell>
					<ListHeaderCell>Mobile</ListHeaderCell>
					<ListHeaderCell>Age / Gender</ListHeaderCell>
					<ListHeaderCell>Address</ListHeaderCell>
					<ListHeaderCell>Status</ListHeaderCell>
					<ListHeaderCell />
				</ListHeader>
				<ListRows :items="rows" row-key="id" v-slot="{ item: r, value }">
					<ListRow :value="value">
						<ListCell><PersonCell :name="r.name" /></ListCell>
						<ListCell>{{ r.specialty || '–' }}</ListCell>
						<ListCell>{{ r.clinic || '–' }}</ListCell>
						<ListCell>{{ r.mobile }}</ListCell>
						<ListCell>{{ r.age != null ? `${r.age} yrs` : '–' }} · {{ r.gender }}</ListCell>
						<ListCell><span class="line-clamp-2 text-ink-gray-6">{{ r.address || '–' }}</span></ListCell>
						<ListCell><Badge :theme="r.active ? 'green' : 'gray'" :label="r.active ? 'Active' : 'Inactive'" /></ListCell>
						<ListCell class="justify-end">
							<Dropdown :options="rowActions(r)" :button="{ icon: 'lucide-more-horizontal', variant: 'ghost' }" />
						</ListCell>
					</ListRow>
				</ListRows>
			</List>
		</TableScroll>
	</PageBody>
</template>
