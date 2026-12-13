import { execFileSync, spawnSync } from 'node:child_process'
import { mkdir, writeFile, unlink } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'

const root = fileURLToPath(new URL('../../../', import.meta.url))
const ui = fileURLToPath(new URL('../', import.meta.url))
const site = process.env.CLINIC_TEST_SITE || 'clinic.localhost'
const bench = (...args) =>
	execFileSync('docker', ['compose', 'exec', '-T', 'backend', 'bench', '--site', site, ...args], {
		cwd: root,
		encoding: 'utf8',
		maxBuffer: 4 * 1024 * 1024,
	})
const result = bench('execute', 'clinic_management.tests.ui_fixture.setup')
const fixture = JSON.parse(
	result
		.trim()
		.split(/\r?\n/)
		.findLast((line) => line.startsWith('{'))
)
const folder = new URL('../../../tmp/ui-check/', import.meta.url)
await mkdir(folder, { recursive: true })
const file = fileURLToPath(new URL(`qa-workflow-${fixture.nonce}.json`, folder))
await writeFile(file, JSON.stringify(fixture))
let status = 1
try {
	const child = spawnSync(process.execPath, ['tests/report-workflow.mjs', file], {
		cwd: ui,
		env: process.env,
		stdio: 'inherit',
	})
	status = child.status ?? 1
} finally {
	console.log(
		bench(
			'execute',
			'clinic_management.tests.ui_fixture.cleanup',
			'--kwargs',
			JSON.stringify({ fixture })
		).trim()
	)
	await unlink(file)
}
process.exit(status)
