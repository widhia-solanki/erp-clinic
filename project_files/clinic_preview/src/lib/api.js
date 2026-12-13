// Thin client for the Frappe backend. The app is served by Frappe at /clinic, so the login
// cookie is sent automatically and the CSRF token is injected into the page by www/clinic.py.

const LOGIN_URL = '/login?redirect-to=/clinic'

const stripHtml = (html) =>
	String(html ?? '')
		.replace(/<[^>]*>/g, ' ')
		.replace(/&nbsp;/g, ' ')
		.replace(/&amp;/g, '&')
		.replace(/&lt;/g, '<')
		.replace(/&gt;/g, '>')
		.replace(/&quot;/g, '"')
		.replace(/&#39;/g, "'")
		.replace(/\s+/g, ' ')
		.trim()

// Frappe reports validation problems in `_server_messages` (a JSON list of JSON strings).
function errorMessage(data, fallback) {
	try {
		if (data?._server_messages) {
			const messages = JSON.parse(data._server_messages).map((m) => stripHtml(JSON.parse(m).message)).filter(Boolean)
			if (messages.length) return messages.join(' ')
		}
	} catch {
		/* fall through */
	}
	if (data?.exception) return stripHtml(String(data.exception).split(': ').slice(1).join(': ') || data.exception)
	return fallback
}

async function request(url, { method = 'GET', params, body } = {}) {
	let target = url
	if (params) {
		const qs = new URLSearchParams()
		for (const [k, v] of Object.entries(params)) {
			if (v === undefined || v === null || v === '') continue
			qs.set(k, typeof v === 'object' ? JSON.stringify(v) : String(v))
		}
		const text = qs.toString()
		if (text) target += (url.includes('?') ? '&' : '?') + text
	}
	const headers = { Accept: 'application/json' }
	if (body !== undefined) headers['Content-Type'] = 'application/json'
	if (method !== 'GET') headers['X-Frappe-CSRF-Token'] = window.csrf_token ?? ''

	let res
	try {
		res = await fetch(target, { method, headers, credentials: 'same-origin', body: body === undefined ? undefined : JSON.stringify(body) })
	} catch {
		throw new Error('Cannot reach the server. Check your connection and try again.')
	}
	const data = await res.json().catch(() => ({}))
	if (res.status === 401) {
		window.location.href = LOGIN_URL
		throw new Error('Your session has ended. Please log in again.')
	}
	if (!res.ok) throw new Error(errorMessage(data, `The server answered with an error (${res.status}).`))
	return data
}

const resource = (doctype, name) => `/api/resource/${encodeURIComponent(doctype)}${name ? `/${encodeURIComponent(name)}` : ''}`

/** List documents. `limit: 0` returns every row. */
export async function list(doctype, { fields = ['*'], filters, orFilters, orderBy, limit = 0 } = {}) {
	const data = await request(resource(doctype), {
		params: { fields, filters, or_filters: orFilters, order_by: orderBy, limit_page_length: limit },
	})
	return data.data
}

export const get = async (doctype, name) => (await request(resource(doctype, name))).data
export const insert = async (doctype, doc) => (await request(resource(doctype), { method: 'POST', body: doc })).data
export const update = async (doctype, name, patch) => (await request(resource(doctype, name), { method: 'PUT', body: patch })).data
export const remove = (doctype, name) => request(resource(doctype, name), { method: 'DELETE' })

/** Call a whitelisted method, for example `call('clinic_management.api.me')`. */
export async function call(method, params, { post = false } = {}) {
	const url = `/api/method/${method}`
	const data = post ? await request(url, { method: 'POST', body: params ?? {} }) : await request(url, { params })
	return data.message
}

/** Upload a public file (for example the logo) and return its URL. */
export async function upload(file, { privateFile = false, attachToClinic = false } = {}) {
	const body = new FormData()
	body.append('file', file, file.name)
	body.append('is_private', privateFile ? '1' : '0')
	if (attachToClinic) { body.append('doctype', 'Clinic Settings'); body.append('docname', 'Clinic Settings') }
	let res
	try {
		res = await fetch('/api/method/upload_file', {
			method: 'POST',
			headers: { Accept: 'application/json', 'X-Frappe-CSRF-Token': window.csrf_token ?? '' },
			credentials: 'same-origin',
			body,
		})
	} catch {
		throw new Error('Cannot reach the server. Check your connection and try again.')
	}
	const data = await res.json().catch(() => ({}))
	if (!res.ok) throw new Error(errorMessage(data, `The upload failed (${res.status}).`))
	return data.message.file_url
}

export async function pdfBlob(method, params) {
	const response = await fetch(`/api/method/${method}`, { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json', 'X-Frappe-CSRF-Token': window.csrf_token ?? '' }, body: JSON.stringify(params) })
	if (!response.ok || !response.headers.get('Content-Type')?.includes('application/pdf')) {
		const data = await response.json().catch(() => ({}))
		throw new Error(errorMessage(data, 'The PDF could not be generated.'))
	}
	return response.blob()
}
export async function downloadPdf(method, params) {
	const blob = await pdfBlob(method, params), url = URL.createObjectURL(blob), link = document.createElement('a')
	link.href = url; link.download = `${params.report || (params.kind === 'report' ? 'Report' : 'Report preview')}.pdf`; link.click()
	setTimeout(() => URL.revokeObjectURL(url), 60000)
}

export const logout = async () => {
	await request('/api/method/logout', { method: 'POST', body: {} })
	window.location.href = '/login'
}
