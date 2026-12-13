"""Centre-wide analytics (docs/PLAN.md section 3.1), built only from Patient and Appointment data.

Call as /api/method/clinic_management.analytics.summary?from_date=2026-10-01&to_date=2026-10-31.
Every number comes from a GROUP BY on indexed date columns, so it stays cheap on a small server.
"""

import frappe
from frappe import _
from frappe.utils import add_days, date_diff, getdate, today

from clinic_management.utils import ANALYTICS_ROLES

MAX_DAYS = 366
STATUSES = ("Scheduled", "Confirmed", "Completed", "Cancelled", "No-show")
WEEKDAYS = ("Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday")  # MariaDB DAYOFWEEK
AGE_BANDS = ((0, 12, "0-12"), (13, 17, "13-17"), (18, 30, "18-30"), (31, 45, "31-45"), (46, 60, "46-60"), (61, 200, "61+"))


def pct(part, whole):
	return round(part * 100 / whole, 1) if whole else None


@frappe.whitelist(methods=["GET"])
def summary(from_date: str | None = None, to_date: str | None = None):
	frappe.only_for(ANALYTICS_ROLES)

	to_date = getdate(to_date or today())
	from_date = getdate(from_date or add_days(to_date, -29))
	if from_date > to_date:
		frappe.throw(_("The From date is after the To date."))
	if date_diff(to_date, from_date) >= MAX_DAYS:
		frappe.throw(_("Choose a range of at most {0} days.").format(MAX_DAYS))
	rng = {"from": from_date, "to": to_date}

	by_status = dict.fromkeys(STATUSES, 0)
	for status, n in frappe.db.sql(
		"""select status, count(*) from `tabClinic Appointment`
		where appointment_date between %(from)s and %(to)s group by status""",
		rng,
	):
		by_status[status] = n
	total = sum(by_status.values())

	daily = {}
	d = from_date
	while d <= to_date:
		daily[d] = {"date": str(d), "appointments": 0, "completed": 0, "no_show": 0, "cancelled": 0, "registrations": 0, "visited": 0}
		d = add_days(d, 1)
	for day, status, n in frappe.db.sql(
		"""select appointment_date, status, count(*) from `tabClinic Appointment`
		where appointment_date between %(from)s and %(to)s group by appointment_date, status""",
		rng,
	):
		row = daily[getdate(day)]
		row["appointments"] += n
		key = {"Completed": "completed", "No-show": "no_show", "Cancelled": "cancelled"}.get(status)
		if key:
			row[key] += n
	for day, n in frappe.db.sql(
		"""select date(creation), count(*) from `tabClinic Patient`
		where creation >= %(from)s and creation < %(to_next)s group by date(creation)""",
		{**rng, "to_next": add_days(to_date, 1)},
	):
		daily[getdate(day)]["registrations"] = n

	# Patients visited per day = distinct patients with a completed appointment that day.
	for day, n in frappe.db.sql(
		"""select appointment_date, count(distinct patient) from `tabClinic Appointment`
		where status = 'Completed' and appointment_date between %(from)s and %(to)s
		group by appointment_date""",
		rng,
	):
		daily[getdate(day)]["visited"] = n

	doctors = [
		{
			"doctor": doctor,
			"doctor_name": name,
			"appointments": n,
			"completed": int(done or 0),
			"no_show": int(no_show or 0),
			"unique_patients": unique,
			"completion_rate": pct(int(done or 0), n - int(cancelled or 0)),
		}
		for doctor, name, n, done, no_show, cancelled, unique in frappe.db.sql(
			"""select doctor, max(doctor_name), count(*),
				sum(status = 'Completed'), sum(status = 'No-show'), sum(status = 'Cancelled'),
				count(distinct case when status = 'Completed' then patient end)
			from `tabClinic Appointment`
			where appointment_date between %(from)s and %(to)s
			group by doctor order by count(*) desc""",
			rng,
		)
	]

	busiest_days = [
		{"weekday": WEEKDAYS[dow - 1], "appointments": n}
		for dow, n in frappe.db.sql(
			"""select dayofweek(appointment_date), count(*) from `tabClinic Appointment`
			where appointment_date between %(from)s and %(to)s and status != 'Cancelled'
			group by dayofweek(appointment_date) order by count(*) desc""",
			rng,
		)
	]
	busiest_hours = [
		{"hour": f"{int(h):02d}:00", "appointments": n}
		for h, n in frappe.db.sql(
			"""select hour(appointment_time), count(*) from `tabClinic Appointment`
			where appointment_date between %(from)s and %(to)s and status != 'Cancelled'
			group by hour(appointment_time) order by count(*) desc""",
			rng,
		)
	]

	# Patients seen = patients with a completed appointment in the range.
	seen = frappe.db.sql_list(
		"""select distinct patient from `tabClinic Appointment`
		where status = 'Completed' and appointment_date between %(from)s and %(to)s""",
		rng,
	)
	returning = 0
	gender_mix, age_mix = {}, {label: 0 for _lo, _hi, label in AGE_BANDS}
	if seen:
		returning = frappe.db.sql(
			"""select count(distinct patient) from `tabClinic Appointment`
			where status = 'Completed' and appointment_date < %(from)s and patient in %(seen)s""",
			{**rng, "seen": seen},
		)[0][0]
		for gender, age in frappe.db.sql(
			"select gender, age from `tabClinic Patient` where name in %(seen)s", {"seen": seen}
		):
			gender_mix[gender or "Not set"] = gender_mix.get(gender or "Not set", 0) + 1
			for lo, hi, label in AGE_BANDS:
				if lo <= (age or 0) <= hi:
					age_mix[label] += 1
					break

	month_start = getdate(today()).replace(day=1)
	return {
		"from_date": str(from_date),
		"to_date": str(to_date),
		"patients": {
			"total": frappe.db.count("Clinic Patient"),
			"registered_today": frappe.db.count("Clinic Patient", {"creation": (">=", getdate(today()))}),
			"registered_this_month": frappe.db.count("Clinic Patient", {"creation": (">=", month_start)}),
			"registered_in_range": sum(r["registrations"] for r in daily.values()),
			"seen_in_range": len(seen),
			"new_in_range": len(seen) - returning,
			"returning_in_range": returning,
		},
		"appointments": {
			"total": total,
			"by_status": by_status,
			# Rates are out of all appointments in the range.
			"no_show_rate": pct(by_status["No-show"], total),
			"cancellation_rate": pct(by_status["Cancelled"], total),
			"completion_rate": pct(by_status["Completed"], total - by_status["Cancelled"]),
		},
		"daily": list(daily.values()),
		"doctors": doctors,
		"busiest_days": busiest_days,
		"busiest_hours": busiest_hours,
		"gender_mix": gender_mix,
		"age_mix": age_mix,
		"revenue": revenue_summary(rng, from_date, to_date),
		"records": record_summary(from_date, to_date),
		"generated_at": str(frappe.utils.now_datetime()),
	}


def record_summary(from_date, to_date):
	"""Inventory of every installed clinic DocType, with Frappe read permissions.

	Transaction activity uses its business date; master records use creation.
	Child rows inherit access from their parent patient. Settings is a singleton.
	"""
	result = []
	for doctype, date_field in (
		("Clinic Patient", "creation"), ("Clinic Appointment", "appointment_date"),
		("Clinic Report", "report_date"), ("Doctor", "creation"),
		("Clinic Service", "creation"), ("Referral Doctor", "creation"),
		("Report Template", "creation"),
	):
		if not frappe.has_permission(doctype, "read"):
			continue
		def count(filters=None):
			return frappe.get_list(doctype, filters=filters or {}, fields=["count(name) as total"])[0].total
		filters = {date_field: ["between", [str(from_date), str(to_date)]]}
		if date_field == "creation":
			filters = [[doctype, "creation", ">=", from_date], [doctype, "creation", "<", add_days(to_date, 1)]]
		result.append({"doctype": doctype, "total": count(), "in_range": count(filters), "date_field": date_field})
	if frappe.has_permission("Clinic Patient", "read"):
		parents = frappe.get_list("Clinic Patient", pluck="name", limit_page_length=0)
		in_range = frappe.get_list("Clinic Patient", filters=[["creation", ">=", from_date], ["creation", "<", add_days(to_date, 1)]], pluck="name", limit_page_length=0)
		def children(names):
			return frappe.db.count("Clinic Patient Service", {"parent": ["in", names], "parenttype": "Clinic Patient", "parentfield": "services"}) if names else 0
		result.append({"doctype": "Clinic Patient Service", "total": children(parents), "in_range": children(in_range), "date_field": "patient registration"})
	if frappe.has_permission("Clinic Settings", "read"):
		result.append({"doctype": "Clinic Settings", "total": 1, "in_range": None, "date_field": "singleton"})
	return result


def revenue_summary(rng, from_date, to_date):
	"""Money billed to patients (services + GST + referral fee, as on the patient bill).

	A bill is dated by the day the patient record was created, because that is when the
	services are chosen. Owner only; the Doctor role sees visits but not money.
	"""
	if not frappe.has_permission("Clinic Service", "write"):
		return None

	by_day = {}
	d = from_date
	while d <= to_date:
		by_day[d] = {"date": str(d), "billed": 0.0, "collected": 0.0}
		d = add_days(d, 1)
	totals = {"billed": 0.0, "collected": 0.0, "pending": 0.0, "gst": 0.0, "referral_fees": 0.0, "bills": 0}
	by_mode = {}

	for day, status, mode, fee_pct, subtotal, gst in frappe.db.sql(
		"""select date(p.creation), p.payment_status, p.payment_mode, coalesce(r.referral_percent, 0),
			sum(ps.cost), sum(ps.cost * coalesce(s.gst_percent, 0) / 100)
		from `tabClinic Patient` p
		join `tabClinic Patient Service` ps on ps.parent = p.name and ps.parenttype = 'Clinic Patient'
		left join `tabClinic Service` s on s.name = ps.service
		left join `tabReferral Doctor` r on r.name = p.referred_by
		where p.creation >= %(from)s and p.creation < %(to_next)s
		group by p.name, p.creation, p.payment_status, p.payment_mode, r.referral_percent""",
		{**rng, "to_next": add_days(to_date, 1)},
	):
		subtotal, gst = float(subtotal or 0), float(gst or 0)
		fee = subtotal * float(fee_pct) / 100
		total = subtotal + gst + fee
		totals["bills"] += 1
		totals["billed"] += total
		totals["gst"] += gst
		totals["referral_fees"] += fee
		by_day[getdate(day)]["billed"] += total
		if status == "Paid":
			totals["collected"] += total
			by_day[getdate(day)]["collected"] += total
			by_mode[mode or "Not set"] = by_mode.get(mode or "Not set", 0) + total
		else:
			totals["pending"] += total

	by_service = [
		{"service": name or service, "patients": n, "amount": round(float(amount or 0), 2)}
		for service, name, n, amount in frappe.db.sql(
			"""select ps.service, max(s.service_name), count(*), sum(ps.cost)
			from `tabClinic Patient` p
			join `tabClinic Patient Service` ps on ps.parent = p.name and ps.parenttype = 'Clinic Patient'
			left join `tabClinic Service` s on s.name = ps.service
			where p.creation >= %(from)s and p.creation < %(to_next)s
			group by ps.service order by sum(ps.cost) desc limit 10""",
			{**rng, "to_next": add_days(to_date, 1)},
		)
	]

	r2 = lambda v: round(v, 2)  # noqa: E731
	return {
		**{k: (v if k == "bills" else r2(v)) for k, v in totals.items()},
		"by_day": [{**row, "billed": r2(row["billed"]), "collected": r2(row["collected"])} for row in by_day.values()],
		"by_mode": {k: r2(v) for k, v in by_mode.items()},
		"by_service": by_service,
	}
