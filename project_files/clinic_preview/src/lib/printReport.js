import { toast } from 'frappe-ui'
import { pdfBlob, downloadPdf } from './api'

// Printing and downloading use the same server-generated PDF. Unsigned reports
// are watermarked by the server; authorized PDFs are stored immutable snapshots.
export async function printReport(report) {
  let frame, url
  try {
    const blob = await pdfBlob('clinic_management.report_pdf.download_report_pdf', { report: report.id })
    url = URL.createObjectURL(blob)
    frame = document.createElement('iframe')
    frame.title = 'Report PDF for printing'
    frame.style.cssText = 'position:fixed;right:0;bottom:0;width:1px;height:1px;border:0;'
    frame.src = url
    frame.onload = () => {
      setTimeout(() => {
        try { frame.contentWindow.focus(); frame.contentWindow.print() } catch { window.open(url, '_blank', 'noopener') }
      }, 500)
    }
    document.body.append(frame)
    setTimeout(() => { frame.remove(); URL.revokeObjectURL(url) }, 300000)
  } catch (e) { frame?.remove(); if (url) URL.revokeObjectURL(url); toast.error(e.message) }
}
export const printStoredReport = printReport
export async function downloadStoredReport(report) {
  try { await downloadPdf('clinic_management.report_pdf.download_report_pdf', { report: report.id }) }
  catch (e) { toast.error(e.message) }
}
export async function previewStoredReport(report) {
  try {
    const blob = await pdfBlob('clinic_management.report_pdf.download_report_pdf', { report: report.id }), url = URL.createObjectURL(blob)
    const link = document.createElement('a'); link.href = url; link.target = '_blank'; link.rel = 'noopener'; link.click()
    setTimeout(() => URL.revokeObjectURL(url), 300000)
  } catch (e) { toast.error(e.message) }
}
