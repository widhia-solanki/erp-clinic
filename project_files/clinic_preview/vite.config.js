import vue from '@vitejs/plugin-vue'
import frappeui from 'frappe-ui/vite'
import { defineConfig } from 'vite'

// The app talks to the Frappe backend with fetch (src/lib/api.js), so frappe-ui's own
// proxy / boot-data / build-into-app features stay off.
// CLINIC_BASE is where the built files are served from. The Docker image sets it to
// /assets/clinic_management/clinic/ so Frappe serves the app at /clinic.
export default defineConfig({
  base: process.env.CLINIC_BASE || '/',
  plugins: [
    vue(),
    frappeui({ frappeProxy: false, jinjaBootData: false, buildConfig: false }),
  ],
  build: {
    // One stylesheet and a predictable "clinic-" file prefix, so www/clinic.py can find the entry files.
    cssCodeSplit: false,
    rollupOptions: {
      output: {
        entryFileNames: 'assets/clinic-[hash].js',
        assetFileNames: (info) =>
          (info.names?.[0] ?? info.name ?? '').endsWith('.css')
            ? 'assets/clinic-[hash][extname]'
            : 'assets/[name]-[hash][extname]',
      },
    },
  },
})
