<script setup>
import { Icon } from 'frappe-ui'

defineProps({
	icon: { type: String, default: 'lucide-inbox' },
	title: { type: String, required: true },
	description: String,
})
</script>

<template>
	<div class="flex flex-col items-center rounded-lg border border-dashed border-outline-gray-2 px-6 py-14 text-center">
		<div class="mb-3 flex size-10 items-center justify-center rounded-full bg-surface-gray-2 text-ink-gray-5">
			<Icon :name="icon" class="size-5" />
		</div>
		<p class="text-p-base font-medium text-ink-gray-8">{{ title }}</p>
		<p v-if="description" class="mt-1 max-w-sm text-p-sm text-ink-gray-5">{{ description }}</p>
		<div v-if="$slots.default" class="mt-4"><slot /></div>
	</div>
</template>
