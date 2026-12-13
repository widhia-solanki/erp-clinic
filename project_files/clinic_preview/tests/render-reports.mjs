// Browser-level layout and PDF QA. Run with npm run test:render.
// BROWSER_CHANNEL=msedge can use an installed Edge instead of a Playwright download.
import assert from 'node:assert/strict'
import { readFile, mkdir, writeFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import { chromium } from '@playwright/test'
import '../public/report-assets/report-renderer.js'
const R = globalThis.ClinicReports
const publicDir = new URL('../../apps/clinic_management/clinic_management/public/', import.meta.url)
const renderer = await readFile(new URL('report-renderer.js', publicDir), 'utf8'),
	qr = await readFile(new URL('report-qr.js', publicDir), 'utf8')
const fonts = {}
for (const name of ['ReportSans', 'ReportSerif', 'ReportMono', 'ReportDevanagari'])
	fonts[name] =
		'data:font/ttf;base64,' +
		(await readFile(new URL(`report-fonts/${name}.ttf`, publicDir))).toString('base64')
const output = new URL('../../../tmp/pdfs/report-builder-qa/', import.meta.url)
await mkdir(output, { recursive: true })
const values = {
	patient_name: 'Synthetic QA Patient',
	patient_id: 'QA-0001',
	age: 34,
	gender: 'Female',
	report_date: '17 Nov 2026',
	report_time: '10:30',
	referring_doctor: 'Dr. QA Referrer',
	examination_name: 'QA Ultrasound Abdomen',
	accession_number: 'QA-ACC-001',
	clinic_name: 'QA Imaging Centre',
	clinic_address: '12 Test Avenue, New Delhi',
	clinic_phone: '011 0000 0000',
	clinic_email: 'qa@example.invalid',
	doctor_name: 'Dr. QA Radiologist',
	doctor_qualifications: 'MD (Radiology)',
	doctor_registration: 'QA-12345',
	verification_url: 'https://example.invalid/verify/QA-001',
}
const paragraph =
	'Synthetic test observations for layout verification. This text is a fixture and does not describe a patient or offer a clinical interpretation. The report must preserve every line, keep measurements readable, and continue within its allocated body area.'
const base =
	'# QA ULTRASOUND REPORT\n\n## Clinical indication\nSynthetic test indication.\n\n## Technique\nSynthetic test technique.\n\n## Findings\n' +
	paragraph +
	'\n\n## Impression\nSynthetic test conclusion.'
const cases = []
function add(name, body = base, change = () => {}, extra = {}) {
	const layout = R.defaultLayout()
	change(layout)
	cases.push({
		name,
		payload: {
			layout: R.normalizeLayout(layout),
			body,
			values: { ...values },
			fonts,
			mode: 'sample',
			...extra,
		},
	})
}
add('01-ultrasound-one-page')
add(
	'02-ultrasound-two-pages',
	base + '\n\n' + Array.from({ length: 7 }, (_, i) => `Observation ${i + 1}: ${paragraph}`).join('\n\n')
)
add(
	'03-mri-multi-page',
	'# QA MRI REPORT\n\n' +
		Array.from({ length: 40 }, (_, i) => `## Test section ${i + 1}\n${paragraph}\n${paragraph}`).join('\n\n')
)
const logo =
	'data:image/png;base64,' +
	(
		await readFile(
			new URL('../../apps/clinic_management/clinic_management/tests/fixtures/qa-logo.png', import.meta.url)
		)
	).toString('base64')
add('04-large-logo', base, (l) => {
	l.page.headerHeight = 60
	l.header.push(R.element('image', { src: logo, x: 130, y: 32, w: 50, h: 25 }))
})
add('05-small-logo', base, (l) => {
	l.header.push(R.element('image', { src: logo, x: 175, y: 1, w: 8, h: 8 }))
})
add('06-variable-region-heights', base + '\n\n' + paragraph.repeat(15), (l) => {
	l.page.headerHeight = 65
	l.page.footerHeight = 40
	l.page.margins = { top: 8, right: 15, bottom: 8, left: 15 }
})
add(
	'07-long-findings-and-impression',
	'# QA CT REPORT\n\n## Findings\n' + paragraph.repeat(35) + '\n\n## Impression\n' + paragraph.repeat(10)
)
add(
	'08-unicode-fonts',
	'# यूनिकोड परीक्षण\n\n## Findings\nरोगी परीक्षण · Μαγνητική · café · ± × µ Ω\n\n' + paragraph,
	(l) => {
		l.page.fontFamily = 'Report Serif'
		l.header[0].fontFamily = 'Report Mono'
	}
)
add('09-empty-optional-patient-fields', base, () => {}, {
	values: { ...values, age: '', gender: '', referring_doctor: '', report_time: '', accession_number: '' },
})
add(
	'10-measurement-tables',
	'# QA MEASUREMENTS\n\nMeasurement | Value | Unit\n--- | --- | ---\n' +
		Array.from({ length: 100 }, (_, i) => `QA Measurement ${i + 1} | ${i + 10}.2 | mm`).join('\n') +
		'\n\n## Impression\nAll 100 synthetic rows must be present.'
)
add('11-landscape', base, (l) => {
	l.page.orientation = 'landscape'
})
add('12-qr-and-page-numbers', base + '\n\n' + paragraph.repeat(12), (l) => {
	l.footer.push(R.element('qr', { x: 155, y: 1, w: 21, h: 21 }))
})
add('13-wrapped-clinic-address', base, (l) => {
	l.page.headerHeight = 39
	l.header = [
		R.element('text', { x: 30.44, y: 2, w: 153.36, h: 11, text: '{{ clinic_name }}', fontSize: 19 }),
		R.element('text', { x: 30.44, y: 13, w: 76.91, h: 10.34, text: '{{ clinic_address }}\n{{ clinic_phone }}  {{ clinic_email }}', fontSize: 11 }),
		R.element('text', { x: 152.03, y: 2, w: 27.37, h: 25.82, text: 'X-Ray\nSonography', fontSize: 12 }),
	]
}, { values: { ...values, clinic_address: '100 Example Street, Demo City', clinic_phone: '+1 202-555-0104', clinic_email: 'clinic@example.invalid' } })
add('14-rich-text-body', '<h1>QA formatted report</h1><p><strong>Bold finding</strong> and <em>italic note</em>.</p><ul><li>First observation</li><li>Second observation</li></ul>')
const browser = await chromium.launch({ channel: process.env.BROWSER_CHANNEL || undefined, headless: true }),
	page = await browser.newPage({ viewport: { width: 1100, height: 1200 } }),
	results = []
try {
	for (const item of cases) {
		const html = `<!doctype html><html><head><meta charset="utf-8"></head><body style="margin:0"><main id="report"></main><script>${qr}</script><script>${renderer}</script></body></html>`
		await page.setContent(html)
		const result = await page.evaluate(async (payload) => {
			const root = document.getElementById('report'),
				result = await ClinicReports.renderReport(root, payload)
			return {
				pages: result.pages,
				width: result.width,
				height: result.height,
				text: root.innerText,
				regions: [...root.querySelectorAll('.report-page')].map((p) => ({
					body: p.querySelector('.report-body').getBoundingClientRect().toJSON(),
					signature: p.querySelector('.report-signature')?.getBoundingClientRect().toJSON(),
					footer: p.querySelector('.report-footer')?.getBoundingClientRect().toJSON(),
					overflow:
						p.querySelector('.report-flow').scrollHeight > p.querySelector('.report-body').clientHeight,
				})),
			}
		}, item.payload)
		assert.ok(result.pages > 0)
		assert.ok(
			result.regions.every((r) => !r.overflow),
			item.name + ' has body overflow'
		)
		assert.ok(!/\{\{\s*\w+\s*\}\}/.test(result.text), item.name + ' has unresolved fields')
		for (const region of result.regions) {
			if (region.signature) assert.ok(region.body.bottom <= region.signature.top + 0.5)
			if (region.footer) assert.ok(region.body.bottom <= region.footer.top + 0.5)
		}
		if (item.name.includes('one-page')) assert.equal(result.pages, 1)
		if (item.name.includes('two-pages')) assert.equal(result.pages, 2)
		if (item.name.includes('multi-page')) assert.ok(result.pages >= 3)
		if (item.name.includes('measurement-tables'))
			for (let i = 1; i <= 100; i++) assert.ok(result.text.includes('QA Measurement ' + i))
		const before = result.pages
		const scaled = await page.evaluate(async (payload) => {
			document.querySelector('#report').style.transform = 'scale(.45)'
			return (await ClinicReports.renderReport(document.getElementById('report'), payload)).pages
		}, item.payload)
		assert.equal(scaled, before, 'Pagination changes with editor zoom')
		await page.evaluate(() => (document.querySelector('#report').style.transform = ''))
		const path = fileURLToPath(new URL(item.name + '.pdf', output))
		await page.pdf({ path, preferCSSPageSize: true, printBackground: true, displayHeaderFooter: false })
		if (['01-ultrasound-one-page', '08-unicode-fonts', '10-measurement-tables'].includes(item.name))
			await page
				.locator('.report-page')
				.first()
				.screenshot({ path: fileURLToPath(new URL(item.name + '.png', output)) })
		results.push({
			name: item.name,
			pages: result.pages,
			width: result.width,
			height: result.height,
			file: path,
		})
		console.log(`${item.name}: ${result.pages} page(s), ${result.width} × ${result.height} mm`)
	}
	await writeFile(new URL('results.json', output), JSON.stringify(results, null, 2))
} finally {
	await browser.close()
}
