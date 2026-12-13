# Imaging Diagnostics

Standalone Frappe app for managing an India-wide imaging diagnostic centre network. It does not require ERPNext.

## Forms

| Form | Purpose |
|---|---|
| **Diagnostic Centre** | Branches, hubs, franchises, hospital counters, collection points, and mobile units |
| **Diagnostic Patient** | Patient registration (India-ready mobile, ABHA, Aadhaar last 4 digits) |
| **Referral Partner** | Doctors, hospitals, clinics, corporates, TPAs, and aggregators |
| **Imaging Service** | The scan catalogue: modality, rate, duration, and preparation rules |

Inside a Diagnostic Centre there are two sub-tables:

- **Centre Operating Hours**: opening hours per day.
- **Centre Modality**: the scanners at the centre, with room, daily capacity, and asset tag / serial number.

## Imaging Service (merged with Modality)

There is no separate Imaging Modality form. Each service has a **Modality** dropdown: MRI, CT, X-Ray, Ultrasound, Mammography, PET-CT, DEXA, or Other. The old modality settings now live on the service: description, default duration, and the radiologist requirement. The centre's scanner table uses the same dropdown.

## Centre fields

- **Finance codes** are plain text fields: `Legal Entity`, `Cost Centre Code`, `Consumables Store`, and `Billing Account Code`.
- **Compliance**: GSTIN, PIN code, NABL accreditation, AERB licence and expiry, and PCPNDT registration and expiry.
- Centres can point to a parent centre and a reporting hub.

## Install On A Bench

From an existing Frappe bench (Frappe v15 or later):

```sh
bench get-app /workspaces/MyERP/apps/imaging_diagnostics
bench --site your-site.localhost install-app imaging_diagnostics
bench --site your-site.localhost migrate
```

If the source is already inside `apps/`, install directly:

```sh
bench --site your-site.localhost install-app imaging_diagnostics
```

## Not included

No orders, appointments, scan studies, or radiology reports. No payment gateway. No image viewing (PACS / DICOM).
