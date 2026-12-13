<script setup>
import { Avatar } from 'frappe-ui'

defineProps({ name: { type: String, required: true }, sub: String })
</script>

<template>
	<div class="flex min-w-0 items-center gap-2.5">
		<Avatar :label="name" size="md" theme="blue" />
		<div class="min-w-0">
			<p class="truncate font-medium text-ink-gray-8">{{ name }}</p>
			<p v-if="sub" class="truncate text-p-sm text-ink-gray-5">{{ sub }}</p>
		</div>
	</div>
</template>
