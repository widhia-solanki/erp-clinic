<script setup>
// Consistent page container: readable max width, even spacing and an optional muted description.
defineProps({ description: String })
</script>

<template>
	<div class="mx-auto w-full max-w-[1400px] space-y-5 p-4 sm:p-6">
		<p v-if="description" class="max-w-3xl text-p-base text-ink-gray-6">{{ description }}</p>
		<slot />
	</div>
</template>
