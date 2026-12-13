<script setup>
import { computed, onMounted, onBeforeUnmount, ref, watch } from 'vue'
import { onBeforeRouteLeave, useRouter } from 'vue-router'
import { Badge, Button, Dropdown, PageHeader, PageHeaderTitle, dialog, toast } from 'frappe-ui'
import { List, ListCell, ListHeader, ListHeaderCell, ListRow, ListRows } from 'frappe-ui/list'
import EmptyState from '../components/EmptyState.vue'
import PageBody from '../components/PageBody.vue'
import ReportLayoutEditor from '../components/ReportLayoutEditor.vue'
import TemplateVersions from '../components/TemplateVersions.vue'
import { legacyLayout, normalizeLayout } from '../lib/reportLayout'
import { exportConfiguration, importConfiguration } from '../lib/templateFiles'
import TableScroll from '../components/TableScroll.vue'
import {
	db,
	deleteTemplate,
	duplicateTemplate,
	errorText,
	fetchSettings,
	me,
	perms,
	saveReportLayout,
	toggleTemplate,
} from '../lib/store'

const router = useRouter()
const rows = computed(() => db.templates.slice().sort((a, b) => a.name.localeCompare(b.name)))
const openNew = () => router.push({ name: 'template-new' })

const rowActions = (t) => [
	{
		label: 'Edit',
		icon: 'lucide-pencil',
		onClick: () => router.push({ name: 'template', params: { id: t.id } }),
	},
	{
		label: 'Duplicate',
		icon: 'lucide-copy',
		onClick: async () => {
			try {
				const copy = await duplicateTemplate(t)
				toast.success('Template duplicated. The copy is disabled until you enable it')
				router.push({ name: 'template', params: { id: copy.id } })
			} catch (e) {
				toast.error(errorText(e))
			}
		},
	},
	{
		label: t.active ? 'Disable' : 'Enable',
		icon: t.active ? 'lucide-eye-off' : 'lucide-eye',
		onClick: async () => {
			try {
				await toggleTemplate(t)
				toast.success(t.active ? 'Template enabled' : 'Template disabled')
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
				title: 'Delete template',
				message: `Delete ${t.name}? A template that reports were written from cannot be deleted; disable it instead.`,
				onConfirm: async () => {
					await deleteTemplate(t)
					toast.success('Template deleted')
				},
			}),
	},
]
const columns = ['minmax(0,1fr)', 'minmax(0,2fr)', '6.5rem', '3rem']

/* ---------- report header and footer (printed on every report) ---------- */
const layout = ref(normalizeLayout(null))
const layoutBase = ref(JSON.stringify(layout.value))
const layoutLoaded = ref(false)
const layoutSaving = ref(false)
const layoutDirty = computed(() => JSON.stringify(layout.value) !== layoutBase.value)
const saveError = ref(''),
	importInput = ref(null)
watch(saveError, message => { if (message) toast.error(message) })
let autoTimer, savingPromise
const draftKey = `clinic-letterhead-draft:${me.value?.user}`
const saveStatus = computed(
	() =>
		saveError.value ||
		(layoutSaving.value ? 'Saving…' : layoutDirty.value ? 'Unsaved changes' : 'All changes saved')
)

onMounted(async () => {
	try {
		const doc = await fetchSettings()
		layout.value = doc.report_layout
			? normalizeLayout(doc.report_layout)
			: legacyLayout({
					name: doc.clinic_name,
					logo: doc.logo,
					header: doc.report_header,
					footer: doc.report_footer,
				})
		layoutBase.value = JSON.stringify(layout.value)
		const cached = localStorage.getItem(draftKey)
		if (cached && perms.value.templatesEdit) layout.value = normalizeLayout(cached)
	} catch (e) {
		saveError.value = errorText(e)
		toast.error(errorText(e))
	} finally {
		layoutLoaded.value = !saveError.value
	}
})
async function saveLayout() {
	if (savingPromise) return savingPromise
	if (!layoutLoaded.value || !layoutDirty.value || !perms.value.templatesEdit) return
	layoutSaving.value = true
	const saved = JSON.stringify(layout.value)
	savingPromise = (async () => {
		try {
			await saveReportLayout(JSON.parse(saved))
			layoutBase.value = saved
			saveError.value = ''
			if (!layoutDirty.value) localStorage.removeItem(draftKey)
		} catch (e) {
			saveError.value = errorText(e)
		} finally {
			layoutSaving.value = false
			savingPromise = null
			if (layoutDirty.value && !saveError.value) {
				clearTimeout(autoTimer)
				autoTimer = setTimeout(saveLayout, 600)
			}
		}
	})()
	return savingPromise
}
const discardLayout = () => {
	clearTimeout(autoTimer)
	layout.value = JSON.parse(layoutBase.value)
	saveError.value = ''
	localStorage.removeItem(draftKey)
}
watch(
	layout,
	() => {
		if (!layoutLoaded.value || !perms.value.templatesEdit) return
		clearTimeout(autoTimer)
		localStorage.setItem(draftKey, JSON.stringify(layout.value))
		autoTimer = setTimeout(saveLayout, 1000)
	},
	{ deep: true }
)
onBeforeRouteLeave(async () => {
	clearTimeout(autoTimer)
	if (layoutDirty.value) await saveLayout()
	if (layoutDirty.value)
		return window.confirm(
			'The layout could not be saved to the server. A recovery copy is kept in this browser. Leave this page?'
		)
})
onBeforeUnmount(() => clearTimeout(autoTimer))
async function importLayout(event) {
	const file = event.target.files[0]
	event.target.value = ''
	if (!file) return
	try {
		layout.value = (await importConfiguration(file)).layout
		await saveLayout()
	} catch (e) {
		toast.error(e.message)
	}
}
function restored(doc) {
	layout.value = normalizeLayout(doc.report_layout)
	layoutBase.value = JSON.stringify(layout.value)
	localStorage.removeItem(draftKey)
}

</script>

<template>
	<PageHeader>
		<PageHeaderTitle title="Report Templates" />
		<Button
			v-if="perms.templatesEdit"
			variant="solid"
			icon-left="lucide-plus"
			label="Add template"
			@click="openNew"
		/>
	</PageHeader>

	<PageBody
		description="Templates doctors pick when writing a report. Use {{ variables }} such as {{ patient_name }} and they are filled in from the patient."
	>
		<div v-if="layoutLoaded" class="mb-8 space-y-4">
			<div class="flex flex-wrap items-center justify-between gap-3">
				<div>
					<h2 class="text-lg-semibold">Reusable clinic letterhead</h2>
					<p class="mt-1 text-sm text-ink-gray-5">
						Used by templates that inherit the clinic layout. Changes save automatically.
					</p>
				</div>
				<div class="flex flex-wrap gap-2">
					<Button
						label="Export layout"
						icon-left="lucide-download"
						@click="exportConfiguration({ layout }, 'Clinic letterhead')"
					/><Button
						v-if="perms.templatesEdit"
						label="Import layout"
						icon-left="lucide-upload"
						@click="importInput.click()"
					/><input
						ref="importInput"
						hidden
						type="file"
						accept="application/json,.json"
						@change="importLayout"
					/><TemplateVersions
						v-if="perms.templatesEdit"
						doctype="Clinic Settings"
						name="Clinic Settings"
						@restored="restored"
					/>
				</div>
			</div>
			<ReportLayoutEditor v-model="layout" :disabled="!perms.templatesEdit" :save-status="saveStatus" />
			<Button v-if="saveError" label="Retry save" @click="saveLayout" />
			<div v-if="perms.templatesEdit && layoutDirty" class="flex items-center gap-2">
				<Button
					variant="solid"
					icon-left="lucide-save"
					label="Save header and footer"
					:loading="layoutSaving"
					@click="saveLayout"
				/>
				<Button variant="ghost" label="Discard" @click="discardLayout" />
			</div>
		</div>
		<EmptyState
			v-if="!rows.length"
			icon="lucide-layout-template"
			title="No templates yet"
			description="Add a template to let doctors write reports from it."
		>
			<Button
				v-if="perms.templatesEdit"
				variant="solid"
				icon-left="lucide-plus"
				label="Add template"
				@click="openNew"
			/>
		</EmptyState>
		<TableScroll v-else min-width="44rem">
			<List :columns="columns">
				<ListHeader>
					<ListHeaderCell>Template</ListHeaderCell>
					<ListHeaderCell>Description</ListHeaderCell>
					<ListHeaderCell>Status</ListHeaderCell>
					<ListHeaderCell />
				</ListHeader>
				<ListRows :items="rows" row-key="id" v-slot="{ item: t, value }">
					<ListRow :value="value" :route="{ name: 'template', params: { id: t.id } }">
						<ListCell class="font-medium text-ink-gray-8">{{ t.name }}</ListCell>
						<ListCell
							><span class="line-clamp-2 text-ink-gray-6">{{
								t.description || '–'
							}}</span></ListCell
						>
						<ListCell
							><Badge
								:theme="t.active ? 'green' : 'gray'"
								:label="t.active ? 'Enabled' : 'Disabled'"
						/></ListCell>
						<ListCell class="justify-end" @click.prevent.stop>
							<Dropdown
								v-if="perms.templatesEdit"
								:options="rowActions(t)"
								:button="{ icon: 'lucide-more-horizontal', variant: 'ghost' }"
							/>
						</ListCell>
					</ListRow>
				</ListRows>
			</List>
		</TableScroll>
	</PageBody>
</template>
