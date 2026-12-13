import assert from 'node:assert/strict'
import test from 'node:test'
import '../public/report-assets/report-renderer.js'
const R = globalThis.ClinicReports
test('A4 geometry reserves independent, non-overlapping body, signature and footer areas', () => {
	for (const orientation of ['portrait', 'landscape']) {
		const source = R.defaultLayout()
		source.page.orientation = orientation
		const layout = R.normalizeLayout(source),
			g = R.geometry(layout)
		assert.equal(g.width, orientation === 'portrait' ? 210 : 297)
		assert.equal(g.height, orientation === 'portrait' ? 297 : 210)
		assert.ok(g.bodyTop + g.bodyHeight <= g.signatureTop - layout.page.gap + 0.01)
		assert.ok(g.signatureTop + layout.page.signatureHeight <= g.footerTop - layout.page.gap + 0.01)
		assert.ok(g.bodyHeight >= 40)
	}
})
test('large regions and elements are bounded after page changes', () => {
	const layout = R.defaultLayout()
	layout.page.orientation = 'landscape'
	layout.page.headerHeight = 100
	layout.page.footerHeight = 90
	layout.header[0].x = 500
	layout.header[0].w = 500
	layout.header[0].h = 500
	const normalized = R.normalizeLayout(layout),
		g = R.geometry(normalized)
	assert.ok(g.bodyHeight >= 40)
	assert.ok(normalized.page.headerHeight >= 0 && normalized.page.footerHeight >= 0)
	assert.ok(g.footerTop + normalized.page.footerHeight <= g.height - normalized.page.margins.bottom + 0.01)
	assert.ok(normalized.header[0].x + normalized.header[0].w <= g.contentWidth + 0.01)
	assert.ok(normalized.header[0].y + normalized.header[0].h <= normalized.page.headerHeight + 0.01)
})
test('final text substitutes missing fields without placeholders or unsafe markup', () => {
	assert.equal(
		R.fill('{{ patient_name }} {{ missing }} {{ age }}', { patient_name: 'QA Patient', age: 0 }),
		'QA Patient  0'
	)
	const element = R.element('text', { text: '{{ patient_name }}' }),
		html = R.elementHtml(element, { patient_name: '<script>alert(1)</script>' })
	assert.ok(!html.includes('<script>'))
	assert.ok(html.includes('&lt;script&gt;'))
})
test('signatures cannot disappear from a normalized layout and untrusted image URLs are discarded', () => {
	const layout = R.defaultLayout()
	layout.signature = []
	layout.header.push(R.element('image', { src: 'https://untrusted.invalid/image.png' }))
	const normalized = R.normalizeLayout(layout)
	assert.equal(normalized.header.at(-1).src, '')
	assert.equal(normalized.signature[0].kind, 'signature')
})
