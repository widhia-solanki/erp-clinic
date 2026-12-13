# Backend and database (clinic_management)

Plain Frappe v15 + one app, `project_files/apps/clinic_management`. No ERPNext, no WhatsApp (out of scope for now).

## Run on Windows (Docker Desktop)

1. Install Docker Desktop with the WSL 2 backend (Linux containers). Give WSL at least 3 GB RAM.
2. In PowerShell, from the repo folder:
   ```powershell
   copy .env.example .env      # optional: change passwords / port
   # Set ADMIN_PASSWORD and DB_ROOT_PASSWORD in .env before starting.
docker compose up -d --build
   docker compose logs -f create-site   # first start takes a few minutes
   ```
3. Open http://localhost:8080 and log in as `Administrator` with the `ADMIN_PASSWORD` you set in `.env`.

Optional demo logins (owner@, doctor@, reception@clinic.local) and sample data:
```powershell
docker compose exec backend bench --site clinic.localhost execute clinic_management.demo.create --kwargs "{'password': 'demo-pass-123'}"
```
Stop: `docker compose down`. Delete all data: `docker compose down -v`.

Containers: `db` (MariaDB 10.6, 256 MB buffer pool), `redis` (one instance: cache db 0, queue db 1), `backend` (gunicorn 1 worker × 4 threads), `worker`, `frontend` (nginx), plus two one-shot setup jobs. No websocket and no scheduler container. Only named volumes are used (no bind mounts), so Windows file sharing is not involved. `.gitattributes` keeps LF line endings.

## Data model

| Doctype | Naming | Key fields / rules |
|---|---|---|
| Clinic Patient | PAT-##### | name, mobile (unique, normalised to 10 digits), age 0-120, gender, blood group, email, address, referred_by → Referral Doctor |
| Clinic Appointment | APT-##### | patient, doctor → Doctor, date, time, status (Scheduled, Confirmed, Completed, Cancelled, No-show), reason. Hidden unique `doctor_slot` / `patient_slot` columns block double booking at DB level; cancelling frees the slot |
| Doctor | DOC-##### | name, specialty, mobile, email, optional user login (linking adds the Clinic Doctor role), Active/Inactive |
| Report Template | template name | body with `{{ variables }}`, Enabled/Disabled. Unknown variables are rejected. Plain text substitution, not Jinja |
| Clinic Report | REP-##### | patient, template, doctor, date, body. Empty body is filled from the template. Print format "Clinic Report" |
| Referral Doctor | REF-##### | name, mobile (unique), age, gender, specialty, clinic/hospital, email, address, status |
| Clinic Service | service name | cost (INR), description, status |
| Clinic Settings (single) | | clinic name, contact, opening/closing time, slot length, break |

`Doctor` is one doctype more than the plan listed; appointments and reports need a doctor record that may or may not have a login.

## Roles

| | Owner | Doctor | Reception |
|---|---|---|---|
| Patients, Appointments | full | read | create, read, write |
| Clinic Report | full | create, read, write (only under own name) | none |
| Report Template | full | read | none |
| Referral Doctor | full | select | select |
| Clinic Service | full | none | none |
| Analytics | yes | yes | no |

## API

CRUD: Frappe REST, `/api/resource/<DocType>` (same permissions and validation). Extra endpoints under `/api/method/`:

| Method | Purpose |
|---|---|
| `clinic_management.api.me` (GET) | user, clinic roles, allowed pages, edit flags |
| `clinic_management.api.search_patients?query=` (GET) | by mobile prefix or name |
| `clinic_management.api.patient_history?patient=` (GET) | appointments, and reports if allowed |
| `clinic_management.api.delete_patient` (POST) | Owner/System Manager permanent delete when the patient's appointments and reports have been deleted individually; patient service rows are removed with the patient |
| `clinic_management.api.delete_appointment` (POST) | Delete one appointment after checking its DocType delete permission |
| `clinic_management.api.delete_report` (POST) | Delete one report after checking its DocType delete permission |
| `clinic_management.api.doctors` (GET) | active doctors |
| `clinic_management.api.available_slots?doctor=&date=` (GET) | slots marked free / booked / past |
| `clinic_management.api.set_appointment_status` (POST) | appointment, status |
| `clinic_management.api.template_variables` (GET) | list of `{{ }}` variables |
| `clinic_management.api.render_report` (GET/POST) | template, patient, doctor, report_date → filled text |
| `clinic_management.api.duplicate_template` (POST) | copy, starts Disabled |
| `clinic_management.analytics.summary?from_date=&to_date=` (GET) | totals, status mix, rates, daily, doctor-wise, busiest days/hours, gender and age mix (max 366 days) |

Print a report: `/printview?doctype=Clinic%20Report&name=REP-00001&format=Clinic%20Report`.

### Deletion

Patients, appointments, and written reports have separate delete actions. Appointment and report deletion uses Frappe REST `DELETE /api/resource/<DocType>/<name>` and each DocType's delete permission. A patient cannot be deleted while linked appointments or reports remain; delete those records individually first. Deleting the patient then removes patient-owned service rows.

## Not done yet

- The Docker stack itself was not run (no working Docker in the build sandbox). The app was tested on a native Frappe 15.124 + MariaDB 10.6 + Redis 7.2 bench.
- `apps/imaging_diagnostics` is left in the repo but is no longer built or installed (cleanup waits on PLAN Q1).
