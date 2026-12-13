<script setup>
import { computed, ref } from 'vue'
import { Button } from 'frappe-ui'
import { Editor, EditorContent, EditorFixedMenu, RichTextKit, HeadingGroup, Bold, Italic, Strike, BulletList, OrderedList, AlignLeft, AlignCenter, AlignRight, Undo, Redo, Separator } from 'frappe-ui/editor'
import { clone, elementHtml, geometry, normalizeLayout } from '../lib/reportLayout'

const props = defineProps({ error: String, disabled: Boolean, variables: { type: Array, default: () => [] } })
const layout = defineModel('layout', { type: Object, required: true })
const body = defineModel('body', { type: String, default: '' })
const editorRef = ref(null)
const selected = ref(null)
const pageSetup = ref(false)
const overflowId = ref('')
const g = computed(() => geometry(normalizeLayout(layout.value)))
const page = computed(() => layout.value.page)
const toolbar = [Undo, Redo, Separator, HeadingGroup, Separator, Bold, Italic, Strike, Separator, BulletList, OrderedList, Separator, AlignLeft, AlignCenter, AlignRight]
const patientToken = '{{ patient_name }}'
const patientIdToken = '{{ patient_id }}'
const active = computed(() => selected.value && layout.value[selected.value.region]?.find(e => e.id === selected.value.id))
const pageStyle = computed(() => ({ width: `${g.value.width}mm`, minHeight: `${g.value.height}mm` }))
const bodyStyle = computed(() => ({ top: `${g.value.bodyTop}mm`, left: `${page.value.margins.left}mm`, width: `${g.value.contentWidth}mm`, minHeight: `${Math.max(30, g.value.bodyHeight)}mm` }))

function updateElement(id, region, change) {
	const next = clone(layout.value)
	const item = next[region].find(e => e.id === id)
	if (!item) return
	Object.assign(item, change)
	layout.value = normalizeLayout(next)
}
function updatePage(change) {
	const next = clone(layout.value)
	Object.assign(next.page, change)
	layout.value = normalizeLayout(next)
}
function insertVariable(value) {
	if (active.value?.kind === 'text') updateElement(active.value.id, selected.value.region, { text: `${active.value.text}${value}` })
	else editorRef.value?.editor?.chain().focus().insertContent(value).run()
}
function setBlockFormat(key, value) {
	if (!active.value || active.value.kind !== 'text') return
	updateElement(active.value.id, selected.value.region, { [key]: value })
}
function checkTextFit(event, id) {
	const box = event.target
	overflowId.value = box.scrollHeight > box.clientHeight + 2 || box.scrollWidth > box.clientWidth + 2 ? id : ''
}
function regionStyle(name) {
	const top = name === 'header' ? page.value.margins.top : name === 'signature' ? g.value.signatureTop : g.value.footerTop
	return { top: `${top}mm`, left: `${page.value.margins.left}mm`, width: `${g.value.contentWidth}mm`, height: `${page.value[`${name}Height`]}mm` }
}
function itemStyle(item) {
	return { position: 'absolute', left: `${item.x}mm`, top: `${item.y}mm`, width: `${item.w}mm`, height: `${item.h}mm`, fontFamily: `'${item.fontFamily}', sans-serif`, fontSize: `${item.fontSize}pt`, fontWeight: item.bold ? '700' : '400', fontStyle: item.italic ? 'italic' : 'normal', textAlign: item.align, color: item.color, whiteSpace: 'pre-wrap', overflowWrap: 'anywhere', lineHeight: item.lineHeight, overflow: 'hidden' }
}
defineExpose({ insertVariable })
</script>

<template>
	<section class="template-document-editor" :class="{ 'document-error': error }">
		<div class="document-toolbar">
			<div v-if="active?.kind === 'text'" class="format-controls">
				<span class="format-context">{{ selected.region === 'header' ? 'Letterhead' : 'Footer' }}</span>
				<button type="button" :class="{ chosen: active.bold }" aria-label="Bold" @click="setBlockFormat('bold', !active.bold)"><b>B</b></button>
				<button type="button" :class="{ chosen: active.italic }" aria-label="Italic" @click="setBlockFormat('italic', !active.italic)"><i>I</i></button>
				<select :value="active.fontSize" aria-label="Font size" @change="setBlockFormat('fontSize', Number($event.target.value))"><option v-for="size in [8, 9, 10, 11, 12, 14, 16, 18, 20, 24]" :key="size" :value="size">{{ size }} pt</option></select>
				<select :value="active.align" aria-label="Alignment" @change="setBlockFormat('align', $event.target.value)"><option value="left">Left</option><option value="center">Center</option><option value="right">Right</option></select>
			</div>
			<div v-else class="body-toolbar"><EditorFixedMenu v-if="editorRef?.editor" :editor="editorRef.editor" :items="toolbar" size="sm" /></div>
			<select class="variable-picker" aria-label="Insert variable" value="" @change="insertVariable(`{{ ${$event.target.value} }}`); $event.target.value = ''"><option value="">Insert variable</option><option v-for="variable in variables" :key="variable.key" :value="variable.key">{{ variable.label }}</option></select>
			<Button class="setup-button" label="Page setup" icon-left="lucide-settings-2" @click="pageSetup = !pageSetup" />
		</div>
		<div v-if="pageSetup" class="page-setup">
			<label>Orientation <select :value="page.orientation" @change="updatePage({ orientation: $event.target.value })"><option value="portrait">Portrait</option><option value="landscape">Landscape</option></select></label>
			<label>Header height (mm) <input type="number" min="0" max="100" :value="page.headerHeight" @change="updatePage({ headerHeight: Number($event.target.value) })" /></label>
			<label>Footer height (mm) <input type="number" min="0" max="90" :value="page.footerHeight" @change="updatePage({ footerHeight: Number($event.target.value) })" /></label>
		</div>
		<div class="paper-scroll">
			<div class="document-paper" :style="pageStyle" @click.self="selected = null">
				<div v-for="name in ['header', 'signature', 'footer']" :key="name" class="document-region" :class="`region-${name}`" :style="regionStyle(name)">
					<template v-for="item in layout[name]" :key="item.id">
						<div v-if="item.kind === 'text'" class="editable-element" :class="{ selected: selected?.id === item.id, overflowing: overflowId === item.id }" :style="itemStyle(item)" contenteditable="true" spellcheck="false" @focus="selected = { id: item.id, region: name }; checkTextFit($event, item.id)" @input="checkTextFit($event, item.id)" @blur="updateElement(item.id, name, { text: $event.target.innerText })">{{ item.text }}</div>
						<div v-else class="visual-element" :class="{ selected: selected?.id === item.id }" :style="itemStyle(item)" @click="selected = { id: item.id, region: name }" v-html="elementHtml(item, { editor: true }, false)" />
					</template>
				</div>
				<div class="document-body" :style="bodyStyle" @click="selected = null">
					<div v-if="page.showPatientInfo" class="patient-placeholder">Patient: {{ patientToken }} <span>UHID: {{ patientIdToken }}</span></div>
					<Editor ref="editorRef" v-model="body" :extensions="[RichTextKit]" :editable="!disabled" v-slot="{ editor }"><EditorContent :editor="editor" data-testid="report-body-editor" class="body-content" /></Editor>
				</div>
			</div>
		</div>
		<p v-if="overflowId" class="document-error-text" role="alert">This text does not fit its box. Shorten it or increase the page area height.</p>
		<p v-if="error" class="document-error-text" role="alert">{{ error }}</p>
		<p class="document-help">Click any letterhead or footer text to edit it. Click the report body to write and format the template.</p>
	</section>
</template>

<style scoped>
.template-document-editor { border: 1px solid #e5e7eb; border-radius: 12px; overflow: hidden; background: #f3f5f8; }
.document-error { border-color: #ef4444; box-shadow: 0 0 0 2px #fee2e2; }
.document-toolbar { --ink-gray-9: #111827; --ink-gray-8: #1f2937; --ink-gray-7: #374151; --ink-gray-6: #4b5563; display: flex; align-items: center; justify-content: space-between; gap: 12px; min-height: 54px; padding: 6px 12px; background: white; color: #111827; border-bottom: 1px solid #e5e7eb; }
.body-toolbar { min-width: 0; overflow-x: auto; }
.format-controls { display: flex; align-items: center; gap: 8px; }
.format-controls button, .format-controls select { border: 1px solid #d1d5db; border-radius: 6px; padding: 5px 9px; background: white; color: #111827; }
.format-controls button.chosen { background: #dbeafe; color: #1d4ed8; }
.format-context { color: #64748b; font-size: 12px; margin-right: 8px; }
.setup-button { flex: none; }
.variable-picker { flex: none; max-width: 145px; border: 1px solid #d1d5db; border-radius: 6px; padding: 6px; font-size: 12px; background: white; color: #111827; }
.page-setup { display: flex; flex-wrap: wrap; gap: 12px; padding: 12px; background: white; border-bottom: 1px solid #e5e7eb; font-size: 12px; }
.page-setup label { display: flex; align-items: center; gap: 7px; }
.page-setup select, .page-setup input { width: 90px; padding: 5px; border: 1px solid #d1d5db; border-radius: 5px; }
.paper-scroll { overflow: auto; max-height: 85vh; padding: 22px; }
.document-paper { position: relative; margin: auto; background: white; box-shadow: 0 8px 28px #1e293b26; overflow: hidden; }
.document-region { position: absolute; }
.editable-element { cursor: text; padding: 1px; outline: none; }
.editable-element:hover { outline: 1px dashed #93c5fd; }
.editable-element.selected, .visual-element.selected { outline: 2px solid #3b82f6; }
.editable-element.overflowing { outline: 2px solid #ef4444; box-shadow: 0 0 0 3px #fee2e2; }
.visual-element { cursor: pointer; }
.document-body { position: absolute; overflow: auto; }
.patient-placeholder { display: flex; justify-content: space-between; border-bottom: 1px solid #cbd5e1; padding-bottom: 6px; margin-bottom: 16px; color: #475569; font-size: 10pt; }
.body-content { min-height: 50mm; outline: none; }
.body-content :deep(.ProseMirror) { min-height: 50mm; outline: none; font-size: 10.5pt; line-height: 1.5; }
.document-error-text { color: #b91c1c; margin: 8px 12px; font-size: 13px; }
.document-help { color: #64748b; background: white; padding: 9px 14px; font-size: 12px; }
</style>
