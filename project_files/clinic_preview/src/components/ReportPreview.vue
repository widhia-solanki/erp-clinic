<script setup>
import { nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { Button, toast } from 'frappe-ui'
import { pdfBlob } from '../lib/api'

const props = defineProps({ open: Boolean, request: Object })
const emit = defineEmits(['update:open'])
const frame = ref(null),
	closeButton = ref(null),
	pdfUrl = ref(''),
	error = ref(''),
	loading = ref(false),
	ready = ref(false)
let ticket = 0
let previousOverflow = ''
watch(error, message => { if (message) toast.error(message) })
function clear() {
	if (pdfUrl.value) URL.revokeObjectURL(pdfUrl.value)
	pdfUrl.value = ''
	ready.value = false
}
async function loadPdf() {
		clear()
		const mine = ++ticket
		loading.value = true
		error.value = ''
		try {
			const { kind, ...request } = props.request
			const blob = await pdfBlob(`clinic_management.report_pdf.download_${kind}_pdf`, request)
			if (mine === ticket) pdfUrl.value = URL.createObjectURL(blob)
		} catch (e) {
			if (mine === ticket) error.value = e.message
		} finally {
			if (mine === ticket) loading.value = false
		}
}
function close() { emit('update:open', false) }
function onKeydown(event) { if (event.key === 'Escape') close() }
watch(() => props.open, async open => {
	if (open) {
		previousOverflow = document.body.style.overflow
		document.body.style.overflow = 'hidden'
		window.addEventListener('keydown', onKeydown)
		await nextTick()
		closeButton.value?.$el?.focus?.()
		loadPdf()
	} else {
		ticket++
		clear()
		document.body.style.overflow = previousOverflow
		window.removeEventListener('keydown', onKeydown)
	}
})
function download() {
	const link = document.createElement('a')
	link.href = pdfUrl.value
	link.download = `${props.request?.report || 'Report preview'}.pdf`
	link.click()
}
onBeforeUnmount(() => {
	ticket++
	clear()
	document.body.style.overflow = previousOverflow
	window.removeEventListener('keydown', onKeydown)
})
</script>

<template>
	<Teleport to="body">
		<div v-if="open" role="dialog" aria-modal="true" aria-label="A4 print preview" class="fixed inset-0 z-[1000] flex flex-col bg-white">
			<header class="flex flex-wrap items-center justify-between gap-2 border-b border-gray-200 px-4 py-3 shadow-sm sm:px-6">
				<div>
					<h2 class="text-lg font-semibold">A4 print preview</h2>
					<p class="text-xs text-gray-500">Print at actual size (100%) on A4 paper.</p>
				</div>
				<div class="flex flex-wrap items-center gap-2">
					<a v-if="pdfUrl" :href="pdfUrl" target="_blank" rel="noopener" class="rounded px-3 py-2 text-sm text-blue-600">Open PDF</a>
					<Button icon-left="lucide-printer" label="Print" :disabled="!ready || !!error" @click="frame?.contentWindow?.print()" />
					<Button variant="solid" icon-left="lucide-download" label="Download PDF" :disabled="!pdfUrl || !!error" @click="download" />
					<Button ref="closeButton" label="Close" @click="close" />
				</div>
			</header>
			<div v-if="loading" class="flex flex-1 items-center justify-center text-sm text-gray-500">Preparing the PDF…</div>
			<div v-else-if="error" class="flex flex-1 flex-col items-center justify-center gap-3 text-sm text-gray-700">
				<p>Preview could not be loaded.</p>
				<Button label="Try again" @click="loadPdf" />
			</div>
			<iframe v-if="pdfUrl" ref="frame" :src="pdfUrl" title="Paginated A4 report PDF preview" class="min-h-0 w-full flex-1 border-0" @load="ready = true" />
		</div>
	</Teleport>
</template>
