<script setup>
import { computed, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { onBeforeRouteLeave, useRoute, useRouter } from 'vue-router'
import { Breadcrumbs, Button, FormControl, PageHeader, toast } from 'frappe-ui'
import EmptyState from '../components/EmptyState.vue'
import PageBody from '../components/PageBody.vue'
import TemplatePageEditor from '../components/TemplatePageEditor.vue'
import TemplateVersions from '../components/TemplateVersions.vue'
import { MODALITIES, clone, legacyLayout, normalizeLayout } from '../lib/reportLayout'
import { exportConfiguration, importConfiguration } from '../lib/templateFiles'
import {
	TEMPLATE_VARIABLES,
	db,
	errorText,
	perms,
	printInfo,
	saveTemplate,
	templateBodyError,
	templateNameError,
} from '../lib/store'

const route = useRoute()
const router = useRouter()

const isNew = computed(() => route.name === 'template-new')
const template = computed(() => (isNew.value ? null : db.templates.find((t) => t.id === route.params.id)))
const notFound = computed(() => !isNew.value && !template.value)
const readOnly = computed(() => !perms.value.templatesEdit)

const clinicLayout = computed(() =>
	printInfo.value.layout ? normalizeLayout(printInfo.value.layout) : legacyLayout(printInfo.value)
)
const blank = () => ({
	name: '',
	status: 'Enabled',
	description: '',
	body: '',
	modality: '',
	isDefault: false,
	useClinicLayout: true,
	layout: clone(clinicLayout.value),
})
const fromTemplate = (t) => ({
	name: t.name,
	status: t.active ? 'Enabled' : 'Disabled',
	description: t.description,
	body: t.body,
	modality: t.modality,
	isDefault: t.isDefault,
	useClinicLayout: !t.layout,
	layout: clone(t.layout || clinicLayout.value),
})

const form = reactive(blank())
const baseline = ref(JSON.stringify(blank()))
const submitted = ref(false)

function load() {
	Object.assign(form, template.value ? fromTemplate(template.value) : blank())
	baseline.value = JSON.stringify(form)
	submitted.value = false
}
watch(() => [route.name, route.params.id], load, { immediate: true })

const dirty = computed(() => JSON.stringify(form) !== baseline.value)
const initial = computed(() => JSON.parse(baseline.value))

// An error shows once the field was edited or after the first Save attempt.
const rules = {
	name: (v) => templateNameError(v, template.value?.id),
	body: (v) => templateBodyError(v),
}
const errors = computed(() => Object.fromEntries(Object.entries(rules).map(([k, fn]) => [k, fn(form[k])])))
const shown = (k) => ((submitted.value || form[k] !== initial.value[k]) && errors.value[k]) || undefined
const valid = computed(() => Object.values(errors.value).every((e) => !e))

const saveError = ref(''),
	importInput = ref(null)
watch(saveError, message => { if (message) toast.error(message) })
let autoTimer
async function save(automatic = false) {
	if (submitting.value || (automatic === true && (isNew.value || !dirty.value))) return
	if (automatic !== true) submitted.value = true
	if (!valid.value) {
		if (automatic !== true) toast.error('Please fix the highlighted fields')
		return
	}
	submitting.value = true
	const snapshot = clone(form)
	try {
		const saved = await saveTemplate(snapshot, template.value)
		saveError.value = ''
		if (isNew.value) {
			baseline.value = JSON.stringify(snapshot)
			toast.success('Template added')
			router.replace({ name: 'template', params: { id: saved.id } })
		} else {
			baseline.value = JSON.stringify(snapshot)
			if (automatic !== true) toast.success('Template updated')
		}
	} catch (e) {
		saveError.value = errorText(e)
		if (automatic !== true) toast.error(errorText(e))
	} finally {
		submitting.value = false
		if (!isNew.value && dirty.value && !saveError.value && valid.value) {
			clearTimeout(autoTimer)
			autoTimer = setTimeout(() => save(true), 600)
		}
	}
}
const submitting = ref(false)
watch(
	form,
	() => {
		clearTimeout(autoTimer)
		if (!isNew.value && dirty.value && !readOnly.value) autoTimer = setTimeout(() => save(true), 1000)
	},
	{ deep: true }
)
watch(
	() => [form.status, form.modality],
	() => {
		if (form.status !== 'Enabled' || !form.modality) form.isDefault = false
	}
)
onBeforeUnmount(() => clearTimeout(autoTimer))

onBeforeRouteLeave(async () => {
	clearTimeout(autoTimer)
	if (!isNew.value && dirty.value) await save(true)
	if (!readOnly.value && dirty.value)
		return window.confirm('You have unsaved changes. Leave without saving?')
})

async function importFile(event) {
	const file = event.target.files[0]
	event.target.value = ''
	if (!file) return
	try {
		const value = await importConfiguration(file)
		form.layout = value.layout
		form.useClinicLayout = false
		if (value.body) form.body = value.body
		if (value.metadata)
			Object.assign(form, {
				description: value.metadata.description || '',
				modality: value.metadata.modality || '',
			})
		toast.success('Configuration imported. Review the template name and save.')
	} catch (e) {
		toast.error(e.message)
	}
}
function exportFile() {
	exportConfiguration(
		{
			layout: form.useClinicLayout ? clinicLayout.value : form.layout,
			body: form.body,
			metadata: { name: form.name, description: form.description, modality: form.modality },
		},
		form.name || 'Report template'
	)
}
function structure() {
	form.body =
		'<h1>{{ examination_name }}</h1><h2>Clinical indication</h2><p></p><h2>Technique</h2><p></p><h2>Findings</h2><p></p><h2>Measurements</h2><p></p><h2>Impression</h2><p></p><h2>Recommendations</h2><p></p>'
}

const bodyBox = ref(null)

const statusOptions = ['Enabled', 'Disabled'].map((v) => ({ label: v, value: v }))
const crumbs = computed(() => [
	{ label: 'Report Templates', route: { name: 'templates' } },
	{ label: isNew.value ? 'New template' : (template.value?.name ?? 'Not found') },
])
</script>

<template>
	<PageHeader>
		<Breadcrumbs :items="crumbs" />
		<div v-if="!notFound && !readOnly" class="flex items-center gap-2">
			<Button v-if="dirty" variant="ghost" label="Discard" @click="load" />
			<Button
				variant="solid"
				icon-left="lucide-save"
				:label="isNew ? 'Add template' : 'Save changes'"
				:disabled="!isNew && !dirty"
				@click="save"
			/>
		</div>
	</PageHeader>

	<PageBody v-if="notFound">
		<EmptyState
			icon="lucide-file-x"
			title="Template not found"
			description="It may have been deleted, or the link is wrong."
		>
			<Button label="Back to templates" @click="router.push({ name: 'templates' })" />
		</EmptyState>
	</PageBody>

	<PageBody v-else-if="readOnly">
		<EmptyState
			icon="lucide-lock"
			title="Your login can’t edit templates"
			description="Only the Owner can change report templates."
		>
			<Button label="Back to templates" @click="router.push({ name: 'templates' })" />
		</EmptyState>
	</PageBody>

	<PageBody v-else>
		<div class="flex flex-wrap items-center justify-between gap-3">
			<div class="flex flex-wrap gap-3">
				<label class="flex items-center gap-2 text-sm"
					><input
						v-model="form.useClinicLayout"
						type="checkbox"
						@change="form.layout = clone(clinicLayout)"
					/>Use reusable clinic letterhead</label
				><Button
					v-if="form.useClinicLayout"
					label="Customize this template"
					@click="form.useClinicLayout = false"
				/>
			</div>
			<div class="flex flex-wrap gap-2">
				<Button
					label="Import configuration"
					icon-left="lucide-upload"
					@click="importInput.click()"
				/><input
					ref="importInput"
					hidden
					type="file"
					accept="application/json,.json"
					@change="importFile"
				/><Button
					label="Export configuration"
					icon-left="lucide-download"
					@click="exportFile"
				/><TemplateVersions
					v-if="!isNew"
					doctype="Report Template"
					:name="template.id"
					@restored="load"
				/>
			</div>
		</div>
		<form class="grid grid-cols-1 gap-3 rounded-lg border border-outline-gray-1 bg-white p-4 md:grid-cols-4" novalidate @submit.prevent="save">
			<div class="md:col-span-2"><FormControl v-model="form.name" label="Template name" required :error="shown('name')" placeholder="For example Consultation report" /></div>
			<FormControl v-model="form.status" type="select" label="Status" :options="statusOptions" />
			<FormControl v-model="form.modality" label="Imaging modality" type="select" :options="[{ label: 'General / unspecified', value: '' }, ...MODALITIES.map((value) => ({ label: value, value }))]" />
			<div class="md:col-span-3"><FormControl v-model="form.description" label="Description" placeholder="When should this template be used?" /></div>
			<label class="flex items-center gap-2 self-center text-sm"><input v-model="form.isDefault" type="checkbox" :disabled="!form.modality || form.status !== 'Enabled'" />Default for this modality</label>
			<button type="submit" class="hidden" tabindex="-1" aria-hidden="true" />
		</form>
		<div class="my-3"><Button label="Insert imaging report structure" icon-left="lucide-list-tree" @click="structure" /></div>
		<TemplatePageEditor ref="bodyBox" v-model:layout="form.layout" v-model:body="form.body" :variables="TEMPLATE_VARIABLES" :error="shown('body')" @update:layout="form.useClinicLayout = false" />
	</PageBody>
</template>
