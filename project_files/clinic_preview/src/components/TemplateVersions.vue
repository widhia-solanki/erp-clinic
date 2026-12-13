<script setup>
import { ref, watch } from 'vue'
import { Button, Dialog, toast } from 'frappe-ui'
import { fetchTemplateVersions, restoreTemplateVersion } from '../lib/store'
const props = defineProps({ doctype: String, name: String }),
	emit = defineEmits(['restored'])
const open = ref(false),
	rows = ref([]),
	selected = ref(null),
	error = ref(''),
	loading = ref(false)
watch(error, message => { if (message) toast.error(message) })
async function show() {
	open.value = true
	loading.value = true
	error.value = ''
	try {
		rows.value = (await fetchTemplateVersions(props.doctype, props.name)).reverse()
		selected.value = rows.value[0] || null
	} catch (e) {
		error.value = e.message
	} finally {
		loading.value = false
	}
}
async function restore() {
	if (!selected.value) return
	loading.value = true
	try {
		const doc = await restoreTemplateVersion(props.doctype, props.name, selected.value.revision)
		emit('restored', doc)
		toast.success('Previous version restored as a new revision')
		open.value = false
	} catch (e) {
		error.value = e.message
	} finally {
		loading.value = false
	}
}
</script>
<template>
	<Button icon-left="lucide-history" label="Version history" @click="show" /><Dialog
		v-model:open="open"
		title="Template versions"
		size="3xl"
		>
		<p v-if="!rows.length" class="py-6 text-sm text-ink-gray-5">
			{{ loading ? 'Loading…' : 'Previous versions appear after a saved change.' }}
		</p>
		<div v-else class="grid grid-cols-1 gap-4 sm:grid-cols-3">
			<div class="max-h-80 space-y-2 overflow-auto">
				<button
					v-for="v in rows"
					:key="v.revision"
					class="w-full rounded border p-3 text-left text-sm"
					:class="
						selected?.revision === v.revision ? 'border-blue-400 bg-blue-50' : 'border-gray-200'
					"
					@click="selected = v"
				>
					Version {{ v.revision
					}}<span class="mt-1 block text-xs text-gray-500"
						>{{ v.saved_at }}<br />{{ v.saved_by }}</span
					>
				</button>
			</div>
			<pre
				class="max-h-80 overflow-auto whitespace-pre-wrap rounded bg-gray-50 p-3 text-xs sm:col-span-2"
				>{{ selected?.data.body || JSON.stringify(selected?.data, null, 2) }}</pre
			>
		</div>
		<template #actions
			><div class="flex justify-end gap-2">
				<Button label="Cancel" @click="open = false" /><Button
					label="Restore selected version"
					variant="solid"
					:loading="loading"
					:disabled="!selected"
					@click="restore"
				/></div></template
	></Dialog>
</template>
