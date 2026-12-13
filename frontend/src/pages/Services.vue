<script setup>
import { computed } from 'vue'
import { Badge, Button, Dropdown, PageHeader, PageHeaderTitle, dialog, toast } from 'frappe-ui'
import { List, ListCell, ListHeader, ListHeaderCell, ListRow, ListRows } from 'frappe-ui/list'
import EmptyState from '../components/EmptyState.vue'
import PageBody from '../components/PageBody.vue'
import TableScroll from '../components/TableScroll.vue'
import { costError, db, deleteService, errorText, formatCost, percentError, perms, saveService, serviceNameError, toggleService } from '../lib/store'

const rows = computed(() => db.services.slice().sort((a, b) => a.name.localeCompare(b.name)))

function openForm(s) {
	dialog.prompt({
		title: s ? 'Edit service' : 'Add service',
		confirmLabel: 'Save',
		fields: [
			{
				name: 'name',
				label: 'Service name',
				required: true,
				placeholder: 'For example X-Ray, MRI, CT Scan, Sonography',
				defaultValue: s?.name,
				validate: (v) => serviceNameError(v, s?.id),
			},
			{
				name: 'cost',
				label: 'Cost (₹)',
				required: true,
				description: 'Amount in rupees.',
				defaultValue: s ? String(s.cost) : undefined,
				validate: costError,
			},
			{
				name: 'gst',
				label: 'GST / Tax (%)',
				description: 'Added on top of the cost. Leave empty for no tax.',
				defaultValue: s?.gst ? String(s.gst) : undefined,
				validate: percentError,
			},
			{ name: 'description', type: 'textarea', label: 'Description', defaultValue: s?.description },
			{
				name: 'status',
				type: 'select',
				label: 'Status',
				options: ['Active', 'Inactive'].map((v) => ({ label: v, value: v })),
				defaultValue: s && !s.active ? 'Inactive' : 'Active',
			},
		],
		onConfirm: async ({ values }) => {
			await saveService(values, s) // a server error is shown in the dialog
			toast.success(s ? 'Service updated' : 'Service added')
		},
	})
}

const rowActions = (s) => [
	{ label: 'Edit', icon: 'lucide-pencil', onClick: () => openForm(s) },
	{
		label: s.active ? 'Mark inactive' : 'Mark active',
		icon: s.active ? 'lucide-eye-off' : 'lucide-eye',
		onClick: async () => {
			try {
				await toggleService(s)
				toast.success(s.active ? 'Service marked active' : 'Service marked inactive')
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
				title: 'Delete service',
				message: `Delete ${s.name}? This cannot be undone.`,
				onConfirm: async () => {
					await deleteService(s)
					toast.success('Service deleted')
				},
			}),
	},
]
const columns = ['minmax(0,1fr)', 'minmax(0,2fr)', '8rem', '6rem', '6.5rem', '3rem']
</script>

<template>
	<PageHeader>
		<PageHeaderTitle title="Service and Cost" />
		<Button v-if="perms.servicesEdit" variant="solid" icon-left="lucide-plus" label="Add service" @click="openForm()" />
	</PageHeader>

	<PageBody description="The services the centre offers and what each one costs.">
		<EmptyState v-if="!rows.length" icon="lucide-indian-rupee" title="No services yet" description="Add the first service to build your price list.">
			<Button v-if="perms.servicesEdit" variant="solid" icon-left="lucide-plus" label="Add service" @click="openForm()" />
		</EmptyState>
		<TableScroll v-else min-width="44rem">
			<List :columns="columns">
				<ListHeader>
					<ListHeaderCell>Service</ListHeaderCell>
					<ListHeaderCell>Description</ListHeaderCell>
					<ListHeaderCell class="justify-end">Cost</ListHeaderCell>
					<ListHeaderCell class="justify-end">GST</ListHeaderCell>
					<ListHeaderCell>Status</ListHeaderCell>
					<ListHeaderCell />
				</ListHeader>
				<ListRows :items="rows" row-key="id" v-slot="{ item: s, value }">
					<ListRow :value="value">
						<ListCell class="font-medium text-ink-gray-8">{{ s.name }}</ListCell>
						<ListCell><span class="line-clamp-2 text-ink-gray-6">{{ s.description || '–' }}</span></ListCell>
						<ListCell class="justify-end font-medium tabular-nums">{{ formatCost(s.cost) }}</ListCell>
						<ListCell class="justify-end tabular-nums">{{ s.gst ? `${s.gst}%` : 'None' }}</ListCell>
						<ListCell><Badge :theme="s.active ? 'green' : 'gray'" :label="s.active ? 'Active' : 'Inactive'" /></ListCell>
						<ListCell class="justify-end">
							<Dropdown :options="rowActions(s)" :button="{ icon: 'lucide-more-horizontal', variant: 'ghost' }" />
						</ListCell>
					</ListRow>
				</ListRows>
			</List>
		</TableScroll>
	</PageBody>
</template>
