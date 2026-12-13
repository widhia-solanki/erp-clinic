import { cp, mkdir } from 'node:fs/promises'
const source = new URL('../../apps/clinic_management/clinic_management/public/', import.meta.url)
const target = new URL('../public/report-assets/', import.meta.url)
await mkdir(target, { recursive: true })
for (const file of ['report-renderer.js', 'report-qr.js', 'report-fonts', 'REPORT-ASSET-LICENSES.txt'])
	await cp(new URL(file, source), new URL(file, target), { recursive: true })
console.log('Synced shared report renderer and fonts')
