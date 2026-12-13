# Imaging Diagnostic Centre Notes For India

`imaging_diagnostics` is a standalone Frappe app. It does not depend on ERPNext. Out of scope: orders, appointments, scan studies, radiology reports, online payment gateways (for example Razorpay / UPI QR), and digital image viewing (PACS, DICOM).

## Forms

### Diagnostic Centre

Use for every physical operating location.

- Centre Code, Centre Name
- Centre Type: Owned, Franchise, Hospital Counter, Collection Point, Mobile Van, Reporting Hub, Regional Office
- Centre Level: National HQ, Regional Hub, City Hub, Branch, Collection Point, Mobile Unit
- Ownership Model
- Parent Centre, Reporting Hub
- Legal Entity, Cost Centre Code, Consumables Store, Billing Account Code, GSTIN
- State, District, City, PIN Code, Full Address, Geo Latitude, Geo Longitude
- Centre Manager, Regional Operations Manager, Contact Number, Email
- Operating Hours (sub-table)
- Modalities / scanners (sub-table: modality, scanner name, asset tag, room, daily capacity, outsourced to centre)
- NABL Accreditation Number
- AERB Licence Number and Expiry
- PCPNDT Registration Number and Expiry
- Active

### Diagnostic Patient

- Patient ID, Full Name, Sex, Date of Birth, Age
- Mobile, Email
- ABHA Number, Aadhaar Last 4 Digits
- Address, City, State, PIN Code
- Emergency Contact
- Consent Captured

### Referral Partner

- Partner Name
- Partner Type: Doctor, Hospital, Clinic, Corporate, TPA, Aggregator, Walk-in Campaign
- Registration Number, Specialty
- Mobile, Email, City, State
- PAN, GSTIN
- Commission Policy
- Active

### Imaging Service

The scan catalogue. It also holds what used to be the separate Imaging Modality form.

- Service Code, Service Name
- Modality: MRI, CT, X-Ray, Ultrasound, Mammography, PET-CT, DEXA, Other
- Description
- SAC / Billing Code
- Body Region
- Default Duration Minutes
- Standard Rate
- Requires Radiologist, Requires Contrast, Requires Fasting, Requires Consent
- Active

## India-Specific Controls

- Store GSTIN per centre where applicable. GST filing, e-invoice, and e-way bill are out of scope.
- Track AERB licence number and expiry for ionising radiation equipment and centres.
- Track NABL accreditation at centre level when relevant.
- Avoid storing full Aadhaar unless there is a lawful basis. Prefer last four digits or a verified external reference.
- Support ABHA as an optional identifier, not the primary key.
