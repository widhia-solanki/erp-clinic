# MyERP

## About

Open-source clinic management software built with Frappe and Vue. Manage patient records, appointments, service pricing, and referrals, and create diagnostic reports with reusable templates, PDF export, and doctor authorization.

**[Copy the AI setup prompt](docs/SETUP.md#copy-this-setup-prompt)** · [Manual Docker setup](docs/SETUP.md#manual-setup)

## Clinic workspace

![Patient registry with four fictional records and the clinic navigation](docs/screenshots/clinic-patients.png)

All screenshots use fictional records.

<details>
<summary>See more of MyERP</summary>

| Appointment scheduling | Written reports |
| --- | --- |
| ![Appointment list with status filters](docs/screenshots/clinic-appointments.png) | ![Written reports with authorization status](docs/screenshots/clinic-reports.png) |
| **Report templates** | **Service and cost** |
| ![Report template and letterhead workspace](docs/screenshots/clinic-templates.png) | ![Service catalog with sample prices](docs/screenshots/clinic-services.png) |

</details>

## Features

| Area | What's included |
| --- | --- |
| Patient records | Registration, name and mobile search, referral links, visit history, and role-based access to reports. |
| Appointments | Doctor availability, configurable clinic hours and appointment slots, double-booking protection, status updates, and date filters. |
| Diagnostic reports | Reusable templates, patient and examination variables, draft previews, and printable A4 PDFs. |
| Report layout editor | Visual letterhead, signature and footer editing, millimetre positioning, reusable layouts, JSON import and export, and template version recovery. |
| Report authorization | Doctor-specific PIN authorization, private signature images, stored final PDFs with SHA-256 digests, authenticated verification, signing history, and amendments that preserve the original. |
| Services and referrals | Service pricing and GST rates, patient payment status, and a referring-doctor directory. |
| Analytics and summaries | Registration trends, owner-only revenue summaries, and printable visit and appointment summaries. |
| Clinic administration | Owner, doctor and reception roles, doctor profiles linked to individual logins, clinic settings, and a dark mode preference. |

## Repository layout

- [frontend](frontend/) contains the Vue interface, build scripts and browser tests.
- [apps/clinic_management](apps/clinic_management/) contains the Frappe app, report assets and backend tests.
- [docs](docs/) contains the setup and reporting guides and screenshots.

## Run locally

Paste this prompt into a coding assistant with terminal access.

```text
Set up https://github.com/widhia-solanki/erp-clinic.git locally.
Clone or reuse the repository and follow docs/SETUP.md. Preserve existing
data and credentials. Start Docker Compose, check the API and clinic page,
and give me the local URL and sign-in instructions without printing secrets.
```

For manual setup, follow the [Docker guide](docs/SETUP.md#manual-setup).

1. Copy `.env.example` to `.env` and set unique values for `ADMIN_PASSWORD` and `DB_ROOT_PASSWORD`.
2. Run `docker compose up -d --build` from the repository root.
3. Open [the clinic workspace](http://localhost:8080/clinic) and sign in as `Administrator` using the password you set.

See the [setup guide](docs/SETUP.md), [backend documentation](docs/BACKEND.md), and [report builder guide](docs/REPORT-BUILDER.md) for more details.

## License

[GNU General Public License, version 3](LICENSE). Third-party asset notices are included with the corresponding assets.
