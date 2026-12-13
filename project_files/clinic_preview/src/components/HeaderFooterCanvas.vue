<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { Button, Icon } from 'frappe-ui'
import { upload } from '../lib/api'

const props = defineProps({ title: String, items: Array, disabled: Boolean, description: String })
const model = defineModel({ type: String, default: '' })
const layers = ref([])
const selected = ref(null)
const imageInput = ref(null)
const canvas = ref(null)
const draggingPalette = ref(null)
const draggingLayer = ref(null)
const fileBusy = ref(false)
let syncing = false
let lastSaved = null
let paletteWasDragged = false
let nextId = 1

const size = computed(() => props.title === 'Footer' ? 'aspect-[3.3/1]' : 'aspect-[3.3/1]')
const parse = (html) => {
	if (!html) return []
	const doc = new DOMParser().parseFromString(html, 'text/html')
	const nodes = [...doc.body.children]
	if (nodes.length && nodes.every((n) => n.hasAttribute('data-canvas-item'))) {
		return nodes.map((n) => ({
			id: nextId++, kind: n.dataset.kind === 'image' ? 'image' : 'text',
			html: n.innerHTML, src: n.querySelector('img')?.getAttribute('src') || '',
			x: Number(n.dataset.x) || 0, y: Number(n.dataset.y) || 0,
			w: Number(n.dataset.w) || 45, h: Number(n.dataset.h) || 24, fontSize: Number(n.dataset.fontSize) || 16,
		}))
	}
	return [{ id: nextId++, kind: 'text', html, x: 0, y: 0, w: 100, h: 24, fontSize: 14 }]
}
function syncFromModel(value) {
	if (syncing || value === lastSaved) return
	layers.value = parse(value)
	selected.value = layers.value[0]?.id ?? null
}
watch(model, syncFromModel, { immediate: true })
function persist() {
	syncing = true
	model.value = layers.value.map((l) => {
		const content = l.kind === 'image'
			? `<img src="${String(l.src || '').replace(/&/g, '&amp;').replace(/"/g, '&quot;')}" alt="" style="width:100%;height:100%;object-fit:cover;display:block">`
			: l.html
		return `<div data-canvas-item="1" data-kind="${l.kind}" data-x="${Math.round(l.x)}" data-y="${Math.round(l.y)}" data-w="${Math.round(l.w)}" data-h="${Math.round(l.h)}" data-font-size="${Math.round(l.fontSize)}" style="position:absolute;left:${l.x}%;top:${l.y}%;width:${l.w}%;height:${l.h}%;font-size:${l.fontSize}px">${content}</div>`
	}).join('')
	lastSaved = model.value
	queueMicrotask(() => { syncing = false })
}
function point(event) {
	const r = canvas.value.getBoundingClientRect()
	return { x: Math.max(0, Math.min(94, (event.clientX - r.left) / r.width * 100)), y: Math.max(0, Math.min(88, (event.clientY - r.top) / r.height * 100)) }
}
function addText(at = { x: 6, y: 10 }) {
	const l = { id: nextId++, kind: 'text', html: '<p>Type your text</p>', x: at.x, y: at.y, w: 42, h: 24, fontSize: 16 }
	layers.value.push(l); selected.value = l.id; persist()
}
function startPalette(event, kind) {
	draggingPalette.value = kind
	paletteWasDragged = true
	event.dataTransfer?.setData('text/plain', kind)
	event.dataTransfer?.setDragImage?.(event.currentTarget, 18, 18)
}
function addTextButton() {
	if (paletteWasDragged) { paletteWasDragged = false; return }
	addText()
}
function canvasDrop(event) {
	event.preventDefault()
	const p = point(event)
	const kind = event.dataTransfer?.getData('text/plain') || draggingPalette.value
	draggingPalette.value = null
	if (kind === 'text') addText(p)
	else if (kind === 'image') imageInput.value?.click()
	else if (event.dataTransfer?.files?.length) addFiles([...event.dataTransfer.files], p)
}
function startMove(event, layer) {
	if (props.disabled || event.target.closest('[contenteditable="true"]')) return
	event.preventDefault(); event.stopPropagation()
	selected.value = layer.id
	const p = point(event)
	draggingLayer.value = { id: layer.id, dx: p.x - layer.x, dy: p.y - layer.y }
	window.addEventListener('pointermove', moveLayer)
	window.addEventListener('pointerup', stopMove, { once: true })
}
function moveLayer(event) {
	if (!draggingLayer.value) return
	const l = layers.value.find((v) => v.id === draggingLayer.value.id)
	if (!l) return
	const p = point(event)
	l.x = Math.max(0, Math.min(100 - l.w, p.x - draggingLayer.value.dx))
	l.y = Math.max(0, Math.min(94, p.y - draggingLayer.value.dy))
}
function stopMove() {
	window.removeEventListener('pointermove', moveLayer)
	if (draggingLayer.value) persist()
	draggingLayer.value = null
}
function commitText(layer, event) { layer.html = event.currentTarget.innerHTML; persist() }
function startResize(event, layer) {
	event.preventDefault(); event.stopPropagation()
	const p = point(event)
	draggingLayer.value = { id: layer.id, resize: true, x: p.x, y: p.y, w: layer.w, h: layer.h }
	window.addEventListener('pointermove', resizeLayer)
	window.addEventListener('pointerup', stopResize, { once: true })
}
function resizeLayer(event) {
	if (!draggingLayer.value?.resize) return
	const l = layers.value.find((v) => v.id === draggingLayer.value.id)
	if (!l) return
	const p = point(event), start = draggingLayer.value
	l.w = Math.max(8, Math.min(100 - l.x, start.w + p.x - start.x))
	l.h = Math.max(8, Math.min(100 - l.y, start.h + p.y - start.y))
}
function stopResize() {
	window.removeEventListener('pointermove', resizeLayer)
	if (draggingLayer.value) persist()
	draggingLayer.value = null
}
function removeSelected() {
	layers.value = layers.value.filter((l) => l.id !== selected.value)
	selected.value = layers.value.at(-1)?.id ?? null
	persist()
}
async function addFiles(files, at = { x: 8, y: 10 }) {
	const file = files.find((f) => f.type.startsWith('image/'))
	if (!file) return
	fileBusy.value = true
	try {
		const result = await upload(file)
		const l = { id: nextId++, kind: 'image', src: result, html: '', x: at.x, y: at.y, w: 28, h: 30, fontSize: 16 }
		layers.value.push(l); selected.value = l.id; persist()
	} finally { fileBusy.value = false }
}
function onFileChange(event) { const files = [...(event.target.files || [])]; event.target.value = ''; if (files.length) addFiles(files) }
onBeforeUnmount(() => { window.removeEventListener('pointermove', moveLayer); window.removeEventListener('pointermove', resizeLayer) })
</script>

<template>
	<section class="overflow-hidden rounded-xl border border-outline-gray-1 bg-surface-white">
		<header class="border-b border-outline-gray-1 px-5 py-4"><h2 class="text-lg-semibold text-ink-gray-9">{{ title }}</h2><p class="mt-1 text-p-sm text-ink-gray-5">{{ description }}</p></header>
		<div class="grid gap-4 bg-surface-gray-1 p-4 lg:grid-cols-[190px_minmax(0,1fr)_210px] lg:p-5">
			<aside v-if="!disabled" class="space-y-2">
				<p class="px-1 text-p-sm font-medium text-ink-gray-6">Add to {{ title.toLowerCase() }}</p>
				<button draggable="true" class="flex w-full cursor-grab items-center gap-2 rounded-lg border border-outline-gray-1 bg-surface-white px-3 py-3 text-left text-p-sm text-ink-gray-8" @dragstart="startPalette($event, 'text')" @dragend="setTimeout(() => paletteWasDragged = false, 0)" @click="addTextButton"><Icon name="lucide-type" class="size-4" />Text block</button>
				<button class="flex w-full items-center gap-2 rounded-lg border border-outline-gray-1 bg-surface-white px-3 py-3 text-left text-p-sm text-ink-gray-8" @click="imageInput?.click()"><Icon name="lucide-image-plus" class="size-4" />{{ fileBusy ? 'Uploading…' : 'Upload image' }}</button>
				<input ref="imageInput" class="hidden" type="file" accept="image/*" @change="onFileChange" />
				<p class="px-1 pt-2 text-xs text-ink-gray-5">Drag blocks onto the canvas. Select and drag to position them.</p>
			</aside>
			<div class="min-w-0 rounded-lg border border-dashed border-outline-gray-2 bg-[#f5f3ef] p-3 sm:p-5" @dragover.prevent @drop="canvasDrop">
				<div ref="canvas" class="relative mx-auto w-full max-w-3xl overflow-hidden rounded-sm bg-white shadow-md ring-1 ring-black/5" :class="size" @pointerdown.self="selected = null">
					<div v-for="layer in layers" :key="layer.id" class="absolute cursor-move select-none overflow-hidden rounded-sm text-ink-gray-9" :class="selected === layer.id && !disabled ? 'z-10 ring-2 ring-blue-500' : ''" :style="{ left: `${layer.x}%`, top: `${layer.y}%`, width: `${layer.w}%`, height: `${layer.h}%`, fontSize: `${layer.fontSize}px`, lineHeight: 1.25 }" @pointerdown="startMove($event, layer)" @click.stop="selected = layer.id">
						<img v-if="layer.kind === 'image'" :src="layer.src" alt="" class="pointer-events-none block h-full w-full object-cover" />
						<div v-else :contenteditable="!disabled && selected === layer.id" :suppress-contenteditable-warning="true" class="h-full cursor-text whitespace-pre-wrap break-words p-1 outline-none" @blur="commitText(layer, $event)" v-html="layer.html" />
						<button v-if="!disabled && selected === layer.id" type="button" aria-label="Resize block" class="absolute bottom-0 right-0 z-20 size-4 cursor-nwse-resize rounded-tl border border-blue-600 bg-white" @pointerdown="startResize($event, layer)"><Icon name="lucide-move-diagonal-2" class="size-3 text-blue-600" /></button>
					</div>
					<div v-if="!layers.length" class="absolute inset-0 flex items-center justify-center text-center text-sm text-ink-gray-5">Drop text or an image anywhere on the footer</div>
				</div>
			</div>
			<aside v-if="!disabled" class="rounded-lg border border-outline-gray-1 bg-surface-white p-4">
				<template v-if="layers.find((l) => l.id === selected)">
					<h3 class="text-sm font-semibold text-ink-gray-8">Selected block</h3>
					<label class="mt-4 block text-xs text-ink-gray-6">Width <span class="float-right">{{ Math.round(layers.find((l) => l.id === selected).w) }}%</span></label>
					<input v-model.number="layers.find((l) => l.id === selected).w" type="range" min="10" max="100" class="mt-2 w-full" @input="persist" />
					<label class="mt-4 block text-xs text-ink-gray-6">Height <span class="float-right">{{ Math.round(layers.find((l) => l.id === selected).h) }}%</span></label>
					<input v-model.number="layers.find((l) => l.id === selected).h" type="range" min="8" max="100" class="mt-2 w-full" @input="persist" />
					<template v-if="layers.find((l) => l.id === selected).kind === 'text'"><label class="mt-4 block text-xs text-ink-gray-6">Font size</label><input v-model.number="layers.find((l) => l.id === selected).fontSize" type="number" min="8" max="72" class="mt-1 w-full rounded border border-outline-gray-1 px-2 py-1" @input="persist" /></template>
					<Button class="mt-5" variant="outline" theme="red" icon-left="lucide-trash-2" label="Delete block" @click="removeSelected" />
				</template>
				<p v-else class="text-sm text-ink-gray-5">Select a block to adjust its size or remove it.</p>
			</aside>
		</div>
	</section>
</template>
