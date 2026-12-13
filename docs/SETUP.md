# MyERP

## Frontend

The Vue frontend lives in `frontend`. It uses Frappe UI and connects to an authenticated Frappe backend. The Docker image builds it and serves it at `/clinic`.

The [clinic backend](BACKEND.md) lives in `apps/clinic_management`.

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

The default site name is `clinic.localhost`. To change ports or passwords, create a `.env` file in the repository root:

```sh
HTTP_PORT=8080
SITE_NAME=clinic.localhost
ADMIN_PASSWORD=change-me
DB_ROOT_PASSWORD=change-me-too
FRAPPE_IMAGE_VERSION=v15.124.0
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
