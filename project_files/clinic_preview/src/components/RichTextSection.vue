<script setup>
// A collapsible section with a rich text editor (bold, lists, link, image, table...)
// used for the report header and footer. The value is HTML.
import { ref } from 'vue'
import { Icon } from 'frappe-ui'
import {
	AlignLeft, Blockquote, Bold, BulletList, Editor, EditorContent, EditorFixedMenu, FontColor, HeadingGroup, InsertImage,
	InsertLink, InsertTable, Italic, OrderedList, RichTextKit, Separator, Strike,
} from 'frappe-ui/editor'
import { upload } from '../lib/api'

defineProps({
	title: { type: String, required: true },
	label: { type: String, required: true },
	description: { type: String, default: '' },
	disabled: { type: Boolean, default: false },
	placeholder: { type: String, default: '' },
})
const model = defineModel({ type: String, default: '' })
const open = ref(true)

const extensions = [RichTextKit]
const toolbar = [
	HeadingGroup, Separator, Bold, Italic, Strike, FontColor, Separator, Blockquote, InsertLink, InsertImage, Separator,
	OrderedList, BulletList, AlignLeft, InsertTable,
]
// Pictures dropped or picked in the editor are stored as public files.
async function uploadImage(file) {
	const file_url = await upload(file)
	return { file_url, file_name: file.name, file_type: file.type, file_size: file.size }
}
</script>

<template>
	<section class="rounded-lg border border-outline-gray-1 p-5">
		<button
			type="button"
			class="flex w-full items-center gap-2 text-left text-lg-semibold text-ink-gray-9 focus-visible:outline focus-visible:outline-2 focus-visible:outline-outline-gray-3"
			:aria-expanded="open"
			@click="open = !open"
		>
			{{ title }}
			<Icon :name="open ? 'lucide-chevron-up' : 'lucide-chevron-down'" class="size-4 text-ink-gray-6" />
		</button>
		<div v-show="open" class="mt-4 space-y-1.5">
			<label class="block text-p-sm text-ink-gray-5">{{ label }}</label>
			<div class="overflow-hidden rounded-md border border-outline-gray-1 bg-surface-gray-1">
				<Editor v-model="model" :extensions="extensions" :editable="!disabled" :placeholder="placeholder" :upload-function="uploadImage" v-slot="{ editor }">
					<div v-if="!disabled" class="overflow-x-auto border-b border-outline-gray-1 bg-surface-white p-1">
						<EditorFixedMenu :editor="editor" :items="toolbar" size="sm" />
					</div>
					<EditorContent :editor="editor" class="max-h-72 min-h-32 overflow-auto px-3 py-2" />
				</Editor>
			</div>
			<p v-if="description" class="text-p-sm text-ink-gray-5">{{ description }}</p>
		</div>
	</section>
</template>
