# Set up MyERP Clinic locally

Install [Git](https://git-scm.com/downloads) and [Docker with Compose v2](https://docs.docker.com/compose/install/). Start Docker and use Linux containers. On Windows, use Docker Desktop with WSL 2. Docker builds the Vue frontend and runs Frappe, MariaDB, Redis, the background worker and nginx.

## Copy this setup prompt

Paste this into a coding assistant with terminal access on the computer where you want to run the clinic.

```text
Set up https://github.com/widhia-solanki/erp-clinic.git locally using Docker Compose.
Reuse the checkout if present, otherwise clone it. Follow docs/SETUP.md.
Check Docker is running and Compose v2 is available. Preserve local edits, existing
credentials and database volumes. For a new installation, create .env from
.env.example with two distinct, randomly generated passwords. Keep them local
and out of chat, logs and Git. If port 8080 is busy, choose a free localhost port
and set HTTP_PORT in .env. Validate with docker compose config -q, then run
docker compose up -d --build. Wait for create-site to exit successfully and
check the running services. Verify /api/method/ping returns pong and /clinic
opens the sign-in page or clinic. Diagnose failures using the service logs.
Report the working local URL, the Administrator username, where to find the
password and any checks that failed. Do not delete volumes or publish the app.
```

## Manual setup

### 1. Get the code

Skip the clone if you already have the repository. Run the remaining commands from its root.

```sh
git clone https://github.com/widhia-solanki/erp-clinic.git
cd erp-clinic
docker info
docker compose version
```

### 2. Configure a fresh installation

In Bash, macOS Terminal or WSL with Python 3, paste this block to generate two independent passwords. It stops if `.env` already exists.

```sh
python3 - <<'PY'
import os
import secrets
from pathlib import Path

os.umask(0o077)
settings = Path(".env.example").read_text()
for key in ("ADMIN_PASSWORD", "DB_ROOT_PASSWORD"):
    settings = settings.replace(key + "=\n", key + "=" + secrets.token_hex(24) + "\n")
with open(".env", "x") as output:
    output.write(settings)
PY
```

Alternatively, copy [`.env.example`](../.env.example) to `.env` in your editor and fill in `ADMIN_PASSWORD` and `DB_ROOT_PASSWORD` with different strong passwords. Keep the file private.

For an existing installation, reuse its original `.env`. Changing these values after setup does not reset the passwords stored in the site or database.

### 3. Start the app

```sh
docker compose config -q
docker compose up -d --build
docker compose ps -a
```

The first build downloads the base images and Chromium for PDF generation. The `configurator` and `create-site` jobs should exit with code 0. The `db`, `redis`, `backend`, `worker` and `frontend` services should stay running.

### 4. Verify and sign in

Open [the API health check](http://localhost:8080/api/method/ping) and look for `{"message":"pong"}`. Then open [the clinic](http://localhost:8080/clinic) and sign in as `Administrator` with the `ADMIN_PASSWORD` from your local `.env`.

If port 8080 is busy, set `HTTP_PORT=8090` in `.env`, run `docker compose up -d` and use port 8090 in both links.

## Troubleshooting and restart

If startup stalls, run `docker compose logs --tail=100 configurator create-site backend frontend`. For the default site, verify that `docker compose exec backend bench --site clinic.localhost list-apps` lists both `frappe` and `clinic_management`.

Use `docker compose stop` to stop the services and `docker compose start` to resume them. After code changes, rebuild with `docker compose up -d --build`. Keep the named volumes to preserve the database, uploaded files and signed reports.

See the [backend guide](BACKEND.md) for demo accounts and the [report builder guide](REPORT-BUILDER.md) for PDF and signing tests.
