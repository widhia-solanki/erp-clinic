# MyERP

> **Plan:** see [`docs/PLAN.md`](docs/PLAN.md). The active direction is a low-cost clinic management system on plain Frappe (no ERPNext), based on the 18 Oct 2026 feature proposal.

## Frontend

The Vue frontend lives in `project_files/clinic_preview`. It uses Frappe UI and connects to an authenticated Frappe backend. The Docker image builds it and serves it at `/clinic`.

This repository contains:

- `project_files/apps/clinic_management`: the clinic backend (Frappe app, no ERPNext). See [`docs/BACKEND.md`](docs/BACKEND.md) for the data model, API and Windows steps.
- `project_files/apps/imaging_diagnostics`: the earlier imaging app, no longer built or installed.

ERPNext source and modules have been removed from this repository. The site runs on the Frappe framework with only the `clinic_management` app installed (Frappe core still provides users, roles, permissions, and the desk UI).

To run it, use the Docker Compose stack below (MariaDB, Redis, workers, scheduler, and a Frappe site).

## Run Locally With Docker

From the repository root, copy `.env.example` to `.env` and set unique values for `ADMIN_PASSWORD` and `DB_ROOT_PASSWORD`. Then start the stack:

```sh
cp .env.example .env
# Edit .env and set both passwords before running the next command.
docker compose up -d
```

Open:

```text
http://localhost:8080
```

Sign in as `Administrator` with the `ADMIN_PASSWORD` you set in `.env`. The frontend port binds to localhost by default.

The first `up` builds a small image (`Dockerfile`) that adds the app to the Frappe base image, then creates a site with only `clinic_management` installed.

If you previously ran the old ERPNext stack, its site is stored in the `sites` volume and will be reused as-is. Reset it once with `docker compose down -v` before starting.

The default site name is `clinic.localhost`. To change ports or passwords, create a `.env` file in the repository root:

```sh
HTTP_PORT=8080
SITE_NAME=clinic.localhost
ADMIN_PASSWORD=change-me
DB_ROOT_PASSWORD=change-me-too
FRAPPE_IMAGE_VERSION=v15.102.0
```

Then restart:

```sh
docker compose up -d
```

To see startup progress:

```sh
docker compose logs -f create-site frontend backend
```

To stop the stack while keeping data:

```sh
docker compose down
```

To delete the local database and site volumes:

```sh
docker compose down -v
```
