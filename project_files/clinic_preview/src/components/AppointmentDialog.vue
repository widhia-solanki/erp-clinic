<script setup>
// Book or edit an appointment. The time list comes from the server: opening hours and slot
// length from Clinic Settings, with slots that are already booked or in the past left out.
import { computed, reactive, ref, watch } from 'vue'
import { Button, Dialog, FormControl, Icon, toast } from 'frappe-ui'
import { appointmentDialog } from '../lib/forms'
import { activeDoctors, db, errorText, fetchSlots, fmtTime, saveAppointment, todayIso } from '../lib/store'

const NONE = 'none'
const form = reactive({ patient: NONE, doctor: NONE, date: todayIso, time: '', reason: '' })
const slots = ref([])
const loadingSlots = ref(false)
const slotError = ref('')
const saving = ref(false)
const error = ref('')
watch(error, message => { if (message) toast.error(message) })
watch(slotError, message => { if (message) toast.error(message) })

const editing = computed(() => appointmentDialog.appt)

const patientOptions = computed(() => [
	{ label: 'Choose a patient', value: NONE },
	...db.patients
		.slice()
		.sort((a, b) => a.name.localeCompare(b.name))
		.map((p) => ({ label: `${p.name} (${p.mobile})`, value: p.id })),
])
const doctorOptions = computed(() => {
	const list = activeDoctors()
	const current = editing.value && db.doctors.find((d) => d.id === editing.value.doctorId)
	const all = current && !list.includes(current) ? [...list, current] : list
	return [{ label: 'Choose a doctor', value: NONE }, ...all.map((d) => ({ label: d.specialty ? `${d.name} (${d.specialty})` : d.name, value: d.id }))]
})
const timeOptions = computed(() => {
	const own = editing.value && editing.value.doctorId === form.doctor && editing.value.date === form.date ? editing.value.time : null
	return slots.value
		.filter((s) => s.available || s.time === own)
		.map((s) => ({ label: fmtTime(s.time), value: s.time }))
})

let slotRequest = 0
async function loadSlots() {
	slotError.value = ''
	if (form.doctor === NONE || !form.date) {
		slots.value = []
		return
	}
	const request = ++slotRequest
	loadingSlots.value = true
	try {
		const result = await fetchSlots(form.doctor, form.date)
		if (request !== slotRequest) return // a newer choice replaced this one
		slots.value = result
		if (!timeOptions.value.some((o) => o.value === form.time)) form.time = timeOptions.value[0]?.value ?? ''
	} catch (e) {
		if (request === slotRequest) {
			slots.value = []
			form.time = ''
			slotError.value = errorText(e)
		}
	} finally {
		if (request === slotRequest) loadingSlots.value = false
	}
}

watch(
	() => appointmentDialog.open,
	(open) => {
		if (!open) return
		error.value = ''
		const a = appointmentDialog.appt
		Object.assign(form, {
			patient: a?.patientId ?? appointmentDialog.patientId ?? NONE,
			doctor: a?.doctorId ?? activeDoctors()[0]?.id ?? NONE,
			date: a?.date ?? todayIso,
			time: a?.time ?? '',
			reason: a?.reason ?? '',
		})
		loadSlots()
	},
	{ immediate: true },
)
watch(() => [form.doctor, form.date], () => appointmentDialog.open && loadSlots())

const close = () => (appointmentDialog.open = false)

async function save() {
	error.value = ''
	if (form.patient === NONE) return (error.value = 'Choose the patient.')
	if (form.doctor === NONE) return (error.value = 'Choose the doctor.')
	if (!form.date) return (error.value = 'Choose the date.')
	if (!form.time) return (error.value = 'Choose a free time.')
	saving.value = true
	try {
		await saveAppointment(form, editing.value)
		toast.success(editing.value ? 'Appointment updated' : 'Appointment booked')
		close()
	} catch (e) {
		error.value = errorText(e)
		loadSlots() // someone else may have just taken the slot
	} finally {
		saving.value = false
	}
}
</script>

<template>
	<Dialog :open="appointmentDialog.open" size="lg" :title="editing ? 'Edit appointment' : 'Book appointment'" icon="lucide-calendar-plus" @update:open="appointmentDialog.open = $event">
		<div class="space-y-4">
			<FormControl v-model="form.patient" type="select" label="Patient" required :options="patientOptions" :disabled="!!appointmentDialog.patientId && !editing" />
			<div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
				<FormControl v-model="form.doctor" type="select" label="Doctor" required :options="doctorOptions" />
				<FormControl v-model="form.date" type="date" label="Date" required />
			</div>
			<FormControl
				v-model="form.time"
				type="select"
				label="Time"
				required
				:options="timeOptions"
				:disabled="loadingSlots || !timeOptions.length"
				:description="loadingSlots ? 'Checking free times…' : !timeOptions.length && form.doctor !== NONE ? 'No free time on this day. Pick another date or doctor.' : undefined"
			/>
			<FormControl v-model="form.reason" label="Reason" placeholder="General check-up" />

		</div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button label="Cancel" @click="close" />
				<Button variant="solid" icon-left="lucide-save" label="Save" :loading="saving" @click="save" />
			</div>
		</template>
	</Dialog>
</template>
