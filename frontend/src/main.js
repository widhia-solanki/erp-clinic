import { createApp } from 'vue'
import { createRouter, createWebHashHistory } from 'vue-router'
import App from './App.vue'
import { defaultPage, init } from './lib/store'
import './style.css'

const page = (name, path, loader, meta = {}) => ({ name, path, component: loader, meta })

const router = createRouter({
  // Hash history, so /clinic#/patients works without any server rewrite rules.
  history: createWebHashHistory(),
  routes: [
    { path: '/', redirect: () => ({ name: defaultPage() }) },
    page('dashboard', '/dashboard', () => import('./pages/Dashboard.vue')),
    page('patients', '/patients', () => import('./pages/Patients.vue')),
    // The patient form is part of the Patients screen for permissions and the sidebar.
    page('patient-new', '/patients/new', () => import('./pages/PatientForm.vue'), { page: 'patients' }),
    page('patient', '/patients/:id', () => import('./pages/PatientForm.vue'), { page: 'patients' }),
    page('appointments', '/appointments', () => import('./pages/Appointments.vue')),
    page('reports', '/reports', () => import('./pages/Reports.vue')),
    page('services', '/services', () => import('./pages/Services.vue')),
    page('referrals', '/referrals', () => import('./pages/Referrals.vue')),
    page('templates', '/templates', () => import('./pages/Templates.vue')),
    page('settings', '/settings', () => import('./pages/Settings.vue')),
    // The template form is part of the Report Templates screen for permissions and the sidebar.
    page('template-new', '/templates/new', () => import('./pages/TemplateForm.vue'), { page: 'templates' }),
    page('template', '/templates/:id', () => import('./pages/TemplateForm.vue'), { page: 'templates' }),
  ],
})

// Sign-in and the reference lists must be loaded before the first screen is drawn.
async function start() {
  const root = document.getElementById('app')
  root.textContent = 'Loading…'
  try {
    await init()
  } catch (e) {
    root.textContent = `Could not load the clinic data: ${e instanceof Error ? e.message : e}`
    return
  }
  root.textContent = ''
  createApp(App).use(router).mount(root)
}
start()
