<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { Button, FormControl, toast } from 'frappe-ui'
import * as api from '../lib/api'
const profile = ref(null),
	history = ref([]),
	loading = ref(true),
	busy = ref(false),
	error = ref(''),
	imageInput = ref(null),
	kind = ref('signature'),
	pendingFile = ref(null),
	localImage = ref(''),
	revision = ref(Date.now())
const form = reactive({
	doctor_name: '',
	designation: '',
	qualifications: '',
	registration_number: '',
	specialty: '',
})
const accountPassword = ref(''),
	newPin = ref(''),
	activationPin = ref(''),
	crop = reactive({ left: 0, top: 0, right: 100, bottom: 100 }),
	maxWidth = ref(1600)
const pinEditorOpen = ref(false)
function togglePinEditor() {
	pinEditorOpen.value = !pinEditorOpen.value
	accountPassword.value = ''
	newPin.value = ''
}
const previewStyle = computed(() => ({
	clipPath: `inset(${crop.top}% ${100 - crop.right}% ${100 - crop.bottom}% ${crop.left}%)`,
}))
watch(error, message => { if (message) toast.error(message) })
function apply(value) {
	profile.value = value
	for (const key of Object.keys(form)) form[key] = value[key] || ''
	revision.value = Date.now()
}
async function refreshHistory() {
	history.value = await api.call('clinic_management.authorization.signing_history')
}
onMounted(async () => {
	try {
		apply(await api.call('clinic_management.authorization.my_signing_profile'))
		await refreshHistory()
	} catch (e) {
		error.value = e.message
	} finally {
		loading.value = false
	}
})
async function action(fn) {
	busy.value = true
	error.value = ''
	try {
		await fn()
		await refreshHistory()
	} catch (e) {
		error.value = e.message
	} finally {
		busy.value = false
	}
}
function choose(type) {
	kind.value = type
	imageInput.value.click()
}
function fileChange(event) {
	const file = event.target.files[0]
	event.target.value = ''
	if (!file) return
	if (!/^image\/(png|jpeg|webp)$/.test(file.type) || file.size > 4e6) {
		error.value = 'Choose a PNG, JPG or WebP smaller than 4 MB.'
		return
	}
	if (localImage.value) URL.revokeObjectURL(localImage.value)
	pendingFile.value = file
	localImage.value = URL.createObjectURL(file)
	Object.assign(crop, { left: 0, top: 0, right: 100, bottom: 100 })
}
async function upload() {
	await action(async () => {
		const data = new FormData()
		data.append('file', pendingFile.value)
		data.append('kind', kind.value)
		data.append(
			'crop',
			JSON.stringify([crop.left / 100, crop.top / 100, crop.right / 100, crop.bottom / 100])
		)
		data.append('max_width', maxWidth.value)
		const response = await fetch('/api/method/clinic_management.authorization.upload_signature', {
				method: 'POST',
				credentials: 'same-origin',
				headers: { 'X-Frappe-CSRF-Token': window.csrf_token ?? '' },
				body: data,
			}),
			result = await response.json()
		if (!response.ok)
			throw new Error('The image could not be saved. Check its format and crop dimensions.')
		apply(result.message)
		pendingFile.value = null
		URL.revokeObjectURL(localImage.value)
		localImage.value = ''
		toast.success('Private image saved. Enter your PIN to activate signing.')
	})
}
async function saveProfile() {
	await action(async () => {
		apply(await api.call('clinic_management.authorization.update_signing_profile', form, { post: true }))
		toast.success('Doctor profile updated')
	})
}
async function setPin() {
	if (!/^\d{4}$/.test(newPin.value)) {
		error.value = 'Enter exactly four digits for your new PIN.'
		return
	}
	await action(async () => {
		try {
			const result = await api.call(
				'clinic_management.authorization.set_signing_pin',
				{ password: accountPassword.value, new_password: newPin.value },
				{ post: true }
			)
			if (!result.ok) throw new Error(result.message)
			apply(result.profile)
			pinEditorOpen.value = false
			toast.success('Signing PIN set. Activate your signature to start signing.')
		} finally {
			accountPassword.value = ''
			newPin.value = ''
		}
	})
}
async function activate() {
	await action(async () => {
		try {
			const result = await api.call(
				'clinic_management.authorization.set_signature_active',
				{ active: profile.value.active ? 0 : 1, password: activationPin.value },
				{ post: true }
			)
			if (!result.ok) throw new Error(result.message)
			apply(result.profile)
			toast.success(result.profile.active ? 'Signature activated' : 'Signature deactivated')
		} finally {
			activationPin.value = ''
		}
	})
}
async function remove(type) {
	await action(async () => {
		apply(
			await api.call('clinic_management.authorization.remove_signature', { kind: type }, { post: true })
		)
		toast.success('Private image removed from your signing profile')
	})
}
onBeforeUnmount(() => {
	if (localImage.value) URL.revokeObjectURL(localImage.value)
	accountPassword.value = ''
	newPin.value = ''
	activationPin.value = ''
})
</script>
<template>
	<section class="space-y-5 rounded-lg border border-outline-gray-1 p-5">
		<div class="flex items-start justify-between gap-4">
			<div>
				<h2 class="text-lg-semibold">Signature &amp; Security</h2>
				<p class="mt-1 text-sm text-ink-gray-5">
					Your private handwritten signature and personal report authorization PIN.
				</p>
			</div>
			<span
				v-if="profile"
				class="rounded-full px-3 py-1 text-xs font-medium"
				:class="profile.active ? 'bg-green-50 text-green-700' : 'bg-amber-50 text-amber-700'"
				>{{ profile.active ? 'Active' : 'Inactive' }}</span
			>
		</div>
		<p v-if="loading" class="text-sm">Loading signing profile…</p>
		<template v-if="profile"
			><div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
				<FormControl v-model="form.doctor_name" label="Full name" required /><FormControl
					v-model="form.designation"
					label="Professional designation"
				/><FormControl
					v-model="form.qualifications"
					label="Medical qualifications"
					required
				/><FormControl
					v-model="form.registration_number"
					label="Medical registration number"
					required
				/><FormControl v-model="form.specialty" label="Specialty / department" />
			</div>
			<Button label="Save doctor profile" :loading="busy" @click="saveProfile" />
			<div class="grid grid-cols-1 gap-5 md:grid-cols-2">
				<div
					v-for="type in ['signature', 'stamp']"
					:key="type"
					class="space-y-3 rounded border border-gray-200 p-4"
				>
					<h3 class="text-sm font-semibold capitalize">
						{{ type === 'stamp' ? 'Professional stamp (optional)' : 'Handwritten signature' }}
					</h3>
					<div
						class="signature-checker flex h-32 items-center justify-center overflow-hidden rounded border border-gray-200"
					>
						<img
							v-if="profile[type === 'signature' ? 'has_signature' : 'has_stamp']"
							:src="
								'/api/method/clinic_management.authorization.signature_preview?kind=' +
								type +
								'&v=' +
								revision
							"
							:alt="'Your private ' + type"
							class="max-h-full max-w-full object-contain"
						/><span v-else class="text-sm text-gray-400">No {{ type }} registered</span>
					</div>
					<div class="flex gap-2">
						<Button
							:label="
								profile[type === 'signature' ? 'has_signature' : 'has_stamp']
									? 'Replace ' + type
									: 'Upload ' + type
							"
							icon-left="lucide-upload"
							:disabled="busy"
							@click="choose(type)"
						/><Button
							v-if="profile[type === 'signature' ? 'has_signature' : 'has_stamp']"
							label="Remove"
							:disabled="busy"
							@click="remove(type)"
						/>
					</div>
				</div>
			</div>
			<input
				ref="imageInput"
				hidden
				type="file"
				accept="image/png,image/jpeg,image/webp"
				@change="fileChange"
			/>
			<div v-if="pendingFile" class="space-y-3 rounded border border-blue-200 bg-blue-50 p-4">
				<h3 class="text-sm font-semibold">Crop &amp; resize {{ kind }}</h3>
				<div class="signature-checker flex h-40 items-center justify-center rounded">
					<img
						:src="localImage"
						alt="Image crop preview"
						class="max-h-full max-w-full object-contain"
						:style="previewStyle"
					/>
				</div>
				<div class="grid grid-cols-2 gap-3">
					<label
						v-for="side in ['left', 'top', 'right', 'bottom']"
						:key="side"
						class="text-xs capitalize"
						>{{ side }} · {{ crop[side] }}%<input
							v-model.number="crop[side]"
							type="range"
							min="0"
							max="100"
							class="mt-2 block w-full"
					/></label>
				</div>
				<label class="block text-sm"
					>Maximum stored width: {{ maxWidth }} px<input
						v-model.number="maxWidth"
						type="range"
						min="400"
						max="2400"
						step="100"
						class="mt-2 block w-full"
				/></label>
				<div class="flex gap-2">
					<Button
						variant="solid"
						label="Save private image"
						:loading="busy"
						@click="upload"
					/><Button label="Cancel" @click="pendingFile = null" />
				</div>
			</div>
			<div class="grid grid-cols-1 gap-4 md:grid-cols-2">
				<div class="space-y-3 rounded border border-gray-200 p-4">
					<div class="flex items-center justify-between gap-3">
						<h3 class="text-sm font-semibold">Signing PIN</h3>
						<Button v-if="profile.pin_set" size="sm" variant="ghost" :label="pinEditorOpen ? 'Cancel' : 'Change PIN'" @click="togglePinEditor" />
					</div>
					<p v-if="profile.pin_set && !pinEditorOpen" class="text-sm text-green-700">PIN is set</p>
					<form v-if="!profile.pin_set || pinEditorOpen" class="space-y-3" @submit.prevent="setPin">
					<label class="block text-sm"
						>Account password<input
							v-model="accountPassword"
							type="password"
							autocomplete="current-password"
							required
							class="mt-1 w-full rounded border border-gray-300 px-3 py-2" /></label
					><label class="block text-sm"
						>New 4-digit PIN<input
							v-model="newPin"
							type="password"
							inputmode="numeric"
							maxlength="4"
							pattern="[0-9]{4}"
							autocomplete="new-password"
							required
							class="mt-1 w-full rounded border border-gray-300 px-3 py-2" /></label
					><Button
						type="submit"
						:label="profile.pin_set ? 'Save new PIN' : 'Set PIN'"
						:loading="busy"
					/>
					</form>
				</div>
				<form class="space-y-3 rounded border border-gray-200 p-4" @submit.prevent="activate">
					<h3 class="text-sm font-semibold">
						{{ profile.active ? 'Deactivate signing' : 'Activate signing' }}
					</h3>
					<p class="text-xs leading-5 text-gray-500">
						{{
							profile.pin_set
								? 'Enter your signing PIN. Five incorrect attempts lock signing for 15 minutes.'
								: 'Set a PIN, upload your signature, and complete your qualifications and registration number first.'
						}}
					</p>
					<label class="block text-sm"
						>Signing PIN<input
							v-model="activationPin"
							type="password"
							inputmode="numeric"
							maxlength="4"
							pattern="[0-9]{4}"
							autocomplete="off"
							required
							:disabled="!profile.pin_set"
							class="mt-1 w-full rounded border border-gray-300 px-3 py-2" /></label
					><Button
						type="submit"
						:variant="profile.active ? 'outline' : 'solid'"
						:label="profile.active ? 'Deactivate signature' : 'Activate signature'"
						:disabled="!profile.pin_set || !profile.has_signature"
						:loading="busy"
					/>
					<p v-if="profile.locked_until" class="text-xs text-amber-700">
						Locked until {{ profile.locked_until }}
					</p>
				</form>
			</div>
			<p class="text-xs leading-5 text-gray-500">
				Source images are private to your account. Finalization requires your authenticated session
				and a fresh PIN. This applies a handwritten signature and records authorization; it is not a
				certificate-based digital signature.
			</p>
			<div class="border-t border-gray-200 pt-4">
				<h3 class="text-sm font-semibold">Authorization history</h3>
				<div class="mt-3 max-h-72 overflow-auto">
					<table class="w-full text-left text-xs">
						<thead>
							<tr class="border-b">
								<th class="p-2">Date / time</th>
								<th class="p-2">Action</th>
								<th class="p-2">Report</th>
								<th class="p-2">Result</th>
							</tr>
						</thead>
						<tbody>
							<tr v-for="event in history" :key="event.name" class="border-b border-gray-100">
								<td class="p-2">{{ event.event_time }}</td>
								<td class="p-2">{{ event.action }}</td>
								<td class="p-2">{{ event.report || '—' }}</td>
								<td
									class="p-2"
									:class="event.outcome === 'Success' ? 'text-green-700' : 'text-red-700'"
								>
									{{ event.outcome }}
								</td>
							</tr>
						</tbody>
					</table>
					<p v-if="!history.length" class="p-3 text-gray-500">
						Your signing and security events will appear here.
					</p>
				</div>
			</div></template
		>
	</section>
</template>
<style scoped>
.signature-checker {
	background-color: white;
	background-image:
		linear-gradient(45deg, #e5e7eb 25%, transparent 25%),
		linear-gradient(-45deg, #e5e7eb 25%, transparent 25%),
		linear-gradient(45deg, transparent 75%, #e5e7eb 75%),
		linear-gradient(-45deg, transparent 75%, #e5e7eb 75%);
	background-size: 16px 16px;
	background-position:
		0 0,
		0 8px,
		8px -8px,
		-8px 0;
}
</style>
