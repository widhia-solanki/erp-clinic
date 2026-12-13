<script setup>
// Lets wide tables scroll sideways on narrow screens instead of squashing the columns.
defineProps({ minWidth: { type: String, default: '56rem' } })
</script>

<template>
	<div class="overflow-x-auto">
		<div :style="{ minWidth }"><slot /></div>
	</div>
</template>
