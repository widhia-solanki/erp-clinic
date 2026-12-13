# Clinic frontend

The clinic frontend uses Vue and Frappe UI. It loads session, patient, appointment, and report data from the authenticated Frappe API.

Use the [Docker setup guide](../README.myerp.md) to run the complete app and open it at `/clinic`. To build frontend assets manually, use Node 20.19 or newer and run `npm ci` followed by `npm run build`. Vite writes the assets to `dist/`.
