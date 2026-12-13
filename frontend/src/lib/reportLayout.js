import '../../public/report-assets/report-qr.js'
import '../../public/report-assets/report-renderer.js'

export const {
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
	renderReport,
} = globalThis.ClinicReports
export const fontBase = new URL(
	`${import.meta.env.BASE_URL}report-assets/report-fonts/`,
	window.location.origin
).href
