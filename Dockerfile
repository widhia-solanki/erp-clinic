# Frappe v15 runtime + the clinic_management app + the clinic web app served at /clinic.
# ERPNext code ships in the base image but is never installed on the site, so it adds no
# modules, doctypes or migrate time.
ARG FRAPPE_IMAGE_VERSION=v15.124.0

# Stage 1: build the Vue front end (project_files/clinic_preview).
FROM node:22-alpine AS ui
WORKDIR /ui
COPY project_files/clinic_preview/package.json project_files/clinic_preview/package-lock.json ./
RUN npm ci
COPY project_files/clinic_preview/ ./
COPY project_files/apps/clinic_management/clinic_management/public/ /apps/clinic_management/clinic_management/public/
ENV CLINIC_BASE=/assets/clinic_management/clinic/
RUN npm run build

# Stage 2: Frappe with the app and the built front end.
FROM frappe/erpnext:${FRAPPE_IMAGE_VERSION}

USER root
ARG PLAYWRIGHT_VERSION=1.58.0
ENV PLAYWRIGHT_BROWSERS_PATH=/opt/clinic-browsers
RUN /home/frappe/frappe-bench/env/bin/python -m pip install --no-cache-dir "playwright==${PLAYWRIGHT_VERSION}" \
 && /home/frappe/frappe-bench/env/bin/python -m playwright install --with-deps --only-shell chromium \
 && chmod -R a+rX /opt/clinic-browsers

USER frappe
WORKDIR /home/frappe/frappe-bench

COPY --chown=frappe:frappe project_files/apps/clinic_management apps/clinic_management
COPY --chown=frappe:frappe --from=ui /ui/dist apps/clinic_management/clinic_management/public/clinic

RUN ./env/bin/python -m pip install --no-cache-dir -e apps/clinic_management \
 && ln -sfn /home/frappe/frappe-bench/apps/clinic_management/clinic_management/public assets/clinic_management
