<script setup>
import { ref } from 'vue'
import { Editor, EditorContent, EditorFixedMenu, RichTextKit, HeadingGroup, Bold, Italic, Strike, BulletList, OrderedList, AlignLeft, AlignCenter, AlignRight, Undo, Redo, Separator } from 'frappe-ui/editor'

defineProps({ label: { type: String, required: true }, disabled: Boolean, error: String })
const model = defineModel({ type: String, default: '' })
const editorRef = ref(null)
function insertVariable(value) {
	const editor = editorRef.value?.editor
	if (editor) editor.chain().focus().insertContent(value).run()
	else model.value += `<p>${value}</p>`
}
defineExpose({ insertVariable })
const toolbar = [Undo, Redo, Separator, HeadingGroup, Separator, Bold, Italic, Strike, Separator, BulletList, OrderedList, Separator, AlignLeft, AlignCenter, AlignRight]
</script>

<template>
	<div class="space-y-2">
		<label class="block text-sm font-medium">{{ label }}</label>
		<div class="overflow-hidden rounded-md border bg-white" :class="error ? 'border-red-400' : 'border-gray-200'">
			<Editor ref="editorRef" v-model="model" :extensions="[RichTextKit]" :editable="!disabled" v-slot="{ editor }">
				<div v-if="!disabled" class="overflow-x-auto border-b border-gray-200 p-1"><EditorFixedMenu :editor="editor" :items="toolbar" size="sm" /></div>
				<EditorContent :editor="editor" data-testid="report-body-editor" class="max-h-[55vh] min-h-64 overflow-auto px-4 py-3" />
			</Editor>
		</div>
		<p v-if="error" class="text-sm text-red-700" role="alert">{{ error }}</p>
	</div>
</template>
