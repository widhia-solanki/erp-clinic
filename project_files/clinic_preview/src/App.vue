<script setup>
import { computed, ref, watch } from 'vue'
import { breakpointsTailwind, useBreakpoints } from '@vueuse/core'
import EmptyState from './components/EmptyState.vue'
import AppointmentDialog from './components/AppointmentDialog.vue'
import { useRoute, useRouter } from 'vue-router'
import {
	Button,
	DesktopShell,
	FrappeUIProvider,
	Sidebar,
	SidebarHeader,
	Icon,
} from 'frappe-ui'
import { logout } from './lib/api'
import { MODULES, PAGES, clinicName, defaultPage, me, perms, printInfo } from './lib/store'

const route = useRoute()
const router = useRouter()
const sidebarCollapsed = ref(null)
document.documentElement.classList.toggle('clinic-dark', localStorage.getItem('clinic-dark-mode') === 'true')
const breakpoints = useBreakpoints(breakpointsTailwind)
const sidebarIsCollapsed = computed(() => sidebarCollapsed.value ?? breakpoints.smaller('sm').value)

const itemsIn = (group) => perms.value.pages.filter((key) => PAGES[key].group === group).map((key) => ({ key, ...PAGES[key] }))
// Only modules with at least one screen for the signed-in user are shown.
const modules = computed(() =>
	Object.entries(MODULES)
		.map(([key, m]) => ({ key, ...m, items: itemsIn(key) }))
		.filter((m) => m.items.length),
)
// Screen a route belongs to (the patient form counts as Patients).
const currentPage = computed(() => route.meta?.page ?? route.name)

const userMenu = [{ label: 'Log out', icon: 'lucide-log-out', onClick: () => logout() }]
const allowed = computed(() => !currentPage.value || perms.value.pages.includes(currentPage.value))

// Browser tab title follows the current screen.
watch(
	[currentPage, clinicName],
	([name, clinic]) => {
		document.title = name && PAGES[name] ? `${PAGES[name].label} - ${clinic}` : clinic
	},
	{ immediate: true },
)
</script>

<template>
	<FrappeUIProvider>
		<div class="app-viewport" :data-sidebar-collapsed="sidebarIsCollapsed">
		<DesktopShell class="min-h-0 w-full overflow-hidden">
			<template #sidebar>
				<Sidebar v-model:collapsed="sidebarCollapsed" width="15rem" collapsed-width="4rem" class="min-h-0 clinic-sidebar">
					<SidebarHeader class="shrink-0" :title="clinicName" :subtitle="me?.full_name" :menu-items="userMenu">
                        <template #prefix>
                            <img v-if="printInfo.logo" :src="printInfo.logo" :alt="clinicName" :title="clinicName" class="h-full w-full object-contain" />
                            <span v-else class="clinic-brand-initial" :title="clinicName">{{ clinicName.charAt(0).toUpperCase() }}</span>
                        </template>
                    </SidebarHeader>
                    <div class="clinic-navigation min-h-0 flex-1 overflow-y-auto overscroll-contain" aria-label="Clinic navigation">
                        <div v-for="m in modules" :key="m.key" class="clinic-nav-group">
                            <div class="clinic-nav-heading" :aria-hidden="sidebarIsCollapsed"><span :class="{ 'opacity-0': sidebarIsCollapsed }">{{ m.label }}</span></div>
                            <RouterLink v-for="item in m.items" :key="item.key" :to="{ name: item.key }" :aria-label="item.label" :title="sidebarIsCollapsed ? item.label : undefined" :aria-current="currentPage === item.key ? 'page' : undefined" class="clinic-nav-link" :class="{ 'is-active': currentPage === item.key }">
                                <span class="clinic-nav-icon"><Icon :name="item.icon" class="size-5" /></span>
                                <span class="clinic-nav-text" :class="{ 'sr-only': sidebarIsCollapsed }">{{ item.label }}</span>
                            </RouterLink>
                        </div>
                    </div>
                    <div class="clinic-sidebar-footer">
                        <button type="button" class="clinic-nav-link w-full" :aria-label="sidebarIsCollapsed ? 'Expand' : 'Collapse'" :title="sidebarIsCollapsed ? 'Expand sidebar' : 'Collapse sidebar'" :aria-expanded="!sidebarIsCollapsed" @click="sidebarCollapsed = !sidebarIsCollapsed">
                            <span class="clinic-nav-icon"><Icon :name="sidebarIsCollapsed ? 'lucide-panel-left-open' : 'lucide-panel-left-close'" class="size-5" /></span>
                            <span class="clinic-nav-text" :class="{ 'sr-only': sidebarIsCollapsed }">{{ sidebarIsCollapsed ? 'Expand' : 'Collapse' }}</span>
                        </button>
                    </div>
				</Sidebar>
			</template>

			<div v-if="allowed" class="w-full min-w-0"><RouterView /></div>
			<div v-else class="mx-auto w-full min-w-0 max-w-xl p-6 pt-16">
				<EmptyState
					icon="lucide-lock"
					title="Not available for your login"
					description="Your login does not include this screen. Go back to a screen you can open."
				>
					<Button variant="solid" label="Go to my home screen" @click="router.replace({ name: defaultPage() })" />
				</EmptyState>
			</div>
		</DesktopShell>
		</div>
		<AppointmentDialog />
	</FrappeUIProvider>
</template>
