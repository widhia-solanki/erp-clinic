<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { Button, Icon, toast } from 'frappe-ui'
import { upload } from '../lib/api'
import { sampleValues } from '../lib/store'
import {
	MM,
	FONTS,
	clone,
	clamp,
	element,
	elementHtml,
	fontBase,
	geometry,
	normalizeLayout,
	renderReport,
	uid,
} from '../lib/reportLayout'
import ReportPreview from './ReportPreview.vue'
const props = defineProps({
	title: { type: String, default: 'Report letterhead' },
	disabled: Boolean,
	body: {
		type: String,
		default:
			'# ULTRASOUND ABDOMEN\n\n## Clinical indication\nClinical details as provided by the referring doctor.\n\n## Findings\nEnter the observations and measurements for this examination.\n\n## Impression\nThe reporting doctor completes and reviews this section.',
	},
	saveStatus: String,
})
const model = defineModel({ type: Object, required: true })
const layout = ref(normalizeLayout(model.value)),
	region = ref('header'),
	selected = ref(null)
const stage = ref(null),
	paper = ref(null),
	rendered = ref(null),
	imageInput = ref(null),
	textInput = ref(null)
const zoom = ref(0.65),
	grid = ref(false),
	snap = ref(true),
	guides = ref({}),
	pageNumber = ref(1),
	pageCount = ref(1),
	renderError = ref(''),
	errorElement = ref(''),
	previewOpen = ref(false)
const uploading = ref(false),
	undo = ref([]),
	redo = ref([]),
	clipboard = ref(null)
let baseline = JSON.stringify(layout.value),
	timer,
	ticket = 0,
	drag = null,
	observer
const g = computed(() => geometry(layout.value)),
	elements = computed(() => layout.value[region.value] || []),
	active = computed(() => elements.value.find((e) => e.id === selected.value))
const values = computed(() => ({
	...sampleValues(),
	page_number: pageNumber.value,
	total_pages: pageCount.value,
	editor: true,
}))
const regionTop = computed(() =>
	region.value === 'header'
		? layout.value.page.margins.top
		: region.value === 'signature'
			? g.value.signatureTop
			: g.value.footerTop
)
const regionHeight = computed(() => layout.value.page[`${region.value}Height`] || 0)
const handles = ['nw', 'n', 'ne', 'e', 'se', 's', 'sw', 'w']
const palette = [
	{ kind: 'text', label: 'Text block', icon: 'type' },
	{ kind: 'image', label: 'Image / logo / stamp', icon: 'image-plus' },
	{ kind: 'line', label: 'Separator line', icon: 'minus' },
	{ kind: 'rect', label: 'Rectangle', icon: 'square' },
	{ kind: 'ellipse', label: 'Ellipse', icon: 'circle' },
	{ kind: 'qr', label: 'Verification QR', icon: 'qr-code' },
	{ kind: 'signature', label: 'Doctor Signature Block', icon: 'signature' },
]
const fields = [
	'clinic_name',
	'clinic_address',
	'clinic_phone',
	'clinic_email',
	'doctor_name',
	'doctor_qualifications',
	'doctor_registration',
	'patient_name',
	'patient_id',
	'report_date',
	'report_time',
	'examination_name',
	'page_number',
	'total_pages',
]
watch(
	model,
	(v) => {
		if (JSON.stringify(v) !== JSON.stringify(layout.value)) {
			layout.value = normalizeLayout(v)
			baseline = JSON.stringify(layout.value)
			undo.value = []
			redo.value = []
		}
	},
	{ deep: true }
)
watch(
	[layout, () => props.body],
	() => {
		clearTimeout(timer)
		timer = setTimeout(draw, 130)
	},
	{ deep: true }
)
watch(pageNumber, showPage)
function commit() {
	layout.value = normalizeLayout(layout.value)
	const next = JSON.stringify(layout.value)
	if (next === baseline) return
	undo.value.push(baseline)
	if (undo.value.length > 60) undo.value.shift()
	redo.value = []
	baseline = next
	model.value = clone(layout.value)
}
function history(direction) {
	const from = direction === 'undo' ? undo : redo,
		to = direction === 'undo' ? redo : undo
	if (!from.value.length || props.disabled) return
	to.value.push(baseline)
	baseline = from.value.pop()
	layout.value = JSON.parse(baseline)
	model.value = clone(layout.value)
	selected.value = null
}
function switchRegion(name) {
	region.value = name
	selected.value = null
}
async function draw() {
	if (!rendered.value) return
	const mine = ++ticket
	try {
		const result = await renderReport(rendered.value, {
			layout: clone(layout.value),
			body: props.body,
			values: { ...sampleValues(), editor: true },
			fontBase,
			mode: 'editor',
		})
		if (mine !== ticket) return
		rendered.value.querySelectorAll('.report-region').forEach((el) => { el.style.visibility = 'hidden' })
		pageCount.value = result.pages
		pageNumber.value = Math.min(pageNumber.value, result.pages)
		renderError.value = ''
		errorElement.value = ''
		showPage()
	} catch (e) {
		if (mine === ticket) {
			const id = e.message.match(/\[element:([^\]]+)\]/)?.[1]
			errorElement.value = id || ''
			const location = ['header', 'footer', 'signature'].find((name) => layout.value[name].some((item) => item.id === id))
			if (location) { region.value = location; selected.value = id }
			renderError.value = id ? `Text in the ${location || 'report'} area is too long for its box. Widen the highlighted box, increase its height, or reduce its font size.` : e.message
		}
	}
}
function showPage() {
	rendered.value?.querySelectorAll('.report-page').forEach((el, i) => {
		el.style.display = i + 1 === pageNumber.value ? '' : 'none'
	})
}
function fit() {
	if (stage.value)
		zoom.value = Math.min(1, Math.max(0.25, (stage.value.clientWidth - 56) / (g.value.width * MM)))
}
function point(event) {
	const r = paper.value.getBoundingClientRect()
	return {
		x: (event.clientX - r.left) / (MM * zoom.value) - layout.value.page.margins.left,
		y: (event.clientY - r.top) / (MM * zoom.value) - regionTop.value,
	}
}
function add(kind, at = { x: 3, y: 3 }, text) {
	if (props.disabled) return
	if (kind === 'signature') region.value = 'signature'
	if (kind === 'image') return imageInput.value?.click()
	const e = element(kind, { ...at, ...(text ? { text } : {}) })
	if (kind === 'signature')
		Object.assign(e, { x: Math.max(0, g.value.contentWidth - 77), y: 0, w: 77, h: 32, fontSize: 8 })
	e.w = Math.min(e.w, g.value.contentWidth)
	e.h = Math.min(e.h, regionHeight.value)
	layout.value[region.value].push(e)
	selected.value = e.id
	commit()
	stage.value?.focus()
}
function paletteDrag(event, kind, text) {
	event.dataTransfer.setData('application/x-report-element', JSON.stringify({ kind, text }))
	event.dataTransfer.effectAllowed = 'copy'
}
function drop(event, target) {
	if (props.disabled) return
	region.value = target
	const at = point(event)
	if (event.dataTransfer.files.length) return addImage(event.dataTransfer.files[0], at)
	try {
		const v = JSON.parse(event.dataTransfer.getData('application/x-report-element'))
		add(v.kind, at, v.text)
	} catch {}
}
function start(event, e, handle) {
	if (props.disabled) return
	selected.value = e.id
	if (e.locked || event.button !== 0) return
	event.preventDefault()
	event.stopPropagation()
	stage.value?.focus()
	drag = { id: e.id, start: point(event), original: clone(e), handle }
	window.addEventListener('pointermove', move)
	window.addEventListener('pointerup', stop, { once: true })
	window.addEventListener('pointercancel', stop, { once: true })
}
function nearest(value, candidates) {
	const matches = candidates
		.filter((v) => Math.abs(v - value) < 1.2)
		.sort((a, b) => Math.abs(a - value) - Math.abs(b - value))
	return matches[0] ?? value
}
function move(event) {
	const e = active.value
	if (!drag || !e) return
	const p = point(event),
		o = drag.original,
		dx = p.x - drag.start.x,
		dy = p.y - drag.start.y
	guides.value = {}
	if (drag.handle) {
		const handle = drag.handle
		let x = o.x,
			y = o.y,
			w = o.w,
			h = o.h
		if (handle.includes('e')) w += dx
		if (handle.includes('s')) h += dy
		if (handle.includes('w')) {
			x += dx
			w -= dx
		}
		if (handle.includes('n')) {
			y += dy
			h -= dy
		}
		if (e.keepAspect && ['image', 'qr', 'signature'].includes(e.kind) && handle.length === 2) {
			h = (w * o.h) / o.w
			if (handle.includes('n')) y = o.y + o.h - h
		}
		x = clamp(x, 0, o.x + o.w - 1)
		y = clamp(y, 0, Math.max(0, o.y + o.h - 0.2))
		Object.assign(e, {
			x,
			y,
			w: clamp(w, 1, g.value.contentWidth - x),
			h: clamp(h, 0.2, regionHeight.value - y),
		})
	} else {
		let x = clamp(o.x + dx, 0, g.value.contentWidth - e.w),
			y = clamp(o.y + dy, 0, Math.max(0, regionHeight.value - e.h))
		if (snap.value && !event.altKey) {
			const others = elements.value.filter((v) => v.id !== e.id),
				xs = [
					0,
					g.value.contentWidth / 2,
					g.value.contentWidth,
					...others.flatMap((v) => [v.x, v.x + v.w / 2, v.x + v.w]),
				],
				ys = [
					0,
					regionHeight.value / 2,
					regionHeight.value,
					...others.flatMap((v) => [v.y, v.y + v.h / 2, v.y + v.h]),
				]
			for (const [key, list, offsets] of [
				['x', xs, [0, e.w / 2, e.w]],
				['y', ys, [0, e.h / 2, e.h]],
			]) {
				let value = key === 'x' ? x : y
				for (const offset of offsets) {
					const match = nearest(value + offset, list)
					if (match !== value + offset) {
						value = match - offset
						guides.value[key] = match
						break
					}
				}
				if (key === 'x') x = clamp(value, 0, g.value.contentWidth - e.w)
				else y = clamp(value, 0, Math.max(0, regionHeight.value - e.h))
			}
		}
		e.x = x
		e.y = y
	}
}
function stop() {
	window.removeEventListener('pointermove', move)
	window.removeEventListener('pointerup', stop)
	window.removeEventListener('pointercancel', stop)
	if (drag) commit()
	drag = null
	guides.value = {}
}
function remove() {
	if (!active.value || active.value.locked || props.disabled) return
	layout.value[region.value] = elements.value.filter((e) => e.id !== selected.value)
	selected.value = null
	commit()
}
function copy() {
	if (active.value) clipboard.value = clone(active.value)
}
function paste() {
	if (!clipboard.value || props.disabled) return
	const e = {
		...clone(clipboard.value),
		id: uid(),
		x: clipboard.value.x + 3,
		y: clipboard.value.y + 3,
		locked: false,
	}
	layout.value[region.value].push(e)
	selected.value = e.id
	commit()
}
function order(delta) {
	if (!active.value || active.value.locked) return
	const list = elements.value,
		i = list.findIndex((e) => e.id === selected.value),
		[e] = list.splice(i, 1)
	list.splice(clamp(i + delta, 0, list.length), 0, e)
	commit()
}
function align(axis, pos) {
	if (!active.value || active.value.locked) return
	const e = active.value,
		length = axis === 'x' ? g.value.contentWidth : regionHeight.value,
		size = axis === 'x' ? e.w : e.h
	e[axis] = pos === 'start' ? 0 : pos === 'center' ? (length - size) / 2 : length - size
	commit()
}
function keydown(event) {
	if (props.disabled || event.target.closest('input,textarea,select,[contenteditable=true]')) return
	const mod = event.ctrlKey || event.metaKey,
		key = event.key.toLowerCase()
	if (mod && ['z', 'y', 'c', 'v', 'd'].includes(key)) {
		event.preventDefault()
		if (key === 'z') history(event.shiftKey ? 'redo' : 'undo')
		if (key === 'y') history('redo')
		if (key === 'c') copy()
		if (key === 'v') paste()
		if (key === 'd') {
			copy()
			paste()
		}
		return
	}
	if (key === 'delete' || key === 'backspace') {
		event.preventDefault()
		remove()
	}
	if (key === 'escape') selected.value = null
	if (active.value && !active.value.locked && event.key.startsWith('Arrow')) {
		event.preventDefault()
		const step = event.shiftKey ? 5 : 0.5
		active.value.x += event.key === 'ArrowLeft' ? -step : event.key === 'ArrowRight' ? step : 0
		active.value.y += event.key === 'ArrowUp' ? -step : event.key === 'ArrowDown' ? step : 0
		commit()
	}
}
async function addImage(file, at = { x: 2, y: 2 }) {
	if (!/^image\/(png|jpeg|webp)$/.test(file.type) || file.size > 8 * 1024 * 1024)
		return toast.error('Choose PNG, JPG or WebP up to 8 MB.')
	uploading.value = true
	try {
		const src = await upload(file, { privateFile: true, attachToClinic: true }),
			img = new Image()
		img.src = src
		await img.decode()
		const h = Math.min(24, regionHeight.value),
			w = Math.min(g.value.contentWidth, (h * img.naturalWidth) / img.naturalHeight),
			e = element('image', { src, ...at, w, h })
		layout.value[region.value].push(e)
		selected.value = e.id
		commit()
	} catch (e) {
		toast.error(e.message)
	} finally {
		uploading.value = false
	}
}
function fileChange(event) {
	const file = event.target.files[0]
	event.target.value = ''
	if (file) addImage(file)
}
function visible(name) {
	const p = layout.value.page
	return name === 'header'
		? p.repeatHeader || pageNumber.value === 1
		: name === 'signature'
			? p.signatureEveryPage || pageNumber.value === pageCount.value
			: p.repeatFooter || pageNumber.value === pageCount.value
}
onMounted(async () => {
	await nextTick()
	observer = new ResizeObserver(() => {
		if (!drag) fit()
	})
	observer.observe(stage.value)
	fit()
	draw()
})
onBeforeUnmount(() => {
	stop()
	clearTimeout(timer)
	observer?.disconnect()
	ticket++
	document.querySelector('style[data-report-styles]')?.remove()
})
</script>

<template>
	<section class="report-editor" @keydown="keydown">
		<header class="editor-heading">
			<div>
				<h2>{{ title }}</h2>
				<p>Design A4 headers, footers and a reserved doctor signature area.</p>
			</div>
			<span role="status">{{ saveStatus }}</span>
		</header>
		<p v-if="renderError" class="editor-error" role="alert">{{ renderError }}</p>
		<div class="editor-toolbar">
			<div class="region-tabs">
				<button
					v-for="name in ['header', 'signature', 'footer']"
					:key="name"
					:class="{ chosen: region === name }"
					@click="switchRegion(name)"
				>
					{{ name === 'signature' ? 'Signature area' : name }}
				</button>
			</div>
			<div class="toolbar-actions">
				<Button
					icon="lucide-undo-2"
					aria-label="Undo"
					:disabled="!undo.length || disabled"
					@click="history('undo')"
				/><Button
					icon="lucide-redo-2"
					aria-label="Redo"
					:disabled="!redo.length || disabled"
					@click="history('redo')"
				/><label><input v-model="snap" type="checkbox" />Snap</label
				><label><input v-model="grid" type="checkbox" />Grid</label
				><Button
					icon="lucide-minus"
					aria-label="Zoom out"
					@click="zoom = Math.max(0.25, zoom - 0.1)"
				/><span>{{ Math.round(zoom * 100) }}%</span
				><Button
					icon="lucide-plus"
					aria-label="Zoom in"
					@click="zoom = Math.min(2, zoom + 0.1)"
				/><Button label="Fit" @click="fit" /><Button
					icon-left="lucide-eye"
					label="Print preview"
					@click="previewOpen = true"
				/>
			</div>
		</div>
		<div class="editor-panels">
			<aside class="elements-panel">
				<h3>Elements</h3>
				<button
					v-for="item in palette"
					:key="item.kind"
					:disabled="disabled || uploading"
					draggable="true"
					class="palette-item"
					@dragstart="paletteDrag($event, item.kind)"
					@click="add(item.kind)"
				>
					<Icon :name="'lucide-' + item.icon" class="size-4" />{{ item.label }}</button
				><input
					ref="imageInput"
					type="file"
					accept="image/png,image/jpeg,image/webp"
					hidden
					@change="fileChange"
				/>
				<h3 class="panel-section">Dynamic fields</h3>
				<p class="hint">Click or drag into the active region.</p>
				<div class="field-palette">
					<button
						v-for="key in fields"
						:key="key"
						:disabled="disabled"
						draggable="true"
						@dragstart="paletteDrag($event, 'text', '{{ ' + key + ' }}')"
						@click="add('text', undefined, '{{ ' + key + ' }}')"
					>
						{{ key.replaceAll('_', ' ') }}
					</button>
				</div>
				<h3 class="panel-section">Layers</h3>
				<button
					v-for="e in [...elements].reverse()"
					:key="e.id"
					class="layer-row"
					:class="{ chosen: selected === e.id }"
					@click="selected = e.id"
				>
					<Icon :name="e.locked ? 'lucide-lock' : 'lucide-layers'" class="size-3.5" /><span>{{
						e.kind === 'text' ? e.text.slice(0, 26) : e.kind
					}}</span>
				</button>
				<p class="hint panel-section">
					Double-click text to edit. Arrow keys move 0.5 mm; Shift moves 5 mm. Hold Alt to bypass
					snapping.
				</p>
			</aside>
			<div ref="stage" class="canvas-stage" tabindex="0" aria-label="A4 report design canvas">
				<div
					class="paper-mat"
					:style="{ width: g.width * MM * zoom + 'px', height: g.height * MM * zoom + 'px' }"
				>
					<div
						ref="paper"
						class="editor-paper"
						:style="{
							width: g.width + 'mm',
							height: g.height + 'mm',
							transform: `scale(${zoom})`,
						}"
					>
						<div class="horizontal-ruler">
							<span
								v-for="n in Math.floor(g.width / 10) + 1"
								:key="n"
								:style="{ left: (n - 1) * 10 + 'mm' }"
								>{{ (n - 1) * 10 }}</span
							>
						</div>
						<div class="vertical-ruler">
							<span
								v-for="n in Math.floor(g.height / 10) + 1"
								:key="n"
								:style="{ top: (n - 1) * 10 + 'mm' }"
								>{{ (n - 1) * 10 }}</span
							>
						</div>
						<div ref="rendered" class="canvas-body-preview" />
						<div
							class="safe-margin"
							:style="{
								top: layout.page.margins.top + 'mm',
								left: layout.page.margins.left + 'mm',
								right: layout.page.margins.right + 'mm',
								bottom: layout.page.margins.bottom + 'mm',
							}"
						/>
						<template v-for="name in ['header', 'signature', 'footer']" :key="name"
							><div
								v-if="layout.page[name + 'Height'] > 0 && visible(name)"
								class="design-region"
								:class="{ active: region === name, 'show-grid': grid }"
								:data-region="name"
								:style="{
									left: layout.page.margins.left + 'mm',
									top:
										(name === 'header'
											? layout.page.margins.top
											: name === 'signature'
												? g.signatureTop
												: g.footerTop) + 'mm',
									width: g.contentWidth + 'mm',
									height: layout.page[name + 'Height'] + 'mm',
								}"
								@dragover.prevent
								@drop.prevent.stop="drop($event, name)"
								@pointerdown.self="switchRegion(name)"
							>
								<span class="region-label"
									>{{ name }} ·
									{{ Math.round(layout.page[name + 'Height'] * 10) / 10 }} mm</span
								>
								<div
									v-for="e in layout[name]"
									:key="e.id"
									class="design-element"
									:class="{
										selected: selected === e.id && region === name && !disabled,
										error: errorElement === e.id,
										locked: e.locked,
									}"
									:style="{
										left: e.x + 'mm',
										top: e.y + 'mm',
										width: e.w + 'mm',
										height: e.h + 'mm',
									}"
									:data-element-id="e.id"
									@pointerdown="
										($event) => {
											region = name
											start($event, e)
										}
									"
									@dblclick="
										($event) => {
											selected = e.id
											nextTick(() => textInput?.focus())
										}
									"
								>
									<div class="element-content" v-html="elementHtml(e, values, false)" />
									<template
										v-if="selected === e.id && region === name && !e.locked && !disabled"
										><button
											v-for="handle in handles"
											:key="handle"
											class="resize-handle"
											:class="'handle-' + handle"
											:aria-label="'Resize ' + handle"
											@pointerdown.stop="start($event, e, handle)"
									/></template>
								</div>
								<div
									v-if="region === name && guides.x != null"
									class="snap-guide vertical"
									:style="{ left: guides.x + 'mm' }"
								/>
								<div
									v-if="region === name && guides.y != null"
									class="snap-guide horizontal"
									:style="{ top: guides.y + 'mm' }"
								/></div
						></template>
						<span
							class="body-region-label"
							:style="{ top: g.bodyTop - 2.5 + 'mm', left: layout.page.margins.left + 'mm' }"
							>REPORT BODY · automatic pagination</span
						>
					</div>
				</div>
				<div class="page-controls">
					<Button
						icon="lucide-chevron-left"
						aria-label="Previous page"
						:disabled="pageNumber <= 1"
						@click="pageNumber--"
					/><span
						>Page {{ pageNumber }} of {{ pageCount }} · A4 {{ layout.page.orientation }} ·
						{{ g.width }} × {{ g.height }} mm</span
					><Button
						icon="lucide-chevron-right"
						aria-label="Next page"
						:disabled="pageNumber >= pageCount"
						@click="pageNumber++"
					/>
				</div>
			</div>
			<aside class="properties-panel">
				<template v-if="active"
					><div class="property-heading">
						<h3>Selected {{ active.kind }}</h3>
						<button
							:disabled="disabled"
							:aria-label="active.locked ? 'Unlock element' : 'Lock element'"
							@click="
								($event) => {
									active.locked = !active.locked
									commit()
								}
							"
						>
							<Icon :name="active.locked ? 'lucide-lock' : 'lucide-lock-open'" class="size-4" />
						</button>
					</div>
					<fieldset :disabled="disabled || active.locked">
						<div class="property-grid">
							<label v-for="key in ['x', 'y', 'w', 'h']" :key="key"
								>{{ { x: 'X (mm)', y: 'Y (mm)', w: 'Width (mm)', h: 'Height (mm)' }[key]
								}}<input
									v-model.number="active[key]"
									type="number"
									step=".1"
									min="0"
									@change="commit"
							/></label>
						</div>
						<template v-if="active.kind === 'text' || active.kind === 'signature'"
							><label v-if="active.kind === 'text'"
								>Text<textarea
									ref="textInput"
									v-model="active.text"
									rows="4"
									@change="commit"
								/></label
							><label
								>Font<select v-model="active.fontFamily" @change="commit">
									<option v-for="font in FONTS" :key="font">{{ font }}</option>
								</select></label
							>
							<div class="property-grid">
								<label
									>Size (pt)<input
										v-model.number="active.fontSize"
										type="number"
										min="5"
										max="72"
										step=".5"
										@change="commit" /></label
								><label
									>Line height<input
										v-model.number="active.lineHeight"
										type="number"
										min="1"
										max="3"
										step=".05"
										@change="commit" /></label
								><label
									>Colour<input
										v-model="active.color"
										type="color"
										@input="commit" /></label
								><label
									>Letter spacing<input
										v-model.number="active.letterSpacing"
										type="number"
										step=".1"
										@change="commit"
								/></label>
							</div>
							<div class="property-buttons">
								<button
									:class="{ chosen: active.bold }"
									@click="
										($event) => {
											active.bold = !active.bold
											commit()
										}
									"
								>
									<b>B</b></button
								><button
									:class="{ chosen: active.italic }"
									@click="
										($event) => {
											active.italic = !active.italic
											commit()
										}
									"
								>
									<i>I</i></button
								><button
									v-for="a in ['left', 'center', 'right']"
									:key="a"
									:aria-label="'Text align ' + a"
									:class="{ chosen: active.align === a }"
									@click="
										($event) => {
											active.align = a
											commit()
										}
									"
								>
									<Icon :name="'lucide-align-' + a" class="size-4" />
								</button>
							</div>
							<label
								>Vertical alignment<select v-model="active.valign" @change="commit">
									<option value="top">Top</option>
									<option value="middle">Middle</option>
									<option value="bottom">Bottom</option>
								</select></label
							></template
						>
						<label v-if="active.kind === 'qr'"
							>QR content<textarea v-model="active.text" rows="2" @change="commit" /></label
						><template v-if="active.kind === 'image'"
							><label
								>Image fit<select v-model="active.fit" @change="commit">
									<option value="contain">Contain (full image)</option>
									<option value="cover">Cover (crop to fill)</option>
								</select></label
							><label class="check-label"
								><input v-model="active.keepAspect" type="checkbox" @change="commit" />Keep
								aspect ratio</label
							></template
						><label v-if="['line', 'rect', 'ellipse'].includes(active.kind)"
							>Fill<input v-model="active.fill" type="color" @input="commit"
						/></label>
						<div class="property-grid">
							<label
								>Opacity<input
									v-model.number="active.opacity"
									type="number"
									min="0"
									max="1"
									step=".05"
									@change="commit" /></label
							><label
								>Padding (mm)<input
									v-model.number="active.padding"
									type="number"
									min="0"
									max="10"
									step=".5"
									@change="commit" /></label
							><label
								>Border (mm)<input
									v-model.number="active.borderWidth"
									type="number"
									min="0"
									max="3"
									step=".1"
									@change="commit" /></label
							><label
								>Border colour<input
									v-model="active.borderColor"
									type="color"
									@input="commit"
							/></label>
						</div>
						<h3 class="panel-section">Align to region</h3>
						<div class="property-buttons">
							<button
								v-for="pos in ['start', 'center', 'end']"
								:key="'x' + pos"
								:aria-label="'Horizontal ' + pos"
								@click="align('x', pos)"
							>
								{{ { start: 'Left', center: 'Centre', end: 'Right' }[pos] }}</button
							><button
								v-for="pos in ['start', 'center', 'end']"
								:key="'y' + pos"
								:aria-label="'Vertical ' + pos"
								@click="align('y', pos)"
							>
								{{ { start: 'Top', center: 'Middle', end: 'Bottom' }[pos] }}
							</button>
						</div>
						<div class="property-buttons">
							<Button icon="lucide-copy" aria-label="Copy element" @click="copy" /><Button
								icon="lucide-clipboard-paste"
								aria-label="Paste element"
								:disabled="!clipboard"
								@click="paste"
							/><Button
								icon="lucide-copy-plus"
								aria-label="Duplicate element"
								@click="
									($event) => {
										copy()
										paste()
									}
								"
							/><Button
								icon="lucide-arrow-up-to-line"
								aria-label="Bring forward"
								@click="order(1)"
							/><Button
								icon="lucide-arrow-down-to-line"
								aria-label="Send backward"
								@click="order(-1)"
							/><Button icon="lucide-trash-2" aria-label="Delete element" @click="remove" />
						</div>
					</fieldset>
					<button class="back-page" @click="selected = null">Page properties</button></template
				>
				<template v-else
					><h3>Page setup</h3>
					<fieldset :disabled="disabled">
						<label
							>Page orientation<select
								v-model="layout.page.orientation"
								@change="
									($event) => {
										commit()
										fit()
									}
								"
							>
								<option value="portrait">Portrait</option>
								<option value="landscape">Landscape</option>
							</select></label
						>
						<details class="advanced-page-settings">
							<summary>More page settings</summary>
						<h3 class="panel-section">Margins (mm)</h3>
						<div class="property-grid">
							<label v-for="side in ['top', 'right', 'bottom', 'left']" :key="side"
								>{{ side
								}}<input
									v-model.number="layout.page.margins[side]"
									type="number"
									min="5"
									max="30"
									step=".5"
									@change="commit"
							/></label>
						</div>
						<label
							v-for="item in [
								{ key: 'headerHeight', label: 'Header height', max: 100 },
								{ key: 'signatureHeight', label: 'Signature area', max: 50 },
								{ key: 'footerHeight', label: 'Footer height', max: 90 },
								{ key: 'gap', label: 'Region gap', max: 10 },
							]"
							:key="item.key"
							>{{ item.label }} (mm)<input
								v-model.number="layout.page[item.key]"
								type="number"
								:min="item.key === 'signatureHeight' ? 20 : item.key === 'gap' ? 2 : 0"
								:max="item.max"
								step=".5"
								@change="commit" /></label
						><label
							v-for="item in [
								{ key: 'repeatHeader', label: 'Repeat header' },
								{ key: 'repeatFooter', label: 'Repeat footer' },
								{ key: 'signatureEveryPage', label: 'Signature on every page' },
								{ key: 'showPatientInfo', label: 'Show patient information' },
								{ key: 'repeatPatientInfo', label: 'Repeat patient information' },
							]"
							:key="item.key"
							class="check-label"
							><input v-model="layout.page[item.key]" type="checkbox" @change="commit" />{{
								item.label
							}}</label
						>
						<h3 class="panel-section">Report body</h3>
						<label
							>Font<select v-model="layout.page.fontFamily" @change="commit">
								<option v-for="font in FONTS" :key="font">{{ font }}</option>
							</select></label
						>
						<div class="property-grid">
							<label
								>Size (pt)<input
									v-model.number="layout.page.fontSize"
									type="number"
									min="8"
									max="20"
									step=".5"
									@change="commit" /></label
							><label
								>Line height<input
									v-model.number="layout.page.lineHeight"
									type="number"
									min="1.1"
									max="2.5"
									step=".1"
									@change="commit"
							/></label>
						</div>
						</details>
					</fieldset>
				</template
				>
			</aside>
		</div>
		<ReportPreview v-model:open="previewOpen" :request="{ kind: 'template', layout, body }" />
	</section>
</template>

<style scoped>
.report-editor {
	border: 1px solid #e5e7eb;
	border-radius: 12px;
	overflow: hidden;
	background: white;
	color: #1f2937;
}
.editor-heading {
	display: flex;
	justify-content: space-between;
	align-items: center;
	padding: 16px 20px;
	gap: 12px;
	border-bottom: 1px solid #e5e7eb;
}
.editor-heading h2 {
	font-weight: 600;
	font-size: 17px;
}
.editor-heading p,
.editor-heading > span {
	font-size: 12px;
	color: #6b7280;
	margin-top: 4px;
}
.editor-toolbar {
	display: flex;
	flex-wrap: wrap;
	align-items: center;
	justify-content: space-between;
	gap: 10px;
	padding: 10px 14px;
	border-bottom: 1px solid #e5e7eb;
}
.region-tabs,
.toolbar-actions {
	display: flex;
	align-items: center;
	gap: 5px;
	font-size: 12px;
	flex-wrap: wrap;
}
.region-tabs button {
	padding: 7px 11px;
	border-radius: 6px;
	text-transform: capitalize;
}
.chosen {
	background: #e8efff !important;
	color: #1d4ed8 !important;
}
.toolbar-actions label {
	display: flex;
	align-items: center;
	gap: 4px;
	margin-right: 5px;
}
.editor-panels {
	display: grid;
	grid-template-columns: 180px minmax(240px, 1fr) 220px;
	min-height: 660px;
}
.elements-panel,
.properties-panel {
	padding: 16px 12px;
	max-height: 850px;
	overflow-y: auto;
	font-size: 12px;
	background: white;
}
.elements-panel {
	border-right: 1px solid #e5e7eb;
}
.properties-panel {
	border-left: 1px solid #e5e7eb;
}
.editor-panels h3 {
	font-weight: 600;
	color: #374151;
	font-size: 13px;
}
.panel-section {
	margin-top: 20px !important;
}
.advanced-page-settings {
	margin-top: 16px;
	border-top: 1px solid #e5e7eb;
	padding-top: 12px;
}
.advanced-page-settings summary {
	cursor: pointer;
	font-weight: 600;
	color: #4b5563;
}
.palette-item {
	display: flex;
	align-items: center;
	gap: 8px;
	border: 1px solid #e5e7eb;
	border-radius: 7px;
	padding: 10px 8px;
	width: 100%;
	text-align: left;
	margin-top: 7px;
	background: white;
	cursor: grab;
	font-size: 12px;
}
.palette-item:disabled {
	opacity: 0.5;
	cursor: default;
}
.field-palette {
	display: flex;
	flex-wrap: wrap;
	gap: 5px;
	margin-top: 8px;
}
.field-palette button {
	padding: 4px 6px;
	border: 1px solid #e5e7eb;
	border-radius: 4px;
	color: #4b5563;
	font-size: 11px;
	text-align: left;
	cursor: grab;
}
.hint {
	font-size: 11px;
	line-height: 1.6;
	color: #6b7280;
	margin-top: 7px;
}
.layer-row {
	display: flex;
	gap: 6px;
	align-items: center;
	padding: 7px 5px;
	width: 100%;
	text-align: left;
	border-radius: 4px;
}
.layer-row span {
	overflow: hidden;
	text-overflow: ellipsis;
	white-space: nowrap;
}
.canvas-stage {
	overflow: auto;
	background: #f0efec;
	max-height: 850px;
	min-height: 660px;
	padding: 36px 26px 18px;
	outline: none;
}
.paper-mat {
	position: relative;
	margin: 0 auto;
}
.editor-paper {
	position: absolute;
	top: 0;
	left: 0;
	background: white;
	box-shadow: 0 2px 15px #0002;
	transform-origin: top left;
}
.canvas-body-preview {
	position: absolute;
	inset: 0;
	pointer-events: none;
}
.safe-margin {
	position: absolute;
	border: 0.2mm dashed #d1d5db;
	pointer-events: none;
}
.design-region {
	position: absolute;
	outline: 0.2mm dashed #b8c1cd;
	background: #f9fafb20;
}
.design-region.active {
	outline-color: #60a5fa;
	background-color: #eff6ff20;
}
.region-label,
.body-region-label {
	position: absolute;
	top: -3mm;
	left: 0;
	font: 7pt sans-serif;
	color: #64748b;
	pointer-events: none;
	white-space: nowrap;
	text-transform: uppercase;
	letter-spacing: 0.3pt;
}
.show-grid {
	background-image:
		linear-gradient(#60a5fa22 0.2mm, transparent 0.2mm),
		linear-gradient(90deg, #60a5fa22 0.2mm, transparent 0.2mm);
	background-size: 5mm 5mm;
}
.design-element {
	position: absolute;
	cursor: move;
	touch-action: none;
	user-select: none;
}
.design-element.locked {
	cursor: default;
}
.design-element.selected {
	outline: 0.4mm solid #3b82f6;
	z-index: 101;
}
.design-element.error {
	outline: 0.7mm solid #dc2626;
	box-shadow: 0 0 0 1.5mm #dc262644;
	z-index: 102;
}
.element-content {
	pointer-events: none;
	width: 100%;
	height: 100%;
}
.resize-handle {
	position: absolute;
	width: 2.5mm;
	height: 2.5mm;
	background: white;
	border: 0.35mm solid #3b82f6;
	z-index: 102;
}
.handle-nw {
	top: -1.25mm;
	left: -1.25mm;
	cursor: nwse-resize;
}
.handle-n {
	top: -1.25mm;
	left: calc(50% - 1.25mm);
	cursor: ns-resize;
}
.handle-ne {
	top: -1.25mm;
	right: -1.25mm;
	cursor: nesw-resize;
}
.handle-e {
	top: calc(50% - 1.25mm);
	right: -1.25mm;
	cursor: ew-resize;
}
.handle-se {
	bottom: -1.25mm;
	right: -1.25mm;
	cursor: nwse-resize;
}
.handle-s {
	bottom: -1.25mm;
	left: calc(50% - 1.25mm);
	cursor: ns-resize;
}
.handle-sw {
	bottom: -1.25mm;
	left: -1.25mm;
	cursor: nesw-resize;
}
.handle-w {
	top: calc(50% - 1.25mm);
	left: -1.25mm;
	cursor: ew-resize;
}
.snap-guide {
	position: absolute;
	background: #ec4899;
	pointer-events: none;
	z-index: 200;
}
.snap-guide.vertical {
	top: 0;
	bottom: 0;
	width: 0.2mm;
}
.snap-guide.horizontal {
	left: 0;
	right: 0;
	height: 0.2mm;
}
.horizontal-ruler {
	position: absolute;
	left: 0;
	right: 0;
	top: -6mm;
	height: 4mm;
	border-bottom: 0.2mm solid #adb5bd;
	background: repeating-linear-gradient(90deg, #adb5bd 0 0.2mm, transparent 0.2mm 5mm);
}
.vertical-ruler {
	position: absolute;
	left: -6mm;
	top: 0;
	bottom: 0;
	width: 4mm;
	border-right: 0.2mm solid #adb5bd;
	background: repeating-linear-gradient(#adb5bd 0 0.2mm, transparent 0.2mm 5mm);
}
.horizontal-ruler span,
.vertical-ruler span {
	position: absolute;
	font: 6pt sans-serif;
	color: #687483;
	background: #f0efec;
	line-height: 3mm;
}
.horizontal-ruler span {
	top: 0;
}
.vertical-ruler span {
	left: 0;
	writing-mode: vertical-rl;
}
.page-controls {
	display: flex;
	justify-content: center;
	align-items: center;
	gap: 8px;
	font-size: 11px;
	margin-top: 16px;
	color: #6b7280;
}
.property-heading {
	display: flex;
	align-items: center;
	justify-content: space-between;
	margin-bottom: 10px;
}
.property-grid {
	display: grid;
	grid-template-columns: 1fr 1fr;
	gap: 8px;
}
.properties-panel label {
	display: block;
	font-size: 11px;
	color: #4b5563;
	margin-top: 10px;
}
.properties-panel input:not([type='checkbox']),
.properties-panel select,
.properties-panel textarea {
	display: block;
	width: 100%;
	margin-top: 5px;
	border: 1px solid #d1d5db;
	border-radius: 5px;
	padding: 6px;
	font-size: 12px;
	color: #1f2937;
	background: white;
	min-width: 0;
}
.properties-panel input[type='color'] {
	height: 30px;
	padding: 3px;
}
.properties-panel .check-label {
	display: flex;
	gap: 7px;
	align-items: center;
	line-height: 1.4;
}
.property-buttons {
	display: flex;
	gap: 5px;
	margin-top: 12px;
	flex-wrap: wrap;
}
.property-buttons > button {
	padding: 7px;
	border: 1px solid #e5e7eb;
	border-radius: 5px;
}
.properties-panel fieldset:disabled {
	opacity: 0.55;
}
.back-page {
	color: #2563eb;
	text-align: left;
	margin-top: 16px;
	font-size: 12px;
}
.editor-error {
	color: #b91c1c;
	font-size: 12px;
	padding: 12px;
	background: #fef2f2;
	border-radius: 6px;
	margin-top: 12px;
}
@media (max-width: 1100px) {
	.editor-panels {
		grid-template-columns: 150px minmax(220px, 1fr) 185px;
	}
	.elements-panel,
	.properties-panel {
		padding: 12px 9px;
	}
	.palette-item {
		font-size: 11px;
	}
}
@media (max-width: 800px) {
	.editor-panels {
		grid-template-columns: 140px minmax(0, 1fr);
	}
	.properties-panel {
		grid-column: 1/-1;
		max-height: 420px;
		border-top: 1px solid #e5e7eb;
		border-left: 0;
	}
	.properties-panel fieldset {
		display: grid;
		grid-template-columns: 1fr 1fr;
		gap: 0 12px;
	}
	.canvas-stage {
		padding: 30px 20px;
		min-height: 500px;
	}
	.elements-panel {
		max-height: 650px;
	}
	.editor-heading {
		padding: 14px;
	}
	.page-controls {
		text-align: center;
	}
}
</style>
