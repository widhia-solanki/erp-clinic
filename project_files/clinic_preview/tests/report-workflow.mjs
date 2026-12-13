// Real UI + API integration using tests/ui_fixture.py synthetic data only.
import assert from 'node:assert/strict'
import { readFile, mkdir } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import { chromium } from '@playwright/test'
const fixture = JSON.parse(
	await readFile(
		process.argv[2] || new URL('../../../tmp/ui-check/qa-builder-fixture.json', import.meta.url),
		'utf8'
	)
)
assert.ok(
	fixture.users.every((user) => user.startsWith('qa-builder-') && user.endsWith('@example.invalid')),
	'Synthetic fixture required'
)
const base = process.env.CLINIC_TEST_URL || 'http://localhost:8080',
	output = new URL('../../../tmp/ui-check/report-builder/', import.meta.url)
await mkdir(output, { recursive: true })
const browser = await chromium.launch({ channel: process.env.BROWSER_CHANNEL || undefined, headless: true }),
	errors = []
const contexts = []
async function session(user, password) {
	const context = await browser.newContext({ viewport: { width: 1512, height: 1100 } })
	contexts.push(context)
	const response = await context.request.post(base + '/api/method/login', {
		form: { usr: user, pwd: password },
	})
	assert.ok(response.ok(), 'Login failed')
	const page = await context.newPage()
	page.on('pageerror', (e) => errors.push(e.message))
	return page
}
async function api(page, method, data) {
	return page.evaluate(
		async ({ method, data }) => {
			const response = await fetch('/api/method/' + method, {
				method: 'POST',
				headers: { 'Content-Type': 'application/json', 'X-Frappe-CSRF-Token': window.csrf_token },
				body: JSON.stringify(data),
			})
			return { status: response.status, data: await response.json() }
		},
		{ method, data }
	)
}
async function document(page, doctype, name) {
	const r = await page.request.get(
		`${base}/api/resource/${encodeURIComponent(doctype)}/${encodeURIComponent(name)}`
	)
	assert.ok(r.ok())
	return (await r.json()).data
}
try {
	const owner = await session(
		process.env.CLINIC_TEST_OWNER || 'Administrator',
		process.env.CLINIC_TEST_PASSWORD || 'admin'
	)
	await owner.goto(base + '/clinic#/templates/' + encodeURIComponent(fixture.template))
	await owner.locator('.report-editor').waitFor()
	await owner.locator('.canvas-body-preview .report-page').first().waitFor()
	assert.ok(
		await owner
			.locator('.clinic-navigation [aria-current="page"]')
			.getAttribute('href')
			.then((h) => h.includes('templates'))
	)
	const original = await document(owner, 'Report Template', fixture.template)
	await owner.getByRole('button', { name: 'Text block', exact: true }).click()
	await owner.locator('.properties-panel textarea').fill('QA movable text')
	await owner.locator('.properties-panel h3').first().click()
	const selected = owner.locator('.design-element.selected'),
		before = await selected.evaluate((e) => ({ x: parseFloat(e.style.left), y: parseFloat(e.style.top) })),
		box = await selected.boundingBox()
	await owner.mouse.move(box.x + box.width / 2, box.y + box.height / 2)
	await owner.mouse.down()
	await owner.mouse.move(box.x + box.width / 2 + 50, box.y + box.height / 2 + 30, { steps: 12 })
	await owner.mouse.up()
	const moved = await selected.evaluate((e) => ({ x: parseFloat(e.style.left), y: parseFloat(e.style.top) }))
	assert.ok(moved.x > before.x + 2 && moved.y > before.y + 2, 'Element did not move')
	const resize = await selected.getByRole('button', { name: 'Resize se', exact: true }).boundingBox(),
		oldWidth = await selected.evaluate((e) => parseFloat(e.style.width))
	await owner.mouse.move(resize.x + resize.width / 2, resize.y + resize.height / 2)
	await owner.mouse.down()
	await owner.mouse.move(resize.x + resize.width / 2 + 35, resize.y + resize.height / 2 + 10, { steps: 10 })
	await owner.mouse.up()
	const newWidth = await selected.evaluate((e) => parseFloat(e.style.width))
	assert.ok(newWidth > oldWidth)
	await owner.locator('.canvas-stage').focus()
	await owner.keyboard.press('Control+z')
	await owner.keyboard.press('Control+Shift+z')
	await owner.locator('[data-region="header"] .design-element').last().click()
	await owner.getByRole('button', { name: 'Duplicate element', exact: true }).click()
	await owner.getByRole('button', { name: 'Lock element', exact: true }).click()
	const count = await owner.locator('.design-element').count()
	await owner.locator('.canvas-stage').focus()
	await owner.keyboard.press('Delete')
	assert.equal(await owner.locator('.design-element').count(), count)
	await owner.getByRole('button', { name: 'Unlock element', exact: true }).click()
	await owner.getByRole('button', { name: 'Delete element', exact: true }).click()
	const logo = await readFile(
		new URL('../../apps/clinic_management/clinic_management/tests/fixtures/qa-logo.png', import.meta.url)
	)
	await owner.getByRole('button', { name: 'Image / logo / stamp', exact: true }).click()
	await owner
		.locator('input[type=file][accept="image/png,image/jpeg,image/webp"]')
		.setInputFiles({ name: `qa-builder-${fixture.nonce}-logo.png`, mimeType: 'image/png', buffer: logo })
	await owner.locator('.design-element.selected img').waitFor()
	for (const [label, value] of [
		['Width (mm)', '42'],
		['Height (mm)', '10.5'],
		['X (mm)', '138'],
		['Y (mm)', '2'],
	]) {
		await owner.getByLabel(label, { exact: true }).fill(value)
		await owner.getByLabel(label, { exact: true }).press('Tab')
	}
	await owner.waitForFunction(
		() => [...document.querySelectorAll('[role=status]')].some((e) => e.textContent === 'All changes saved'),
		{},
		{ timeout: 20000 }
	)
	const saved = await document(owner, 'Report Template', fixture.template)
	assert.ok(JSON.parse(saved.layout_json).header.length > JSON.parse(original.layout_json).header.length)
	assert.ok(
		JSON.parse(saved.layout_json).header.some(
			(e) => e.kind === 'image' && e.src.startsWith('/private/files/')
		)
	)
	const previousDraft = await document(owner, 'Clinic Report', fixture.report)
	assert.equal(previousDraft.authorization_status, 'Draft')
	const token = await owner.evaluate(() => window.csrf_token)
	assert.ok(
		(
			await owner.request.delete(base + '/api/resource/Clinic%20Report/' + fixture.report, {
				headers: { 'X-Frappe-CSRF-Token': token },
			})
		).ok()
	)
	const fresh = await owner.request.post(base + '/api/resource/Clinic%20Report', {
		headers: { 'X-Frappe-CSRF-Token': token },
		data: {
			patient: fixture.patient,
			doctor: fixture.doctors[0],
			template: fixture.template,
			report_date: previousDraft.report_date,
			body: previousDraft.body,
			examination_name: 'Synthetic QA Ultrasound',
		},
	})
	assert.ok(fresh.ok())
	fixture.report = (await fresh.json()).data.name
	await owner.screenshot({ path: fileURLToPath(new URL('editor-desktop.png', output)) })
	await owner.setViewportSize({ width: 760, height: 1000 })
	await owner.screenshot({ path: fileURLToPath(new URL('editor-small-screen.png', output)) })
	assert.ok(await owner.locator('.properties-panel').isVisible())
	await owner.setViewportSize({ width: 1512, height: 1100 })
	await owner.reload()
	await owner.locator('.report-editor').waitFor()
	assert.ok(
		await owner
			.locator('[data-region="header"]')
			.innerText()
			.then((t) => t.includes('QA movable text'))
	)
	await owner.getByRole('button', { name: 'Print preview', exact: true }).click()
	const previewBounds = await owner.getByRole('dialog', { name: 'A4 print preview' }).boundingBox()
	assert.ok(previewBounds.width >= 1200 && previewBounds.height >= 700)
	await owner.getByRole('button', { name: 'Download PDF', exact: true }).waitFor()
	await owner.waitForFunction(
		() =>
			[...document.querySelectorAll('button')].some(
				(e) => e.textContent.includes('Download PDF') && !e.disabled
			),
		{},
		{ timeout: 30000 }
	)
	const sampleDownload = owner.waitForEvent('download')
	await owner.getByRole('button', { name: 'Download PDF', exact: true }).click()
	await (await sampleDownload).saveAs(fileURLToPath(new URL('template-sample.pdf', output)))
	await owner.getByRole('button', { name: 'Close', exact: true }).last().click()
	console.log(
		'Owner template editor: drag, resize, undo/redo, duplicate, lock, autosave, reload and PDF preview passed'
	)

	const doctor = await session(fixture.users[0], 'Temporary-QA-account-29!')
	await doctor.goto(base + '/clinic#/settings')
	await doctor.getByRole('heading', { name: 'Signature & Security', exact: true }).waitFor()
	assert.equal(await doctor.getByRole('heading', { name: 'Clinic', exact: true }).count(), 0)
	assert.equal(await doctor.getByRole('textbox', { name: 'Clinic name' }).count(), 0)
	const image = await doctor.evaluate(() => {
		const canvas = document.createElement('canvas')
		canvas.width = 800
		canvas.height = 220
		const c = canvas.getContext('2d')
		c.strokeStyle = '#17367d'
		c.lineWidth = 6
		c.beginPath()
		c.moveTo(35, 150)
		c.bezierCurveTo(130, 0, 180, 200, 280, 60)
		c.bezierCurveTo(350, 150, 470, 30, 720, 120)
		c.stroke()
		return canvas.toDataURL('image/png').split(',')[1]
	})
	await doctor.getByRole('button', { name: 'Upload signature', exact: true }).click()
	await doctor
		.locator('input[type=file]')
		.last()
		.setInputFiles({
			name: 'synthetic-qa-signature.png',
			mimeType: 'image/png',
			buffer: Buffer.from(image, 'base64'),
		})
	await doctor.getByRole('button', { name: 'Save private image', exact: true }).click()
	await doctor.getByAltText('Your private signature', { exact: true }).waitFor()
	await doctor.getByLabel('Account password', { exact: true }).fill('Temporary-QA-account-29!')
	await doctor.getByLabel('New 4-digit PIN', { exact: true }).fill('5284')
	await doctor.getByRole('button', { name: /^(Set PIN|Reset PIN)$/ }).click()
	await doctor.getByLabel('Signing PIN', { exact: true }).fill('5284')
	await doctor.getByRole('button', { name: 'Activate signature', exact: true }).click()
	await doctor.getByRole('button', { name: 'Deactivate signature', exact: true }).waitFor()
	const profile = await doctor.request.get(
			base + '/api/method/clinic_management.authorization.my_signing_profile'
		),
		profileData = (await profile.json()).message
	assert.ok(profileData.active && profileData.has_signature && profileData.pin_set)
	assert.ok(!('signing_pin_hash' in profileData))
	assert.ok(!('signature_ref' in profileData))
	await doctor.screenshot({ path: fileURLToPath(new URL('signature-settings.png', output)) })
	await doctor.goto(base + '/clinic#/reports')
	await doctor.getByRole('tab', { name: 'Written reports', exact: true }).click()
	await doctor
		.getByRole('button', { name: 'Sign report for Synthetic QA Builder ' + fixture.nonce, exact: true })
		.click()
	await doctor.getByLabel('I have reviewed this saved report and authorize its release.').check()
	await doctor.getByLabel('Your 4-digit signing PIN', { exact: true }).fill('0000')
	await doctor.getByRole('button', { name: 'Authorize & finalize', exact: true }).click()
	await doctor.getByText('Incorrect PIN.', { exact: false }).last().waitFor()
	await doctor.getByLabel('Your 4-digit signing PIN', { exact: true }).fill('5284')
	await doctor.getByRole('button', { name: 'Authorize & finalize', exact: true }).click()
	await doctor.waitForFunction(
		() =>
			[...document.querySelectorAll('body *')].some(
				(e) => e.textContent === 'Report successfully signed & finalized'
			),
		{},
		{ timeout: 45000 }
	)
	const signed = await document(doctor, 'Clinic Report', fixture.report)
	assert.equal(signed.authorization_status, 'Authorized')
	const response = await doctor.request.post(
		base + '/api/method/clinic_management.report_pdf.download_report_pdf',
		{
			data: { report: fixture.report },
			headers: { 'X-Frappe-CSRF-Token': await doctor.evaluate(() => window.csrf_token) },
		}
	)
	assert.equal(response.headers()['content-type'], 'application/pdf')
	const official = await response.body()
	assert.ok(official.subarray(0, 5).equals(Buffer.from('%PDF-')))
	const download = doctor.waitForEvent('download')
	await doctor
		.getByRole('button', { name: 'Download PDF for Synthetic QA Builder ' + fixture.nonce, exact: true })
		.click()
	await (await download).saveAs(fileURLToPath(new URL('authorized-report.pdf', output)))
	console.log(
		'Doctor settings and signing: private upload, PIN setup, activation, wrong PIN rejection and final PDF passed'
	)

	await doctor
		.getByRole('button', { name: 'Edit report for Synthetic QA Builder ' + fixture.nonce, exact: true })
		.click()
	await doctor.getByRole('button', { name: 'Create amendment', exact: true }).waitFor()
	assert.equal(await doctor.locator('[data-testid="report-body-editor"] .ProseMirror').getAttribute('contenteditable'), 'false')
	await doctor.getByRole('button', { name: 'Create amendment', exact: true }).click()
	await doctor
		.getByLabel('Reason for amendment', { exact: true })
		.fill('Synthetic QA correction for workflow test')
	await doctor.getByRole('button', { name: 'Create draft amendment', exact: true }).click()
	await doctor.getByRole('button', { name: 'Save draft', exact: true }).waitFor()
	await doctor.getByLabel('Reason for amendment', { exact: true }).waitFor({ state: 'hidden' })
	await doctor.locator('[data-testid="report-body-editor"] .ProseMirror').fill('QA AMENDED REPORT\nRevised synthetic test observations.\nRevised synthetic test conclusion.')
	await doctor.getByRole('button', { name: 'Save draft', exact: true }).click()
	const originalAfter = await document(doctor, 'Clinic Report', fixture.report)
	assert.ok(originalAfter.amended_by)
	assert.equal(
		(await document(doctor, 'Clinic Report', originalAfter.amended_by)).authorization_status,
		'Draft'
	)
	const after = await doctor.request.post(
		base + '/api/method/clinic_management.report_pdf.download_report_pdf',
		{
			data: { report: fixture.report },
			headers: { 'X-Frappe-CSRF-Token': await doctor.evaluate(() => window.csrf_token) },
		}
	)
	assert.ok((await after.body()).equals(official), 'Authorized PDF changed after amendment')
	const blocked = await doctor.request.put(base + '/api/resource/Clinic%20Report/' + fixture.report, {
		data: { body: 'Unauthorized alteration' },
		headers: { 'X-Frappe-CSRF-Token': await doctor.evaluate(() => window.csrf_token) },
	})
	assert.equal(blocked.status(), 403)
	const other = await session(fixture.users[1], 'Temporary-QA-account-29!')
	await other.goto(base + '/clinic#/reports')
	await other.locator('.clinic-navigation').waitFor()
	const rejected = await api(other, 'clinic_management.authorization.sign_report', {
		report: originalAfter.amended_by,
		password: '5284',
		modified: (await document(other, 'Clinic Report', originalAfter.amended_by)).modified,
	})
	assert.equal(rejected.data.message.ok, false)
	console.log('Amendment, immutable original PDF, direct-edit protection and wrong-doctor rejection passed')
	assert.deepEqual(errors, [], 'Browser runtime errors')
} catch (error) {
	for (let i = 0; i < contexts.length; i++) {
		const page = contexts[i].pages()[0]
		if (page)
			await page.screenshot({ path: fileURLToPath(new URL(`failure-${i}.png`, output)) }).catch(() => {})
	}
	throw error
} finally {
	await browser.close()
}
