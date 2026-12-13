<script setup>
import { onBeforeUnmount, ref, watch } from 'vue'
import { Button, Dialog, toast } from 'frappe-ui'
import * as api from '../lib/api'
import ReportPreview from './ReportPreview.vue'
const props = defineProps({ open: Boolean, reportId: String }),
	emit = defineEmits(['update:open', 'signed'])
const password = ref(''),
	reviewed = ref(false),
	error = ref(''),
	busy = ref(false),
	saved = ref(null),
	profile = ref(null),
	preview = ref(false)
watch(error, message => { if (message) toast.error(message) })
let ticket = 0
watch(
	() => props.open,
	async (open) => {
		password.value = ''
		reviewed.value = false
		error.value = ''
		saved.value = null
		if (!open) {
			ticket++
			return
		}
		const mine = ++ticket
		busy.value = true
		try {
			const [report, doctor] = await Promise.all([
				api.get('Clinic Report', props.reportId),
				api.call('clinic_management.authorization.my_signing_profile'),
			])
			if (mine === ticket) {
				saved.value = report
				profile.value = doctor
				if (report.doctor !== doctor.doctor)
					error.value = 'Only the responsible doctor can sign using their own login.'
				else if (!doctor.active || !doctor.has_signature || !doctor.pin_set)
					error.value =
						'Complete and activate your signature in Settings → Signature & Security first.'
			}
		} catch (e) {
			if (mine === ticket) error.value = e.message
		} finally {
			if (mine === ticket) busy.value = false
		}
	}
)
async function sign() {
	if (!reviewed.value || !/^\d{4}$/.test(password.value)) return
	busy.value = true
	try {
		const result = await api.call(
			'clinic_management.authorization.sign_report',
			{ report: props.reportId, password: password.value, modified: saved.value.modified },
			{ post: true }
		)
		if (!result.ok) {
			error.value = result.message
			return
		}
		toast.success('Report successfully signed & finalized')
		emit('signed', result)
		emit('update:open', false)
	} catch (e) {
		error.value = e.message
	} finally {
		password.value = ''
		busy.value = false
	}
}
onBeforeUnmount(() => (password.value = ''))
watch(preview, value => { if (value) password.value = '' })
function updateOpen(value) { if (!preview.value) emit('update:open', value) }
</script>
<template>
	<Dialog
		:open="open && !preview"
		title="Sign & Finalize Report"
		icon="lucide-shield-check"
		size="lg"
		@update:open="updateOpen"
		><div class="space-y-4">
			<p class="text-sm leading-6 text-ink-gray-6">
				Review the saved report, then authorize it with your personal signing PIN. The signed version
				will be preserved and corrections will require an amendment.
			</p>
			<p v-if="saved" class="rounded bg-gray-50 p-3 text-sm">
				<b>{{ saved.name }}</b> · {{ saved.patient_name }}<br />{{ saved.examination_name }} · Version
				{{ saved.report_version || 1 }}<br />Responsible doctor: {{ saved.doctor_name }}
			</p>
			<Button
				v-if="saved"
				label="Review A4 draft"
				icon-left="lucide-eye"
				@click="preview = true"
			/><label class="flex items-start gap-2 text-sm"
				><input v-model="reviewed" type="checkbox" class="mt-1" />I have reviewed this saved report
				and authorize its release.</label
			><label class="block text-sm"
				>Your 4-digit signing PIN<input
					v-model="password"
					type="password"
					maxlength="4"
					inputmode="numeric"
					pattern="[0-9]{4}"
					autocomplete="off"
					class="mt-2 block w-full rounded border border-gray-300 px-3 py-3 text-center text-2xl tracking-[.8em]"
					@keyup.enter="sign"
			/></label>
		</div>
		<template #actions
			><div class="flex justify-end gap-2">
				<Button label="Cancel" @click="emit('update:open', false)" /><Button
					variant="solid"
					label="Authorize & finalize"
					icon-left="lucide-signature"
					:disabled="
						!reviewed ||
						password.length !== 4 ||
						!saved ||
						!profile?.active ||
						saved?.doctor !== profile?.doctor
					"
					:loading="busy"
					@click="sign"
				/></div></template></Dialog
	><ReportPreview v-model:open="preview" :request="{ kind: 'report', report: reportId }" />
</template>
