# MyERP Plan: Low-Cost Clinic Management on Frappe

Status: draft for review. Last updated 20 Oct 2026.

## 1. Why this plan exists

Two things drive it:

1. **Cost.** A full ERPNext stack is heavy to install and run, and a bigger server costs more every month. The goal is a Frappe-style system that runs on a small, cheap server.
2. **Scope.** The "ERPNext Clinic Management System: Feature Proposal" (18 Oct 2026) defines a basic clinic product: patients, appointments, reports, analytics, WhatsApp, and 3 roles.

### Scope decision

The **clinic proposal is the only scope**. Imaging software and any payment features are not part of this project and are not planned. Anything in the repo that exists only for them is listed for cleanup in section 8.

## 2. Key deviation from the proposal (needs your sign-off)

The proposal says "ERPNext + Healthcare module + Accounts module". This plan **does not install ERPNext** on the site.

| Proposal says | This plan does | Reason |
|---|---|---|
| ERPNext site | Plain Frappe site + one small custom app | ERPNext adds many modules, a large install/migrate time, and more RAM/CPU load |
| Healthcare module | Own lean doctypes (Patient, Appointment, Report Template) | In v15 Healthcare is not part of ERPNext core; it is a separate, larger app |
| Accounts module | Not installed. Analytics is about the whole centre (patients, appointments, doctors), not finance | Analytics needs no general ledger |

Trade-off: no accounting at all, and no future "turn on ERPNext modules" path without migration. If the client needs real accounting later, ERPNext can be added on a bigger server.

## 3. Scope (from the proposal)

### Included

| Area | Deliverable |
|---|---|
| Patient data entry | Registration form (Name, Mobile, Age, Gender, Address), quick search by mobile, simple appointment booking |
| Reporting | Appointment summary, daily patient count, doctor-wise appointment report, clean print formats, and patient reports written from templates (pen icon on the Reports page, and a **Reports** section on each saved patient's form where the Owner or Doctor can write, edit and print that patient's reports) |
| Analytics | Overall centre dashboard: patients, appointments, doctor-wise load, no-show rate, daily/monthly trends (details in section 3.1) |
| WhatsApp | Appointment confirmation, simple appointment reminders, basic notifications |
| Referral Doctor | Under the same **Accounting and Management** group: add, edit and delete the doctors who refer patients (name, mobile, age, gender, specialty, clinic or hospital, email, address, status). Owner only |
| Report Templates | Under the **Management** group, Owner only: add, edit, enable or disable, and duplicate templates written with `{{ variables }}` such as `{{ patient_name }}`. Doctors pick a template, fill it in and print it from the Reports page |
| Service and Cost | Under a collapsible **Accounting and Management** sidebar group: a price list of the centre's services (for example X-Ray, MRI, CT, Sonography) with the cost of each. Owner only |

### Excluded (unchanged from the proposal)

Advanced clinical modules (lab, pharmacy, in-patient), multi-branch/multi-company, inventory/stock, HR and payroll.

### 3.1 Analytics (replaces finance analytics)

Analytics covers the **whole centre's activity**. It is built only from Patient and Appointment data, so it needs no extra data entry.

| Metric | Source |
|---|---|
| Patients registered (today, this month, trend) | Clinic Patient |
| New vs returning patients | Clinic Patient, Clinic Appointment |
| Appointments by status (booked, confirmed, completed, cancelled, no-show) | Clinic Appointment |
| No-show and cancellation rate | Clinic Appointment |
| Completed appointments per day / month | Clinic Appointment |
| Doctor-wise appointments and workload | Clinic Appointment |
| Busiest days and hours | Clinic Appointment |
| Patient mix by gender and age band | Clinic Patient |
| WhatsApp confirmation and reminder delivery rate | Clinic Appointment |

Delivered as Frappe number cards, dashboard charts and 2-3 script/query reports, so no extra service runs on the server. Heavy aggregations use SQL `GROUP BY` on indexed date fields to keep load low.

Finance (income, expenses, accounts) is **not** part of the analytics. See Q8.

## 4. Roles and permissions

Three roles: **Clinic Owner**, **Clinic Doctor**, **Clinic Reception**.

| Doctype / report | Owner | Doctor | Reception |
|---|---|---|---|
| Clinic Patient | full | read | create, read, write |
| Clinic Appointment | full | read | create, read, write |
| Patient reports (written on the Reports page) | full | read, write | none |
| Analytics dashboard | full | read | none (to confirm, Q9) |
| Service and Cost (Accounting and Management) | full | none | none (to confirm, Q10) |
| Referral Doctor (Accounting and Management) | full | none | none (to confirm, Q10) |
| Report Templates (Management) | full | none | none |
| Reports and print formats | full | read, print | none (to confirm) |
| Users, settings, WhatsApp settings | full | none | none |

Implementation notes:
- Patient reports and Report Templates are limited to Owner and Doctor by doctype permissions, so Reception cannot see them. Only Owner can edit templates.
- Reports get explicit role lists. Dashboard charts and number cards need per-role checks too.
- Owner is a custom role, not just System Manager, so rights are explicit. The Administrator account is for setup only.

## 5. Data model (planned)

New standalone app: **`clinic_management`** (no ERPNext, no Healthcare dependency).

| Doctype | Key fields |
|---|---|
| Clinic Patient | name, mobile (unique, indexed, used for search), age, gender, address |
| Clinic Appointment | patient, doctor, date and time, status (Scheduled, Confirmed, Completed, Cancelled, No-show), whatsapp_status |
| Report Template | name, description, body with `{{ variables }}`, status (Enabled, Disabled) |
| Referral Doctor | name, mobile (unique), age, gender, specialty, clinic or hospital, email, address, status (Active, Inactive) |
| Clinic Service | service name (unique), cost in rupees, description, status (Active, Inactive) |
| Clinic Settings (single) | WhatsApp credentials, reminder lead time, templates |

Keep the number of doctypes small. Every extra doctype adds forms, permissions and migration work.

## 6. Low-cost deployment

Goal: one small server, one `docker compose up`.

Current stack (`docker-compose.erpnext.yml`) runs about 10 containers. Planned slim stack:

| Today | Planned |
|---|---|
| 2 Redis (cache, queue) | 1 Redis |
| `queue-short` plus `queue-long` | 1 worker (`short,default,long`) |
| `websocket` container | Removed (no realtime needed); remove the socketio config too |
| `scheduler` | Kept (WhatsApp reminders need it) |
| MariaDB default settings | Small buffer pool (about 128-256 MB), low connection limit |
| gunicorn defaults | 1 worker, 2 threads |
| Image based on `frappe/erpnext` | Smaller base with Frappe only, if one is available. Otherwise keep the base and never install ERPNext on the site |

Also:
- Add swap on the server (a cheap safety net against out-of-memory kills).
- Put HTTPS in front (Caddy or the host's nginx). Do not expose MariaDB or Redis ports.
- Daily database backup (`bench backup`) copied off the server.

Target: **a 2 GB RAM VPS**. This is an estimate. Step one of Phase 1 is to measure real idle and busy memory, then adjust. Nothing here is a promise until measured.

## 7. Phases

Adapted from the proposal's 7 phases, with the ERPNext-specific steps replaced.

| Phase | Work | Done when |
|---|---|---|
| 0 | Confirm open questions (section 10) and measure the current stack's RAM as a baseline | Answers recorded here |
| 1 | Slim the compose stack, tune MariaDB/gunicorn, measure RAM | Site runs on the target server size |
| 2 | Create `clinic_management` app and the 3 roles, plus test users | Each role logs in and sees only its allowed menus |
| 3 | Patient and Appointment doctypes, mobile search, Reception workflow | Reception can register a patient and book an appointment |
| 4 | Report Template and Clinic Report doctypes, report writing and print formats | Owner manages templates; Doctor writes and prints reports; Reception cannot see them |
| 5 | Analytics: number cards, charts and a dashboard built from Patient and Appointment data, plus the Service and Cost price list and the Referral Doctor list | Owner and Doctor see centre-wide numbers; Reception follows the Q9 answer |
| 6 | WhatsApp confirmation and reminders (scheduled background job) | Message sent on booking and before the appointment; failures logged |
| 7 | Testing, backups, handover notes | Checklist in section 9 passes |

Delivery rule: one phase per pull request, so each step can be reviewed separately.

A front-end-only preview built with frappe-ui (`project_files/clinic_preview`) shows the planned screens and the three roles on sample data. It is for review only and is not part of the delivered system.

## 8. Repo cleanup

These files exist for the earlier imaging/payment idea and have no role in this plan. **Nothing has been deleted yet.** Deleting is a separate step that needs your OK (git history keeps everything).

| Item | Proposed action |
|---|---|
| `apps/imaging_diagnostics/` | Delete once `clinic_management` replaces it |
| `docs/imaging-diagnostics-india.md` | Delete |
| `Important.Setup/diagnostic_erp_notes.txt` | Delete |
| `Dockerfile.imaging`, `docker-compose.erpnext.yml`, `.dockerignore` | Keep, but rewrite in Phase 1/2: slim the stack and install `clinic_management` instead of the current app. Rename the files at the same time (for example `Dockerfile`, `docker-compose.yml`) |
| `README.myerp.md` | Rewrite for the clinic app in Phase 2 |
| Leftover ERPNext files in `project_files/` (`README.md`, `app.py`, `app.html`, `desk.*`, `starlink_page`, `scripts`) | Not used by the Docker image. Delete after a quick check that nothing references them |

## 9. Handover checklist

- Each role verified against the permission table in section 4
- WhatsApp message delivered on a real number; template approved by Meta
- Backup and restore tested once
- Memory use measured on the target server and written down
- Admin password and DB root password changed from defaults (`admin`)

## 10. Open questions

1. **Cleanup:** may I delete the files listed in section 8 (in a separate commit), or do you want to keep any of them?
2. **No ERPNext:** is the client fine with the section 2 deviation (no ERPNext, no Healthcare module, no accounting)?
3. **Doctor and medical notes:** the proposal says Reception cannot edit medical notes and Doctor cannot edit patients, but never says who writes the notes. This plan assumes the Doctor does.
4. **WhatsApp provider:** Meta WhatsApp Cloud API directly, or a third-party provider? Business-initiated messages need pre-approved templates, and Meta charges for some message types. Check current pricing before committing.
5. **Scale:** about how many users, patients and appointments per day? This sets the real server size.
6. **Hosting:** which provider and region? Is the data required to stay in India?
7. **Medical data:** retention period, consent capture and who may export data. Patient data is sensitive, so this should be decided before go-live.
8. **Finance:** the original proposal had manual income entry. You asked for centre-wide analytics instead of finance analytics, so there is no income or expense tracking. The only money-related feature is the Service and Cost price list. Tell me if income tracking, or billing that uses these prices, should come back.
9. **Analytics access:** which metrics should Reception see, if any? And does the Doctor see only their own numbers or the whole centre's?
10. **Accounting and Management access:** only the Owner can see or change Service and Cost and Referral Doctor in this plan. Should Reception see the prices (for example to quote a patient), or pick a referral doctor when registering a patient, without being able to edit them?
11. **Referral doctor fields:** the request listed "name, address, merging, age, etc". I read "merging" as mobile. Please confirm, and say if you also want commission or a referral count.
