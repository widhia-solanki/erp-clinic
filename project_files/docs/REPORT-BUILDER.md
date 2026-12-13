# Report layouts and doctor authorization

The existing clinic sidebar, report writer and Settings page are retained. The Report Templates screen now manages a reusable clinic letterhead, and individual templates can inherit it or save their own layout.

## Use the editor

Open Management → Report Templates. Header, signature area and footer share one A4 canvas with elements on the left and properties on the right. Drag elements, resize with any edge or corner, or enter exact millimetre coordinates. Text sizes are in points. The editor includes snapping, guides, rulers, grid, layer order, locking, copy/paste, duplicate, undo/redo and zoom. Text formatting is independent for each block.

Changes to the reusable layout and existing templates save automatically. A new template needs a name and body and must be saved once before autosave starts. Import/export uses version 2 JSON configurations. Up to 30 previous saved versions can be restored. Enabled templates can be defaults for individual imaging modalities.

Increasing a region height reduces the flowing body area. There is always a separate signature area above the footer. Medical text cannot flow into either reserved area. Measurement tables use Markdown-style pipe-separated columns; use `#` for the examination title and `##` for section headings. Existing plain-text report bodies and variable aliases continue to work.

## Configure doctor accounts

In Settings → Doctor accounts, the owner creates or edits a Doctor profile and links an individual enabled login. Each login can belong to one doctor. Administrator and Guest cannot be signing identities. A System Manager can create logins through the existing User administration screen. Linking a Doctor automatically grants the Clinic Doctor role. Changing the linked account clears its signature, stamp, PIN and activation state.

The doctor logs in and opens Settings → Signature & Security:

1. Complete their name, qualifications, designation and medical registration number.
2. Upload a PNG, JPEG or WebP signature; optionally crop it and choose its stored resolution. Transparent PNG backgrounds are preserved. A professional stamp is optional.
3. Verify their account password and set a personal four-digit signing PIN.
4. Enter that PIN to activate the signature. Replacing an image or resetting the PIN deactivates signing until it is activated again.

Signing requires both this authenticated login and a fresh correct PIN. Five incorrect attempts lock PIN authorization for 15 minutes. PIN resets require the account password and are separately rate limited. PINs use randomly salted scrypt hashes and are excluded from request recording. Source signatures have no public File URL; only their own doctor can preview them. PIN and image state cannot be changed through ordinary Doctor REST updates.

## Review and authorize a report

Reports can be saved and previewed as drafts. Every unsigned PDF is marked **DRAFT — NOT AUTHORIZED**. Template samples are marked **SAMPLE — NOT VALID FOR CLINICAL USE**. Print preview displays the server-generated PDF, and its download action saves those exact bytes.

The responsible doctor chooses **Sign & Finalize Report**, reviews the saved report, acknowledges the review and enters their PIN. The server locks the report and doctor records, rejects a stale report review or a different doctor, validates the PIN and active signing profile, then generates the official PDF with the doctor's signature and frozen credentials. The signature appears on the last page by default; the template can repeat it on every page.

The signed PDF is saved privately as an immutable snapshot with a SHA-256 integrity digest, authorization time, doctor, report version and unpredictable verification ID. Future template, clinic or profile changes cannot change this PDF. This is a handwritten signature plus an authorization audit record, **not a certificate-based digital signature**.

Signed report content and authorization records cannot be edited or deleted through normal document actions. **Create amendment** preserves the original and opens a new draft version with an amendment reason. It needs a fresh PIN authorization. Drafts can explicitly refresh their letterhead from their template before review. The standard Desk PDF route also uses this renderer; the old print-format path cannot bypass authorization markings.

The Reports screen verifies an ID against the stored authorization record for users who may read that report. A QR field using `{{ verification_url }}` points to that authenticated verification screen. No public patient-data verification endpoint is introduced. Each doctor's Settings page shows their own signing and security history; owners can inspect the append-only Report Signing Event doctype.

## Rendering and deployment

`clinic_management/public/report-renderer.js` owns the shared version 2 schema, normalization, A4 geometry, typography, variable substitution, body pagination and element rendering. The build copies this file unchanged, its QR helper and its self-hosted fonts into the frontend. The editor measures the same layout at any zoom. Chromium renders selectable text and vector lines/QR codes, with embedded fonts and original-resolution images. The existing Frappe PDF library normalizes page boxes to exact ISO A4 dimensions, correcting Chromium's paper-size rounding without scaling content. The renderer rejects overflow rather than clipping clinical or authorization text. PDF rendering embeds clinic images and fonts before starting Chromium and blocks network access.

The Docker image installs pinned Playwright and its matching Chromium headless shell and Linux libraries. Rebuild the image and migrate the site when deploying:

```sh
docker compose build backend
docker compose up -d
```

The create-site service runs `bench --site <site> migrate` for an existing database. Keep the existing `sites` volume: private signatures and official PDFs are stored under `sites/<site>/private/clinic-signatures` and `private/clinic-report-pdfs`. Include these directories in encrypted backups along with the database. Keep the clinic behind HTTPS in a hosted deployment.

## Verification

```sh
cd project_files/clinic_preview
npm ci
npm test
npm run build
npx playwright install chromium
npm run test:render
```

On Windows, `BROWSER_CHANNEL=msedge` uses an installed Edge instead of downloading a browser. The renderer suite covers one-page and two-page ultrasound, long MRI/CT, large/small logos, variable regions, long findings/impression, Unicode and multiple fonts, missing patient fields, 100 measurement rows, landscape, QR/page counts and zoom-independent pagination. Outputs are local QA artifacts under `MyERP/tmp`, not application source.

Backend permission and authorization tests:

```sh
docker compose exec backend bench --site clinic.localhost run-tests --app clinic_management
```

Run `npm run test:workflow` against the local Docker app. It creates disposable **synthetic QA identities only** through the non-whitelisted `clinic_management.tests.ui_fixture` CLI helper and cleans them in a `finally` block. It verifies editor interactions, persistence, private image upload, PIN registration/activation, wrong PIN rejection, finalization, PDF downloads, amendment creation, immutable original PDFs, direct-edit protection and rejection of another doctor. `CLINIC_TEST_URL`, `CLINIC_TEST_SITE`, `CLINIC_TEST_OWNER` and `CLINIC_TEST_PASSWORD` can configure the local test target. The cleanup helper verifies QA identity prefixes before bypassing immutable-record hooks, and must never be used for clinical data.
