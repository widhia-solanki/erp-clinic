<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { Button, FormControl, PageHeader, PageHeaderTitle, toast } from 'frappe-ui'
import PageBody from '../components/PageBody.vue'
import SignatureSecurity from '../components/SignatureSecurity.vue'
import DoctorProfiles from '../components/DoctorProfiles.vue'
import { emailError, errorText, fetchSettings, me, perms, saveSettings, uploadLogo } from '../lib/store'

const readOnly = computed(() => !perms.value.settingsEdit)
const darkMode = ref(localStorage.getItem('clinic-dark-mode') === 'true')
watch(darkMode, (value) => {
	document.documentElement.classList.toggle('clinic-dark', value)
	localStorage.setItem('clinic-dark-mode', String(value))
})
const blank = () => ({ name: '', phone: '', email: '', address: '', logo: '' })
const form = reactive(blank())
const baseline = ref(JSON.stringify(blank()))
const loading = ref(true)
const saving = ref(false)
const uploading = ref(false)
const submitted = ref(false)
const fileInput = ref(null)

function apply(doc) {
	Object.assign(form, {
		name: doc.clinic_name || '',
		phone: doc.clinic_phone || '',
		email: doc.clinic_email || '',
		address: doc.clinic_address || '',
		logo: doc.logo || '',
	})
	baseline.value = JSON.stringify(form)
	submitted.value = false
}

onMounted(async () => {
	if (readOnly.value) {
		loading.value = false
		return
	}
	try {
		apply(await fetchSettings())
	} catch (e) {
		toast.error(errorText(e))
	} finally {
		loading.value = false
	}
})

const dirty = computed(() => JSON.stringify(form) !== baseline.value)
const errors = computed(() => ({
	name: form.name.trim().length < 2 ? 'Enter the clinic name.' : null,
	email: emailError(form.email),
}))
const valid = computed(() => Object.values(errors.value).every((e) => !e))
const shown = (k) => (submitted.value && errors.value[k]) || undefined

async function chooseLogo(event) {
	const file = event.target.files?.[0]
	event.target.value = ''
	if (!file) return
	if (!/^image\/(png|jpe?g|gif|webp|svg\+xml)$/.test(file.type))
		return toast.error('Choose a PNG, JPG, GIF, WebP or SVG image.')
	if (file.size > 2 * 1024 * 1024) return toast.error('The logo must be smaller than 2 MB.')
	uploading.value = true
	try {
		form.logo = await uploadLogo(file) // saved with the other settings
	} catch (e) {
		toast.error(errorText(e))
	} finally {
		uploading.value = false
	}
}

async function save() {
	submitted.value = true
	if (!valid.value) return toast.error('Please fix the highlighted fields')
	saving.value = true
	try {
		await saveSettings(form)
		baseline.value = JSON.stringify(form)
		toast.success('Settings saved')
	} catch (e) {
		toast.error(errorText(e))
	} finally {
		saving.value = false
	}
}
const discard = () => {
	Object.assign(form, JSON.parse(baseline.value))
	submitted.value = false
}
</script>

<template>
	<PageHeader>
		<PageHeaderTitle title="Settings" />
		<div v-if="!readOnly" class="flex items-center gap-2">
			<Button v-if="dirty" variant="ghost" label="Discard" @click="discard" />
			<Button
				variant="solid"
				icon-left="lucide-save"
				label="Save changes"
				:disabled="!dirty || saving || uploading"
				:loading="saving"
				@click="save"
			/>
		</div>
	</PageHeader>

	<PageBody
		:description="readOnly ? undefined : 'The clinic name and logo shown in the app and printed at the top of every report. The report header and footer text now lives under Report Templates.'"
	>
		<section class="mb-6 max-w-2xl rounded-lg border border-outline-gray-1 p-5">
			<h2 class="text-lg-semibold text-ink-gray-9">Appearance</h2>
			<div class="mt-3 flex items-center justify-between gap-4 text-sm text-ink-gray-8">
				<span>Dark mode</span>
				<button type="button" role="switch" aria-label="Dark mode" :aria-checked="darkMode" class="theme-switch" :class="{ 'is-on': darkMode }" @click="darkMode = !darkMode"><span class="theme-switch-thumb" /></button>
			</div>
			<p class="mt-2 text-p-sm text-ink-gray-5">Saved on this browser.</p>
		</section>
		<p v-if="!readOnly && loading" class="text-p-base text-ink-gray-5">Loading.</p>
		<form v-if="!readOnly && !loading" class="max-w-2xl space-y-6" novalidate @submit.prevent="save">
			<section class="space-y-4 rounded-lg border border-outline-gray-1 p-5">
				<h2 class="text-lg-semibold text-ink-gray-9">Clinic</h2>
				<FormControl
					v-model="form.name"
					label="Clinic name"
					required
					:disabled="readOnly"
					:error="shown('name')"
				/>
				<div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
					<FormControl v-model="form.phone" label="Phone" :disabled="readOnly" />
					<FormControl
						v-model="form.email"
						label="Email"
						:disabled="readOnly"
						:error="shown('email')"
					/>
				</div>
				<FormControl
					v-model="form.address"
					type="textarea"
					label="Address"
					:rows="3"
					:disabled="readOnly"
				/>
			</section>

			<section class="space-y-4 rounded-lg border border-outline-gray-1 p-5">
				<h2 class="text-lg-semibold text-ink-gray-9">Logo</h2>
				<div class="flex items-center gap-4">
					<div
						class="flex h-20 w-40 items-center justify-center overflow-hidden rounded-md border border-outline-gray-1 bg-surface-gray-1"
					>
						<img
							v-if="form.logo"
							:src="form.logo"
							alt="Clinic logo"
							class="max-h-full max-w-full object-contain"
						/>
						<span v-else class="text-p-sm text-ink-gray-5">No logo</span>
					</div>
					<div v-if="!readOnly" class="flex flex-col gap-2">
						<input
							ref="fileInput"
							type="file"
							accept="image/png,image/jpeg,image/gif,image/webp,image/svg+xml"
							class="hidden"
							@change="chooseLogo"
						/>
						<Button
							icon-left="lucide-upload"
							:label="form.logo ? 'Change logo' : 'Upload logo'"
							:loading="uploading"
							@click="fileInput.click()"
						/>
						<Button
							v-if="form.logo"
							variant="ghost"
							icon-left="lucide-trash-2"
							label="Remove logo"
							@click="form.logo = ''"
						/>
					</div>
				</div>
				<p class="text-p-sm text-ink-gray-5">
					PNG, JPG, WebP or SVG, up to 2 MB. Click Save changes to apply.
				</p>
			</section>

			<button type="submit" class="hidden" tabindex="-1" aria-hidden="true" />
		</form>
		<DoctorProfiles v-if="perms.settingsEdit" />
		<SignatureSecurity v-if="me?.doctor" />
		<div v-else-if="!readOnly" class="rounded-lg border border-outline-gray-1 p-5">
			<h2 class="text-lg-semibold">Signature &amp; Security</h2>
			<p class="mt-2 text-sm text-ink-gray-6">
				Signing requires an individual doctor login linked to an active Doctor profile. The clinic
				owner can link profiles in the Doctor accounts section. Administrative accounts cannot sign
				for another doctor.
			</p>
		</div>
	</PageBody>
</template>

<style scoped>
.theme-switch { width: 42px; height: 24px; padding: 2px; border: 0; border-radius: 999px; background: #cbd5e1; cursor: pointer; transition: background .2s; }
.theme-switch.is-on { background: #3b82f6; }
.theme-switch-thumb { display: block; width: 20px; height: 20px; border-radius: 50%; background: white; box-shadow: 0 1px 3px #0003; transition: transform .2s; }
.theme-switch.is-on .theme-switch-thumb { transform: translateX(18px); }
.theme-switch:focus-visible { outline: 2px solid #3b82f6; outline-offset: 2px; }
</style>
