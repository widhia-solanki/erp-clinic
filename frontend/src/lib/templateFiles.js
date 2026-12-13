import { normalizeLayout } from './reportLayout'
export function exportConfiguration(value, name = 'Report layout') {
	const blob = new Blob(
			[JSON.stringify({ format: 'clinic-report-template', version: 2, ...value }, null, 2)],
			{ type: 'application/json' }
		),
		url = URL.createObjectURL(blob),
		a = document.createElement('a')
	a.href = url
	a.download = name.replace(/[^\w .-]/g, '_') + '.json'
	a.click()
	setTimeout(() => URL.revokeObjectURL(url), 1000)
}
export async function importConfiguration(file) {
	if (file.size > 18 * 1024 * 1024) throw new Error('Template configuration exceeds 18 MB.')
	const value = JSON.parse(await file.text())
	if (value.format !== 'clinic-report-template' || value.version !== 2 || value.layout?.version !== 2)
		throw new Error('Choose an exported version 2 report configuration.')
	return { ...value, layout: normalizeLayout(value.layout) }
}
