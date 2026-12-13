<script setup>
// Patient registrations and billing come directly from the live analytics API.
import { computed, ref, watch, onMounted, onUnmounted } from 'vue'
import { Button, Icon, PageHeader, PageHeaderTitle, TabButtons, toast } from 'frappe-ui'
import { AreaChart, BarChart, DonutChart, NumberCard } from 'frappe-ui/charts'
import PageBody from '../components/PageBody.vue'
import { addDays, apptVersion, errorText, fetchAnalytics, formatCost, iso } from '../lib/store'

const days = ref(30)
const periodOptions = [
	{ label: '7 days', value: 7 },
	{ label: '30 days', value: 30 },
	{ label: '90 days', value: 90 },
]
const period = computed(() => `last ${days.value} days`)

const data = ref(null)
const loading = ref(true)
const error = ref('')
watch(error, message => { if (message) toast.error(message) })
let refreshTimer
let disposed = false
let request = 0
async function load() {
	if (disposed) return
	const mine = ++request
	loading.value = true
	error.value = ''
	try {
		const now = new Date()
		const start = addDays(now, 1 - days.value)
		const current = await fetchAnalytics(iso(start), iso(now))
		if (mine === request) data.value = current
	} catch (e) {
		if (mine === request) error.value = errorText(e)
	} finally {
		if (mine === request) loading.value = false
	}
}
watch([days, apptVersion], load, { immediate: true })
const refresh = () => { if (!document.hidden && !loading.value) load() }
onMounted(() => {
	refreshTimer = setInterval(refresh, 30000)
	window.addEventListener('focus', refresh)
	document.addEventListener('visibilitychange', refresh)
})
onUnmounted(() => {
	disposed = true
	request++
	clearInterval(refreshTimer)
	window.removeEventListener('focus', refresh)
	document.removeEventListener('visibilitychange', refresh)
})

const rupee = (v) => formatCost(v)

/* ---------- patient registrations ---------- */
const visits = computed(() => {
	const d = data.value
	if (!d) return []
	return [
		{ title: 'Total patients', value: d.patients.total },
		{ title: 'Added today', value: d.patients.registered_today },
		{ title: 'Added in period', value: d.patients.registered_in_range },
	]
})
const registrationsPerDay = computed(() => (data.value?.daily ?? []).map((r) => ({ date: r.date, patients: r.registrations })))

/* ---------- revenue (Owner only; the server sends none to other roles) ---------- */
const rev = computed(() => data.value?.revenue ?? null)
const money = computed(() => {
	const r = rev.value
	if (!r) return []
	return [
		{ title: 'Billed', value: r.billed, prefix: '₹' },
		{ title: 'Collected (paid)', value: r.collected, prefix: '₹' },
		{ title: 'Pending payment', value: r.pending, prefix: '₹', negativeIsBetter: true },
		{ title: 'Bills', value: r.bills },
	]
})
const revenuePerDay = computed(() => (rev.value?.by_day ?? []).map((r) => ({ date: r.date, Billed: r.billed, Collected: r.collected })))
const paidVsPending = computed(() => (rev.value ? [{ status: 'Collected', amount: rev.value.collected }, { status: 'Pending', amount: rev.value.pending }] : []))
const byMode = computed(() => Object.entries(rev.value?.by_mode ?? {}).map(([mode, amount]) => ({ mode, amount })))
const byService = computed(() => (rev.value?.by_service ?? []).map((r) => ({ service: r.service, amount: r.amount })))
const axis = { format: (v) => rupee(v) }
</script>

<template>
	<PageHeader>
		<PageHeaderTitle title="Analytics" />
		<div class="flex items-center gap-2"><TabButtons v-model="days" :options="periodOptions" /><Button label="Refresh" :loading="loading" @click="load" /></div>
	</PageHeader>
	<PageBody>
		<p v-if="error" class="flex items-center gap-1.5 text-p-base text-ink-red-4" role="alert">
			<Icon name="lucide-circle-alert" class="size-4" /> {{ error }}
			<Button size="sm" variant="ghost" label="Try again" @click="load" />
		</p>
		<p v-else-if="loading && !data" class="text-p-sm text-ink-gray-5">Loading analytics…</p>

		<template v-else-if="data">
			<section class="space-y-4 rounded-lg border border-outline-gray-1 p-5">
				<h2 class="flex items-center gap-2 text-lg-semibold text-ink-gray-9"><Icon name="lucide-users" class="size-4 text-ink-gray-6" /> Patients</h2>
				<div class="grid grid-cols-1 gap-4 sm:grid-cols-3">
					<NumberCard v-for="k in visits" :key="k.title" v-bind="k" />
				</div>
				<div>
					<div class="h-64"><AreaChart :title="`Patients added per day (${period})`" :data="registrationsPerDay" x="date" :y="['patients']" /></div>
				</div>
			</section>

			<section v-if="rev" class="space-y-4 rounded-lg border border-outline-gray-1 p-5">
				<h2 class="flex items-center gap-2 text-lg-semibold text-ink-gray-9"><Icon name="lucide-indian-rupee" class="size-4 text-ink-gray-6" /> Revenue</h2>
				<div class="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
					<NumberCard v-for="k in money" :key="k.title" v-bind="k" />
				</div>
				<div class="grid grid-cols-1 gap-4 xl:grid-cols-3">
					<div class="h-80 xl:col-span-2"><BarChart :title="`Revenue per day (${period})`" :data="revenuePerDay" x="date" :y="['Billed', 'Collected']" :y-axis="axis" /></div>
					<div class="h-80"><DonutChart title="Collected and pending" :data="paidVsPending" category="status" value="amount" /></div>
					<div class="h-80 xl:col-span-2"><BarChart title="Revenue by service" :data="byService" x="service" :y="['amount']" :y-axis="axis" horizontal /></div>
					<div class="h-80"><DonutChart title="Collected by payment mode" :data="byMode" category="mode" value="amount" /></div>
				</div>
			</section>
		</template>
	</PageBody>
</template>
