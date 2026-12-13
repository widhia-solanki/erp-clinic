<script setup>
import { onMounted, reactive, ref, watch } from 'vue'
import { Button, Dialog, FormControl, toast } from 'frappe-ui'
import * as api from '../lib/api'
import { loadReference } from '../lib/store'
const doctors = ref([]),
	accounts = ref([]),
	open = ref(false),
	busy = ref(false),
	error = ref(''),
	editing = ref(null)
const form = reactive({
	doctor_name: '',
	user: '',
	status: 'Active',
	specialty: '',
	qualifications: '',
	registration_number: '',
	designation: '',
})
watch(error, message => { if (message) toast.error(message) })
async function load() {
	try {
		const data = await api.call('clinic_management.api.doctor_profiles')
		doctors.value = data.doctors
		accounts.value = data.accounts
	} catch (e) {
		error.value = e.message
	}
}
onMounted(load)
function edit(doc) {
	editing.value = doc?.name || null
	for (const key of Object.keys(form)) form[key] = doc?.[key] || (key === 'status' ? 'Active' : '')
	error.value = ''
	open.value = true
}
async function save() {
	busy.value = true
	try {
		if (editing.value) await api.update('Doctor', editing.value, form)
		else await api.insert('Doctor', form)
		await load()
		await loadReference()
		open.value = false
		toast.success('Doctor account updated')
	} catch (e) {
		error.value = e.message
	} finally {
		busy.value = false
	}
}
</script>
<template>
	<section class="space-y-4 rounded-lg border border-outline-gray-1 p-5">
		<div class="flex items-center justify-between">
			<h2 class="text-lg-semibold">Doctor accounts</h2>
			<Button icon-left="lucide-plus" label="Add doctor" @click="edit(null)" />
		</div>
		<p class="text-sm text-ink-gray-5">
			Each doctor uses their own account and registers their own private signature and PIN. Relinking an
			account deactivates its signing credentials.
		</p>
		<div class="overflow-auto">
			<table class="w-full text-left text-sm">
				<thead>
					<tr class="border-b">
						<th class="p-2">Doctor</th>
						<th class="p-2">Linked login</th>
						<th class="p-2">Registration</th>
						<th class="p-2">Status</th>
						<th />
					</tr>
				</thead>
				<tbody>
					<tr v-for="doctor in doctors" :key="doctor.name" class="border-b border-gray-100">
						<td class="p-2">{{ doctor.doctor_name }}</td>
						<td class="p-2">{{ doctor.user || 'Not linked' }}</td>
						<td class="p-2">{{ doctor.registration_number || '—' }}</td>
						<td class="p-2">{{ doctor.status }}</td>
						<td class="p-2"><Button size="sm" label="Edit" @click="edit(doctor)" /></td>
					</tr>
				</tbody>
			</table>
		</div>
		<p class="text-xs text-ink-gray-5">
			Account choices are existing enabled logins. A System Manager can create individual logins in
			<a href="/app/user" class="text-blue-600 underline">User administration</a>.
		</p>
	</section>
	<Dialog v-model:open="open" :title="editing ? 'Edit doctor account' : 'Add doctor'" size="xl"
		><div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
			<FormControl v-model="form.doctor_name" label="Doctor name" required /><FormControl
				v-model="form.user"
				type="select"
				label="Individual login"
				:options="[
					{ label: 'Not linked', value: '' },
					...accounts.map((a) => ({ label: a.full_name + ' (' + a.name + ')', value: a.name })),
				]"
			/><FormControl v-model="form.qualifications" label="Qualifications" /><FormControl
				v-model="form.registration_number"
				label="Registration number"
			/><FormControl v-model="form.designation" label="Designation" /><FormControl
				v-model="form.specialty"
				label="Specialty"
			/><FormControl
				v-model="form.status"
				type="select"
				label="Status"
				:options="['Active', 'Inactive'].map((value) => ({ label: value, value }))"
			/>
		</div>
		<template #actions
			><div class="flex justify-end gap-2">
				<Button label="Cancel" @click="open = false" /><Button
					variant="solid"
					label="Save doctor"
					:loading="busy"
					@click="save"
				/></div></template
	></Dialog>
</template>
