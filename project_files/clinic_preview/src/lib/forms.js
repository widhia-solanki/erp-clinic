// Opens the appointment dialog (components/AppointmentDialog.vue, mounted once in App.vue).
import { reactive } from 'vue'

export const appointmentDialog = reactive({ open: false, appt: null, patientId: null })

export function bookAppointment(appt = null, patientId = null) {
	appointmentDialog.appt = appt
	appointmentDialog.patientId = patientId
	appointmentDialog.open = true
}
