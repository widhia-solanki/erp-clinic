/* Shared by the visual editor, print preview and Chromium PDF service.
 * All saved distances are millimetres; typography is in points. No rasterized text.
 */
;(() => {
	'use strict'
	const MM = 96 / 25.4
	const FONTS = ['Report Sans', 'Report Serif', 'Report Mono']
	const MODALITIES = [
		'Ultrasound',
		'Obstetric Ultrasound',
		'Colour Doppler',
		'X-Ray',
		'CT',
		'MRI',
		'General Imaging',
	]
	const clone = (v) => JSON.parse(JSON.stringify(v))
	const clamp = (v, min, max, fallback = min) =>
		Math.min(max, Math.max(min, Number.isFinite(Number(v)) ? Number(v) : fallback))
	const round = (v) => Math.round(v * 100) / 100
	const esc = (v) =>
		String(v ?? '').replace(
			/[&<>"']/g,
			(c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]
		)
	const fill = (text, values = {}) =>
		String(text ?? '').replace(/\{\{\s*([A-Za-z_]\w*)\s*\}\}/g, (_, key) => String(values[key] ?? ''))
	const color = (v, fallback = '#111827') => (/^#[\da-f]{3,8}$/i.test(v || '') ? v : fallback)
	const safeImage = (v) =>
		/^(\/files\/|\/private\/files\/|data:image\/(png|jpeg|webp|svg\+xml);base64,)/i.test(v || '') ? v : ''
	const uid = () =>
		globalThis.crypto?.randomUUID?.() || `el-${Date.now()}-${Math.random().toString(36).slice(2)}`
	function geometry(layout) {
		const p = layout.page,
			width = p.orientation === 'landscape' ? 297 : 210,
			height = p.orientation === 'landscape' ? 210 : 297
		return {
			width,
			height,
			contentWidth: round(width - p.margins.left - p.margins.right),
			bodyTop: round(p.margins.top + p.headerHeight + p.gap),
			bodyHeight: round(
				height -
					p.margins.top -
					p.margins.bottom -
					p.headerHeight -
					p.footerHeight -
					p.signatureHeight -
					p.gap * 3
			),
			footerTop: round(height - p.margins.bottom - p.footerHeight),
			signatureTop: round(height - p.margins.bottom - p.footerHeight - p.gap - p.signatureHeight),
		}
	}
	function element(kind = 'text', extra = {}) {
		return {
			id: uid(),
			kind,
			x: 2,
			y: 2,
			w: kind === 'qr' ? 22 : 65,
			h: kind === 'line' ? 0.5 : kind === 'qr' ? 22 : 10,
			text: kind === 'qr' ? '{{ verification_url }}' : 'Your text',
			src: '',
			fontFamily: FONTS[0],
			fontSize: 10,
			lineHeight: 1.35,
			letterSpacing: 0,
			bold: false,
			italic: false,
			align: 'left',
			valign: 'top',
			color: '#111827',
			fill: kind === 'rect' || kind === 'ellipse' ? '#e5e7eb' : '#ffffff',
			opacity: 1,
			borderWidth: 0,
			borderColor: '#6b7280',
			padding: 0,
			radius: 0,
			locked: false,
			fit: 'contain',
			keepAspect: true,
			...extra,
		}
	}
	function defaultLayout() {
		return {
			version: 2,
			page: {
				orientation: 'portrait',
				margins: { top: 10, right: 12, bottom: 10, left: 12 },
				headerHeight: 37,
				footerHeight: 24,
				signatureHeight: 34,
				signatureEveryPage: false,
				gap: 4,
				repeatHeader: true,
				repeatFooter: true,
				showPatientInfo: true,
				repeatPatientInfo: true,
				fontFamily: FONTS[0],
				fontSize: 10.5,
				lineHeight: 1.5,
			},
			signature: [element('signature', { x: 100, y: 0, w: 86, h: 34, fontSize: 8 })],
			header: [
				element('text', {
					text: '{{ clinic_name }}',
					w: 180,
					h: 11,
					fontSize: 19,
					bold: true,
					color: '#16324f',
				}),
				element('text', {
					text: '{{ clinic_address }}\n{{ clinic_phone }}  {{ clinic_email }}',
					y: 14,
					w: 180,
					h: 14,
					fontSize: 9,
					color: '#4b5563',
				}),
				element('line', { x: 0, y: 34, w: 186, h: 0.5, fill: '#16324f' }),
			],
			footer: [
				element('line', { x: 0, y: 0, w: 186, h: 0.3, fill: '#9ca3af' }),
				element('text', {
					text: '{{ doctor_name }}\n{{ doctor_qualifications }}  {{ doctor_registration }}',
					y: 3,
					w: 125,
					h: 13,
					fontSize: 9,
					bold: true,
				}),
				element('text', {
					text: 'Page {{ page_number }} of {{ total_pages }}',
					x: 137,
					y: 3,
					w: 48,
					h: 7,
					align: 'right',
					fontSize: 8,
				}),
				element('text', {
					text: 'Medical imaging report · Correlate with clinical findings.',
					y: 18,
					w: 184,
					h: 5,
					fontSize: 7,
					color: '#6b7280',
				}),
			],
		}
	}
	function normalizeLayout(input) {
		if (typeof input === 'string') {
			try {
				input = JSON.parse(input)
			} catch {
				input = null
			}
		}
		const d = defaultLayout(),
			value = input && typeof input === 'object' ? input : d
		const p = { ...d.page, ...value.page, margins: { ...d.page.margins, ...value.page?.margins } }
		p.orientation = p.orientation === 'landscape' ? 'landscape' : 'portrait'
		for (const side of ['top', 'right', 'bottom', 'left'])
			p.margins[side] = clamp(p.margins[side], 5, 30, d.page.margins[side])
		const height = p.orientation === 'landscape' ? 210 : 297
		p.signatureHeight = clamp(p.signatureHeight, 32, 50, 34)
		p.signatureEveryPage = !!p.signatureEveryPage
		p.gap = clamp(p.gap, 2, 10, 4)
		// Always reserve at least 40 mm for flowing content, even after orientation changes.
		const regionBudget = Math.max(
			0,
			height - p.margins.top - p.margins.bottom - p.signatureHeight - 3 * p.gap - 40
		)
		p.headerHeight = clamp(p.headerHeight, 0, Math.min(100, regionBudget), 37)
		p.footerHeight = clamp(p.footerHeight, 0, Math.min(90, regionBudget - p.headerHeight), 24)
		p.fontFamily = FONTS.includes(p.fontFamily) ? p.fontFamily : FONTS[0]
		p.fontSize = clamp(p.fontSize, 8, 20, 10.5)
		p.lineHeight = clamp(p.lineHeight, 1.1, 2.5, 1.5)
		for (const key of ['repeatHeader', 'repeatFooter', 'showPatientInfo', 'repeatPatientInfo'])
			p[key] = p[key] !== false
		const result = { version: 2, page: p, header: [], footer: [], signature: [] },
			g = geometry(result),
			ids = new Set()
		for (const region of ['header', 'footer', 'signature']) {
			result[region] = (Array.isArray(value[region]) ? value[region] : d[region])
				.slice(0, 100)
				.map((v) => {
					const e = element(
						['text', 'image', 'line', 'rect', 'ellipse', 'qr', 'signature'].includes(v.kind)
							? v.kind
							: 'text',
						v
					)
					e.kind = ['text', 'image', 'line', 'rect', 'ellipse', 'qr', 'signature'].includes(v.kind)
						? v.kind
						: 'text'
					if (e.kind === 'signature') {
						e.w = Math.max(65, e.w)
						e.h = Math.max(32, e.h)
						e.opacity = 1
						e.padding = 0
						e.borderWidth = 0
					}
					if (!e.id || ids.has(e.id)) e.id = uid()
					ids.add(e.id)
					e.w = round(clamp(e.w, 1, g.contentWidth, 65))
					e.h = round(clamp(e.h, 0.2, Math.max(0.2, p[`${region}Height`]), 10))
					e.x = round(clamp(e.x, 0, g.contentWidth - e.w))
					e.y = round(clamp(e.y, 0, Math.max(0, p[`${region}Height`] - e.h)))
					e.fontFamily = FONTS.includes(e.fontFamily) ? e.fontFamily : FONTS[0]
					e.fontSize = clamp(e.fontSize, 5, 72, 10)
					e.lineHeight = clamp(e.lineHeight, 1, 3, 1.35)
					e.letterSpacing = clamp(e.letterSpacing, -2, 10, 0)
					e.opacity = clamp(e.opacity, 0, 1, 1)
					e.padding = clamp(e.padding, 0, Math.min(10, e.h / 3), 0)
					e.borderWidth = clamp(e.borderWidth, 0, 3, 0)
					e.radius = clamp(e.radius, 0, 20, 0)
					e.align = ['left', 'center', 'right', 'justify'].includes(e.align) ? e.align : 'left'
					e.valign = ['top', 'middle', 'bottom'].includes(e.valign) ? e.valign : 'top'
					e.fit = e.fit === 'cover' ? 'cover' : 'contain'
					e.color = color(e.color)
					e.fill = color(e.fill, '#ffffff')
					e.borderColor = color(e.borderColor, '#6b7280')
					e.text = String(e.text ?? '').slice(0, 20000)
					e.src = safeImage(e.src)
					e.locked = !!e.locked
					return e
				})
			if (!p[`${region}Height`]) result[region] = []
		}
		if (!result.signature.some((e) => e.kind === 'signature'))
			result.signature.push(
				element('signature', { x: g.contentWidth - 86, y: 0, w: 86, h: 32, fontSize: 8 })
			)
		// Authorization must remain visible above decorative signature-area layers.
		result.signature = [
			...result.signature.filter((e) => e.kind !== 'signature'),
			...result.signature.filter((e) => e.kind === 'signature'),
		]
		return result
	}
	function legacyLayout(info = {}) {
		const d = defaultLayout(),
			width = geometry(d).contentWidth
		if (info.logo) {
			d.header.unshift(element('image', { src: safeImage(info.logo), x: 0, y: 0, w: 24, h: 24 }))
			d.header[1].x = 28
			d.header[1].w = width - 28
			d.header[2].x = 28
			d.header[2].w = width - 28
		}
		for (const region of ['header', 'footer']) {
			if (!info[region] || typeof DOMParser === 'undefined') continue
			const doc = new DOMParser().parseFromString(info[region], 'text/html')
			const nodes = [...doc.body.querySelectorAll('[data-canvas-item]')]
			const offset = region === 'header' ? 31 : 0,
				oldHeight = width / 3.3
			if (nodes.length) {
				d[region] = region === 'header' ? d.header.filter((e) => e.kind !== 'line') : []
				for (const n of nodes) {
					const img = n.querySelector('img')
					d[region].push(
						element(img ? 'image' : 'text', {
							x: (Number(n.dataset.x || 0) / 100) * width,
							y: offset + (Number(n.dataset.y || 0) / 100) * oldHeight,
							w: (Number(n.dataset.w || 45) / 100) * width,
							h: (Number(n.dataset.h || 24) / 100) * oldHeight,
							fontSize: Number(n.dataset.fontSize || 14) * 0.75,
							text: htmlText(n),
							src: img?.getAttribute('src') || '',
						})
					)
				}
				d.page[`${region}Height`] = offset + oldHeight
			} else {
				d[region] = region === 'header' ? d.header.filter((e) => e.kind !== 'line') : []
				d[region].push(
					element('text', { y: offset, w: width, h: 20, text: htmlText(doc.body), fontSize: 9 })
				)
				d.page[`${region}Height`] = offset + 22
			}
		}
		return normalizeLayout(d)
	}
	function htmlText(node) {
		const copy = node.cloneNode(true)
		copy.querySelectorAll('script,style,iframe,object').forEach((e) => e.remove())
		copy.querySelectorAll('br').forEach((e) => e.replaceWith('\n'))
		copy.querySelectorAll('p,div,h1,h2,h3,li,tr').forEach((e) => e.append('\n'))
		return copy.textContent.trim()
	}
	function elementHtml(e, values = {}, positioned = true) {
		const style = `${positioned ? `position:absolute;left:${e.x}mm;top:${e.y}mm;` : ''}width:${e.w}mm;height:${e.h}mm;box-sizing:border-box;opacity:${e.opacity};border:${e.borderWidth}mm solid ${e.borderColor};border-radius:${e.kind === 'ellipse' ? '50%' : `${e.radius}mm`};overflow:hidden;`
		let inner = ''
		if (e.kind === 'text')
			inner = `<div class="report-element-text" style="width:100%;max-height:100%;white-space:pre-wrap;overflow-wrap:anywhere;font-family:'${e.fontFamily}','Report Devanagari',sans-serif;font-size:${e.fontSize}pt;line-height:${e.lineHeight};letter-spacing:${e.letterSpacing}pt;font-weight:${e.bold ? 700 : 400};font-style:${e.italic ? 'italic' : 'normal'};text-align:${e.align};color:${e.color};">${esc(fill(e.text, values))}</div>`
		if (e.kind === 'image' && safeImage(e.src))
			inner = `<img src="${esc(e.src)}" alt="${esc(e.text || 'Report image')}" style="display:block;width:100%;height:100%;object-fit:${e.fit};">`
		if (e.kind === 'qr') {
			const text = fill(e.text, values)
			if (text && globalThis.qrcode) {
				const qr = globalThis.qrcode(0, 'M')
				qr.addData(text, 'Byte')
				qr.make()
				inner = qr
					.createSvgTag({ scalable: true })
					.replace('<svg ', '<svg style="width:100%;height:100%;display:block" ')
			}
		}
		if (e.kind === 'signature') {
			const a = values.authorization
			if (a?.signature && safeImage(a.signature)) {
				inner = `<div style="width:100%;height:100%;color:${e.color};font-family:'${e.fontFamily}','Report Devanagari',sans-serif;font-size:${e.fontSize}pt;line-height:${e.lineHeight};letter-spacing:${e.letterSpacing}pt"><div style="height:12mm;display:flex;justify-content:flex-end;gap:2mm"><img src="${esc(a.signature)}" alt="Authorized handwritten signature" style="width:48mm;max-width:70%;height:12mm;object-fit:contain">${a.stamp ? `<img src="${esc(a.stamp)}" alt="Professional stamp" style="width:20mm;max-width:26%;height:12mm;object-fit:contain">` : ''}</div><div class="signature-credentials" style="height:calc(100% - 12mm);overflow:hidden;text-align:${e.align}"><b>${esc(a.doctor_name)}</b><br>${esc([a.qualifications, a.designation].filter(Boolean).join(' · '))}<br>Reg. ${esc(a.registration)}<br>Authorized: ${esc(a.authorized_at)}<br>Version ${esc(a.version)} · ID ${esc(a.verification_id)}</div></div>`
			} else
				inner = `<div style="width:100%;height:100%;display:flex;align-items:center;justify-content:center;border:0.2mm dashed #cbd5e1;color:#64748b;font:8pt 'Report Sans',sans-serif;text-align:center">${values.editor ? 'Doctor Signature Block\nApplied after PIN authorization' : 'Not authorized'}</div>`
		}
		const background = ['rect', 'ellipse', 'line'].includes(e.kind) ? `background:${e.fill};` : ''
		return `<div class="report-element" data-element-id="${esc(e.id)}" data-kind="${e.kind}" style="${style}${background}padding:${e.padding}mm;display:flex;align-items:${e.valign === 'middle' ? 'center' : e.valign === 'bottom' ? 'flex-end' : 'flex-start'};">${inner}</div>`
	}
	function fontCss(base = '/assets/clinic_management/report-fonts/', embedded = {}) {
		return [
			['Report Sans', 'ReportSans'],
			['Report Serif', 'ReportSerif'],
			['Report Mono', 'ReportMono'],
			['Report Devanagari', 'ReportDevanagari'],
		]
			.map(
				([family, file]) =>
					`@font-face{font-family:'${family}';src:url('${embedded[file] || `${base}${file}.ttf`}') format('truetype');font-style:normal;font-weight:100 900;font-display:block;}`
			)
			.join('')
	}
	const CSS = `
    .report-document{margin:0;color:#111827;box-sizing:border-box;font-synthesis:style;}
    .report-document *{box-sizing:border-box;}
    .report-page{position:relative;background:white;margin:0;overflow:hidden;break-after:page;page-break-after:always;isolation:isolate;}
    .report-page:last-child{break-after:auto;page-break-after:auto;}
    .report-region,.report-body{position:absolute;}
    .report-body{overflow:hidden;font-family:var(--report-font),'Report Devanagari',sans-serif;font-size:var(--report-size);line-height:var(--report-leading);}
    .report-flow{display:flow-root;}
    .report-block{margin:0 0 2.2mm;white-space:pre-wrap;overflow-wrap:anywhere;}
    .report-heading{font-size:1.03em;font-weight:700;line-height:1.4;margin:2.5mm 0 1.5mm;white-space:pre-wrap;overflow-wrap:anywhere;}
    .report-title{font-size:1.22em;text-align:center;border-bottom:0.25mm solid #d1d5db;padding-bottom:2mm;margin:1mm 0 3mm;}
    .report-patient{display:grid;grid-template-columns:1fr 1fr;gap:1.4mm 5mm;padding:2.5mm 0;margin:0 0 4mm;border-top:0.25mm solid #d1d5db;border-bottom:0.25mm solid #d1d5db;font-size:9pt;line-height:1.4;overflow-wrap:anywhere;}
    .report-patient b{font-weight:650;}
    .report-table{width:100%;border-collapse:collapse;table-layout:fixed;margin:0 0 3mm;font-size:0.95em;}
    .report-table td,.report-table th{border:0.2mm solid #c7cbd1;padding:1.5mm 2mm;text-align:left;vertical-align:top;white-space:pre-wrap;overflow-wrap:anywhere;}
    .report-table th{background:#f3f4f6;font-weight:650;}
    .report-watermark{position:absolute;left:0;right:0;top:1mm;text-align:center;color:#b91c1c;font:700 8pt 'Report Sans',sans-serif;z-index:999;pointer-events:none;letter-spacing:.5pt;}
    .report-watermark::after{content:attr(data-mark);position:absolute;top:120mm;left:0;right:0;transform:rotate(-30deg);font-size:28pt;color:#b91c1c1a;white-space:nowrap;}
    @media print{.report-document{margin:0!important;padding:0!important;} .report-page{margin:0!important;box-shadow:none!important;}html,body{margin:0!important;padding:0!important;background:white!important;-webkit-print-color-adjust:exact;print-color-adjust:exact;}}
  `
	function patientHtml(v) {
		const rows = [
			['Patient', v.patient_name],
			['UHID', v.patient_id],
			['Age / Sex', [v.age, v.gender].filter((x) => x !== '' && x != null).join(' / ')],
			['Exam date / time', [v.report_date, v.report_time].filter(Boolean).join(' · ')],
			['Referred by', v.referring_doctor],
			['Examination', v.examination_name],
			['Accession / Report', v.accession_number || v.report_number],
		]
		return `<div class="report-patient">${rows.map(([label, value]) => `<div><b>${label}:</b> ${esc(value || '—')}</div>`).join('')}</div>`
	}
	function bodyBlocks(text, doc) {
		if (/^\s*<(?:p|h[1-6]|ul|ol|div|table|blockquote)\b/i.test(text)) {
			const source = new DOMParser().parseFromString(text, 'text/html')
			const allowed = new Set(['P', 'H1', 'H2', 'H3', 'UL', 'OL', 'LI', 'B', 'STRONG', 'I', 'EM', 'S', 'BR', 'BLOCKQUOTE', 'TABLE', 'THEAD', 'TBODY', 'TR', 'TH', 'TD'])
			const clean = (node) => {
				if (node.nodeType === 3) return doc.createTextNode(node.textContent)
				if (node.nodeType !== 1 || ['SCRIPT', 'STYLE', 'IFRAME', 'SVG', 'IMG', 'OBJECT'].includes(node.tagName)) return null
				const result = doc.createElement(allowed.has(node.tagName) ? node.tagName.toLowerCase() : 'span')
				if (/^(left|center|right|justify)$/.test(node.style?.textAlign || '')) result.style.textAlign = node.style.textAlign
				for (const child of node.childNodes) { const safe = clean(child); if (safe) result.append(safe) }
				return result
			}
			return [...source.body.children].map((node) => {
				const block = clean(node)
				if (!block) return null
				if (/^H[1-6]$/.test(block.tagName)) block.className = 'report-heading' + (block.tagName === 'H1' ? ' report-title' : '')
				else if (block.tagName === 'TABLE') block.className = 'report-table'
				else block.classList.add('report-block')
				return block
			}).filter(Boolean)
		}
		const result = [],
			lines = String(text || '')
				.replace(/\r\n/g, '\n')
				.split('\n')
		let paragraph = []
		const flush = () => {
			if (!paragraph.length) return
			const el = doc.createElement('p')
			el.className = 'report-block'
			el.textContent = paragraph.join('\n')
			result.push(el)
			paragraph = []
		}
		const headings =
			/^(clinical indication|indication|technique|findings|measurements|impression|conclusion|recommendations|comparison)\s*:?$/i
		for (let i = 0; i < lines.length; i++) {
			const line = lines[i]
			if (line.includes('|') && /^\s*\|?\s*:?-{3,}/.test(lines[i + 1] || '')) {
				flush()
				const table = doc.createElement('table')
				table.className = 'report-table'
				const split = (s) =>
					s
						.trim()
						.replace(/^\||\|$/g, '')
						.split('|')
						.map((v) => v.trim())
				const head = table.createTHead().insertRow()
				split(line).forEach((value) => {
					const cell = doc.createElement('th')
					cell.textContent = value
					head.append(cell)
				})
				const tbody = table.createTBody()
				i++
				while (i + 1 < lines.length && lines[i + 1].includes('|') && lines[i + 1].trim()) {
					const row = tbody.insertRow()
					split(lines[++i]).forEach((value) => {
						row.insertCell().textContent = value
					})
				}
				result.push(table)
				continue
			}
			if (!line.trim()) {
				flush()
				continue
			}
			if (/^#{1,3}\s/.test(line) || headings.test(line.trim())) {
				flush()
				const el = doc.createElement('h2')
				el.className = 'report-heading' + (/^#\s/.test(line) ? ' report-title' : '')
				el.textContent = line.replace(/^#{1,3}\s+/, '')
				result.push(el)
			} else paragraph.push(line)
		}
		flush()
		return result
	}
	async function waitAssets(root) {
		const doc = root.ownerDocument
		await Promise.all(FONTS.concat('Report Devanagari').map((f) => doc.fonts.load(`12px '${f}'`)))
		await doc.fonts.ready
		await Promise.all(
			[...root.querySelectorAll('img')].map((img) =>
				img.complete
					? Promise.resolve()
					: new Promise((resolve, reject) => {
							img.onload = resolve
							img.onerror = () =>
								reject(
									new Error(
										'A report image could not be loaded. Replace or upload the image again.'
									)
								)
						})
			)
		)
		if ([...root.querySelectorAll('img')].some((img) => !img.naturalWidth))
			throw new Error('A report image could not be loaded. Replace or upload the image again.')
	}
	async function renderReport(root, payload = {}) {
		const doc = root.ownerDocument,
			layout = payload.layout ? normalizeLayout(payload.layout) : legacyLayout(payload.legacy),
			p = layout.page,
			g = geometry(layout),
			values = payload.values || {}
		let style = doc.querySelector('style[data-report-styles]')
		if (!style) {
			style = doc.createElement('style')
			style.dataset.reportStyles = '1'
			doc.head.append(style)
		}
		style.textContent =
			fontCss(payload.fontBase, payload.fonts) +
			CSS +
			`@page{size:${g.width}mm ${g.height}mm;margin:0;}`
		root.classList.add('report-document')
		root.replaceChildren()
		root.style.setProperty('--report-font', `'${p.fontFamily}'`)
		root.style.setProperty('--report-size', `${p.fontSize}pt`)
		root.style.setProperty('--report-leading', p.lineHeight)
		// Fonts must be loaded before measuring any text.
		await waitAssets(root)
		const pages = []
		const newPage = () => {
			if (pages.length >= 100) throw new Error('Report exceeds the 100 page limit.')
			const page = doc.createElement('section')
			page.className = 'report-page'
			page.style.cssText = `width:${g.width}mm;height:${g.height}mm;`
			const body = doc.createElement('div')
			body.className = 'report-body'
			body.style.cssText = `left:${p.margins.left}mm;top:${g.bodyTop}mm;width:${g.contentWidth}mm;height:${g.bodyHeight}mm;`
			const flow = doc.createElement('div')
			flow.className = 'report-flow'
			body.append(flow)
			page.append(body)
			root.append(page)
			if (p.showPatientInfo && (p.repeatPatientInfo || !pages.length))
				flow.insertAdjacentHTML('beforeend', patientHtml(values))
			const item = { page, body, flow }
			pages.push(item)
			return item
		}
		let current = newPage()
		// Unscaled layout measurements keep pagination identical at every editor zoom.
		const fits = () => current.flow.scrollHeight <= current.body.clientHeight
		const emptyHeight = () => current.flow.scrollHeight
		const splitText = (block) => {
			const text = block.textContent,
				graphemes =
					typeof Intl.Segmenter === 'function'
						? [...new Intl.Segmenter(undefined, { granularity: 'grapheme' }).segment(text)].map(
								(s) => s.segment
							)
						: Array.from(text)
			let remaining = graphemes
			while (remaining.length) {
				const piece = block.cloneNode(false)
				current.flow.append(piece)
				let lo = 0,
					hi = remaining.length
				while (lo < hi) {
					const mid = Math.ceil((lo + hi) / 2)
					piece.textContent = remaining.slice(0, mid).join('')
					if (fits()) lo = mid
					else hi = mid - 1
				}
				if (!lo) {
					piece.remove()
					if (emptyHeight() < 1)
						throw new Error(
							'Body text cannot fit within the configured page. Increase the body area.'
						)
					current = newPage()
					continue
				}
				let count = lo
				if (lo < remaining.length) {
					const lastSpace = remaining.slice(0, lo).findLastIndex((c) => /\s/.test(c))
					if (lastSpace > lo * 0.65) count = lastSpace + 1
				}
				piece.textContent = remaining.slice(0, count).join('')
				remaining = remaining.slice(count)
				if (remaining.length) current = newPage()
			}
		}
		const blocks = bodyBlocks(fill(payload.body, values), doc)
		for (let i = 0; i < blocks.length; i++) {
			const block = blocks[i]
			if (block.tagName === 'TABLE') {
				let table = block.cloneNode(false)
				table.append(block.tHead.cloneNode(true))
				let tbody = doc.createElement('tbody')
				table.append(tbody)
				current.flow.append(table)
				for (const row of [...block.tBodies[0].rows]) {
					tbody.append(row)
					if (fits()) continue
					row.remove()
					if (!tbody.rows.length) table.remove()
					current = newPage()
					table = block.cloneNode(false)
					table.append(block.tHead.cloneNode(true))
					tbody = doc.createElement('tbody')
					table.append(tbody)
					current.flow.append(table)
					tbody.append(row)
					if (!fits())
						throw new Error(
							'A measurement table row is taller than the available body area. Shorten the row or increase the body area.'
						)
				}
				continue
			}
			// Keep a section heading with at least the first line of its content.
			if (block.tagName === 'H2' && blocks[i + 1]) {
				current.flow.append(block)
				const probe = doc.createElement('p')
				probe.className = 'report-block'
				probe.textContent = blocks[i + 1].textContent.slice(0, 50)
				current.flow.append(probe)
				const ok = fits()
				probe.remove()
				block.remove()
				if (!ok && current.flow.children.length) current = newPage()
			}
			current.flow.append(block)
			if (fits()) continue
			block.remove()
			if (
				current.flow.children.length &&
				!current.flow.lastElementChild?.classList.contains('report-patient')
			)
				current = newPage()
			current.flow.append(block)
			if (fits()) continue
			block.remove()
			splitText(block)
		}
		pages.forEach(({ page }, i) => {
			const pageValues = {
				...values,
				authorization: payload.authorization,
				page_number: i + 1,
				total_pages: pages.length,
			}
			if (payload.mode !== 'editor' && !payload.authorization) {
				const mark = doc.createElement('div')
				mark.className = 'report-watermark'
				mark.textContent =
					payload.mode === 'sample'
						? 'SAMPLE — NOT VALID FOR CLINICAL USE'
						: 'DRAFT — NOT AUTHORIZED'
				mark.dataset.mark = payload.mode === 'sample' ? 'SAMPLE' : 'DRAFT · NOT AUTHORIZED'
				page.append(mark)
			}
			for (const region of ['header', 'footer', 'signature']) {
				if (payload.hideRegions) continue
				if (
					region === 'signature'
						? !p.signatureEveryPage && i !== pages.length - 1
						: !p[`repeat${region[0].toUpperCase() + region.slice(1)}`] &&
							(region === 'header' ? i !== 0 : i !== pages.length - 1)
				)
					continue
				const el = doc.createElement('div')
				el.className = `report-region report-${region}`
				el.style.cssText = `left:${p.margins.left}mm;top:${region === 'header' ? p.margins.top : region === 'signature' ? g.signatureTop : g.footerTop}mm;width:${g.contentWidth}mm;height:${p[`${region}Height`]}mm;`
				el.innerHTML = layout[region].map((e) => elementHtml(e, pageValues)).join('')
				page.append(el)
			}
		})
		await waitAssets(root)
		// Give wrapped text unused space within its region before treating it as clipped.
		for (const text of root.querySelectorAll('.report-element-text')) {
			if (text.scrollHeight <= text.clientHeight + 1 && text.scrollWidth <= text.clientWidth + 1) continue
			const block = text.closest('.report-element')
			const region = block?.closest('.report-region')
			if (!region) continue
			const peers = [...region.querySelectorAll('.report-element')].filter((peer) => peer !== block)
			const box = (el) => ({ left: el.offsetLeft, top: el.offsetTop, right: el.offsetLeft + el.offsetWidth, bottom: el.offsetTop + el.offsetHeight })
			let bounds = box(block)
			let right = region.clientWidth
			for (const peer of peers) {
				const other = box(peer)
				if (other.left >= bounds.right - 1 && other.top < bounds.bottom && other.bottom > bounds.top)
					right = Math.min(right, other.left)
			}
			if (right > bounds.right) block.style.width = `${right - bounds.left}px`
			bounds = box(block)
			let bottom = region.clientHeight
			for (const peer of peers) {
				const other = box(peer)
				if (other.top >= bounds.bottom - 1 && other.left < bounds.right && other.right > bounds.left)
					bottom = Math.min(bottom, other.top)
			}
			if (bottom > bounds.bottom) block.style.height = `${bottom - bounds.top}px`
		}
		// Cropped medical text must be surfaced, never silently printed.
		const overflow = [...root.querySelectorAll('.report-element-text,.signature-credentials')].find(
			(el) => el.scrollHeight > el.clientHeight + 1 || el.scrollWidth > el.clientWidth + 1
		)
		if (overflow && !payload.allowTextOverflow)
			throw new Error(
				`Text block does not fit [element:${overflow.closest('.report-element')?.dataset.elementId || 'signature'}].`
			)
		return { pages: pages.length, width: g.width, height: g.height, layout }
	}
	globalThis.ClinicReports = {
		MM,
		FONTS,
		MODALITIES,
		clone,
		clamp,
		round,
		esc,
		fill,
		uid,
		element,
		defaultLayout,
		normalizeLayout,
		geometry,
		legacyLayout,
		elementHtml,
		fontCss,
		CSS,
		renderReport,
	}
})()
