import re

import frappe


def ensure_role(role):
    if not frappe.db.exists("Role", role):
        doc = frappe.new_doc("Role")
        doc.role_name = role
        doc.desk_access = 1
        doc.save(ignore_permissions=True)


def ensure_module():
    if not frappe.db.exists("Module Def", "Custom"):
        doc = frappe.new_doc("Module Def")
        doc.module_name = "Custom"
        doc.app_name = "frappe"
        doc.save(ignore_permissions=True)
    if not frappe.db.exists("Module Def", "Human Resources"):
        doc = frappe.new_doc("Module Def")
        doc.module_name = "Human Resources"
        doc.app_name = "frappe"
        doc.save(ignore_permissions=True)


def field(fieldtype, fieldname, label=None, **kwargs):
    row = {
        "fieldtype": fieldtype,
        "fieldname": fieldname,
        "label": label or fieldname.replace("_", " ").title(),
    }
    row.update(kwargs)
    return row


def upsert_patient_doctype():
    ensure_module()
    for role in ("Branch Manager", "Radiologist", "Receptionist"):
        ensure_role(role)
    for designation in ("Doctor", "Radiologist"):
        if not frappe.db.exists("Designation", designation):
            designation_doc = frappe.new_doc("Designation")
            designation_doc.designation_name = designation
            designation_doc.save(ignore_permissions=True)

    if frappe.db.exists("DocType", "Patient"):
        doc = frappe.get_doc("DocType", "Patient")
    else:
        doc = frappe.new_doc("DocType")
        doc.name = "Patient"

    doc.update(
        {
            "module": "Custom",
            "custom": 1,
            "is_submittable": 0,
            "track_changes": 1,
            "allow_rename": 0,
            "autoname": "format:PAT-{YYYY}-{#####}",
            "title_field": "patient_name",
            "search_fields": "patient_name, mobile",
            "sort_field": "creation",
            "sort_order": "DESC",
            "istable": 0,
            "editable_grid": 1,
        }
    )

    doc.fields = []
    fields = [
        field("Section Break", "primary_patient_information_section", "Primary Patient Information"),
        field("Data", "patient_name", "Patient Name", reqd=1, in_list_view=1, in_standard_filter=1),
        field("Int", "age", "Age", reqd=1),
        field("Select", "sex", "Sex", options="Male\nFemale\nOther", reqd=1),
        field("Column Break", "primary_patient_information_column"),
        field("Data", "mobile", "Mobile", options="Phone", reqd=1, in_list_view=1, in_standard_filter=1),
        field(
            "Link",
            "assigned_doctor",
            "Assign Doctor",
            options="Employee",
            reqd=1,
            description="Internal radiologist/doctor handling the patient.",
        ),
        field(
            "Link",
            "referred_by_doctor",
            "Referred By Doctor",
            options="Referral Doctor",
            description="External doctor or clinic referring the patient.",
        ),
        field("Section Break", "scan_information_section", "Scan Information"),
        field(
            "Link",
            "selected_scan",
            "Scan",
            options="Scan Pricing",
            reqd=1,
            in_list_view=0,
            in_standard_filter=1,
            description="Select which scan/test the patient is coming for.",
        ),
        field("Data", "selected_scan_name", "Scan", read_only=1, in_list_view=1, columns=2, width="120px"),
        field("Date", "scan_date", "Date", default="Today", in_list_view=1, in_standard_filter=1, columns=1, width="90px"),
        field("Currency", "scan_price", "Price", read_only=1, in_list_view=1, columns=1, width="90px"),
        field("Data", "scan_modality", "Scan Modality", read_only=1),
        field("Percent", "scan_referral_percentage", "Referral Percentage", read_only=1),
        field("Section Break", "branch_information_section", "Branch Information"),
        field("Link", "home_branch", "Home Branch", options="Branch", reqd=1, in_list_view=0, in_standard_filter=1),
        field("Link", "visit_branch", "Visit Branch", options="Branch"),
        field("Section Break", "additional_patient_information_section", "Additional Patient Information"),
        field("Data", "abha_number", "ABHA Number", in_standard_filter=1),
        field("Date", "date_of_birth", "Date of Birth"),
        field("Select", "blood_group", "Blood Group", options="A+\nA-\nB+\nB-\nAB+\nAB-\nO+\nO-"),
        field("Data", "email", "Email", options="Email"),
        field("Section Break", "address_information_section", "Address Information"),
        field("Data", "address_line_1", "Address Line 1"),
        field("Data", "address_line_2", "Address Line 2"),
        field("Data", "city", "City", in_standard_filter=1),
        field("Data", "state", "State"),
        field("Data", "pincode", "Pincode"),
        field("Section Break", "emergency_contact_section", "Emergency Contact"),
        field("Data", "emergency_contact_name", "Emergency Contact Name"),
        field("Data", "emergency_contact_number", "Emergency Contact Number", options="Phone"),
        field("Data", "emergency_relationship", "Relationship"),
        field("Section Break", "medical_information_section", "Medical Information"),
        field("Small Text", "allergies", "Allergies"),
        field("Small Text", "medical_history", "Medical History"),
        field("Small Text", "notes", "Notes"),
        field("Section Break", "system_information_section", "System Information"),
        field("Select", "status", "Status", options="Waiting\nReported\nOn-Hold", default="Waiting", in_list_view=1, in_standard_filter=1),
        field("Datetime", "registration_date", "Registration Date", default="Now"),
        field("Date", "last_visit_date", "Last Visit Date"),
    ]
    for row in fields:
        doc.append("fields", row)

    doc.permissions = []
    for role, delete in (
        ("System Manager", 1),
    ):
        doc.append(
            "permissions",
            {
                "role": role,
                "read": 1,
                "write": 1,
                "create": 1,
                "delete": delete,
                "print": 1,
                "email": 1,
                "report": 1,
                "export": 1,
                "share": 1,
            },
        )

    doc.states = []
    for state, color in (("Waiting", "Yellow"), ("Reported", "Green"), ("On-Hold", "Red")):
        doc.append("states", {"title": state, "color": color})

    doc.links = []

    doc.save(ignore_permissions=True, ignore_version=True)

    columns = {row[0] for row in frappe.db.sql("show columns from `tabPatient`")}
    if "branch" in columns and "home_branch" in columns:
        frappe.db.sql(
            """
            update `tabPatient`
            set home_branch = coalesce(nullif(home_branch, ''), branch)
            where branch is not null and branch != ''
            """
        )
    columns = {row[0] for row in frappe.db.sql("show columns from `tabPatient`")}
    updates = []
    if "registration_date" in columns:
        updates.append("registration_date = coalesce(registration_date, creation)")
    if "scan_date" in columns:
        updates.append("scan_date = coalesce(scan_date, date(creation))")
    if "status" in columns:
        updates.append("status = case when status in ('Reported', 'On-Hold', 'Waiting') then status else 'Waiting' end")
    if updates:
        frappe.db.sql(f"update `tabPatient` set {', '.join(updates)}")


def upsert_referral_doctor_doctype():
    ensure_module()
    if not frappe.db.exists("DocType", "Referral Doctor Modality"):
        modality_doc = frappe.new_doc("DocType")
        modality_doc.name = "Referral Doctor Modality"
    else:
        modality_doc = frappe.get_doc("DocType", "Referral Doctor Modality")

    modality_doc.update(
        {
            "module": "Human Resources",
            "custom": 1,
            "istable": 1,
            "editable_grid": 1,
        }
    )
    modality_doc.fields = []
    modality_doc.append(
        "fields",
        field(
            "Select",
            "modality",
            "Modality",
            options="Ultrasound\nX-Ray\nCT\nMRI\nPathology\nOther",
            reqd=1,
            in_list_view=1,
        ),
    )
    modality_doc.save(ignore_permissions=True, ignore_version=True)

    if frappe.db.exists("DocType", "Referral Doctor"):
        doc = frappe.get_doc("DocType", "Referral Doctor")
    else:
        doc = frappe.new_doc("DocType")
        doc.name = "Referral Doctor"

    doc.update(
        {
            "module": "Human Resources",
            "custom": 1,
            "track_changes": 1,
            "allow_rename": 0,
            "autoname": "format:REF-DOC-{YYYY}-{#####}",
            "title_field": "doctor_name",
            "search_fields": "doctor_name, organization_clinic_name, mobile_number, city",
            "sort_field": "creation",
            "sort_order": "DESC",
            "istable": 0,
            "editable_grid": 1,
        }
    )

    doc.fields = []
    for row in [
        field("Section Break", "doctor_information_section", "Doctor Information"),
        field("Data", "doctor_name", "Doctor Name", reqd=1, in_list_view=1, in_standard_filter=1),
        field("Data", "organization_clinic_name", "Organization/Clinic Name", in_list_view=1),
        field("Data", "mobile_number", "Mobile Number", options="Phone", in_list_view=1),
        field("Data", "email", "Email", options="Email"),
        field("Column Break", "doctor_information_column"),
        field("Int", "age", "Age"),
        field("Select", "sex", "Sex", options="Male\nFemale\nOther"),
        field("Select", "status", "Status", options="Active\nInactive", default="Active", in_list_view=1, in_standard_filter=1),
        field("Section Break", "address_section", "Address"),
        field("Small Text", "address", "Address"),
        field("Data", "city", "City", in_list_view=1, in_standard_filter=1),
        field("Data", "state", "State"),
        field("Section Break", "referral_settings_section", "Referral & Commission"),
        field("Table", "referral_modalities", "Referral Modalities", options="Referral Doctor Modality"),
        field("Percent", "referral_percentage", "Referral Percentage (%)"),
    ]:
        doc.append("fields", row)

    doc.permissions = []
    for role, delete in (
        ("System Manager", 1),
        ("Branch Manager", 1),
        ("Receptionist", 1),
        ("Radiologist", 0),
    ):
        doc.append(
            "permissions",
            {
                "role": role,
                "read": 1,
                "write": 1,
                "create": 1,
                "delete": delete,
                "print": 1,
                "email": 1,
                "report": 1,
                "export": 1,
                "share": 1,
            },
        )

    doc.states = []
    for state, color in (("Active", "Green"), ("Inactive", "Gray")):
        doc.append("states", {"title": state, "color": color})

    doc.save(ignore_permissions=True, ignore_version=True)

    columns = {row[0] for row in frappe.db.sql("show columns from `tabReferral Doctor`")}
    updates = []
    if "clinic_name" in columns and "organization_clinic_name" in columns:
        updates.append("organization_clinic_name = coalesce(nullif(organization_clinic_name, ''), clinic_name)")
    if "mobile" in columns and "mobile_number" in columns:
        updates.append("mobile_number = coalesce(nullif(mobile_number, ''), mobile)")
    if "commission_percentage" in columns and "referral_percentage" in columns:
        updates.append("referral_percentage = coalesce(referral_percentage, commission_percentage)")
    if "status" in columns:
        updates.append("status = coalesce(nullif(status, ''), 'Active')")
    if updates:
        frappe.db.sql(f"update `tabReferral Doctor` set {', '.join(updates)}")


def upsert_server_script(name, doctype, script):
    if frappe.db.exists("Server Script", name):
        doc = frappe.get_doc("Server Script", name)
    else:
        doc = frappe.new_doc("Server Script")
        doc.name = name
    doc.update(
        {
            "script_type": "DocType Event",
            "reference_doctype": doctype,
            "doctype_event": "Before Save",
            "enabled": 1,
            "script": script.strip(),
        }
    )
    doc.save(ignore_permissions=True)


def upsert_client_script(name, doctype, script):
    if frappe.db.exists("Client Script", name):
        doc = frappe.get_doc("Client Script", name)
    else:
        doc = frappe.new_doc("Client Script")
        doc.name = name
    doc.update({"dt": doctype, "enabled": 1, "script": script.strip()})
    doc.save(ignore_permissions=True)


def upsert_referral_doctors_workspace():
    if not frappe.db.exists("Workspace", "Referral Doctors"):
        workspace = frappe.new_doc("Workspace")
        workspace.name = "Referral Doctors"
        workspace.label = "Referral Doctors"
        workspace.title = "Referral Doctors"
        workspace.type = "Workspace"
        workspace.module = "Human Resources"
        workspace.public = 1
        workspace.icon = "stethoscope"
        workspace.content = "[]"
        workspace.save(ignore_permissions=True)

    if not frappe.db.exists("Workspace Sidebar", "Imaging Centre"):
        return

    sidebar = frappe.get_doc("Workspace Sidebar", "Imaging Centre")
    referral_item = None
    for row in sidebar.items:
        if row.label == "Referral Doctors":
            referral_item = row
            break

    if not referral_item:
        referral_item = sidebar.append("items", {})

    referral_item.update(
        {
            "label": "Referral Doctors",
            "link_type": "DocType",
            "icon": "users",
            "type": "Link",
            "link_to": "Referral Doctor",
            "collapsible": 1,
            "child": 1,
        }
    )
    sidebar.save(ignore_permissions=True, ignore_version=True)


PATIENT_SERVER_SCRIPT = """
if not doc.patient_name:
    frappe.throw("Patient Name is required")

if doc.age is None or doc.age < 0:
    frappe.throw("Age cannot be negative")

if not doc.mobile:
    frappe.throw("Mobile is required")

mobile_digits = "".join([char for char in (doc.mobile or "") if char.isdigit()])
if len(mobile_digits) < 10 or len(mobile_digits) > 15:
    frappe.throw("Enter a valid mobile number")

if doc.emergency_contact_number:
    emergency_digits = "".join([char for char in (doc.emergency_contact_number or "") if char.isdigit()])
    if len(emergency_digits) < 10 or len(emergency_digits) > 15:
        frappe.throw("Enter a valid emergency contact number")

if doc.email:
    email = doc.email.strip()
    if "@" not in email or "." not in email.split("@")[-1]:
        frappe.throw("Enter a valid email address")

if not doc.assigned_doctor:
    frappe.throw("Assign Doctor is required")

if not doc.home_branch:
    frappe.throw("Home Branch is required")

if not doc.selected_scan:
    frappe.throw("Which Scan is required")

if doc.selected_scan and frappe.db.exists("Scan Pricing", doc.selected_scan):
    scan_values = frappe.db.get_value(
        "Scan Pricing",
        doc.selected_scan,
        ["scan_name", "selling_price", "modality", "referral_percentage"],
    )
    if scan_values:
        doc.selected_scan_name = scan_values[0]
        doc.scan_price = scan_values[1] or 0
        doc.scan_modality = scan_values[2]
        doc.scan_referral_percentage = scan_values[3] or 0

for branch_field in ("home_branch", "visit_branch"):
    branch = doc.get(branch_field)
    if branch and frappe.db.exists("Branch", branch):
        status = frappe.db.get_value("Branch", branch, "status")
        if status and status != "Active":
            frappe.throw(f"{frappe.unscrub(branch_field)} must be an active branch")
"""


REFERRAL_DOCTOR_SERVER_SCRIPT = """
if not doc.doctor_name:
    frappe.throw("Doctor Name is required")

if doc.mobile_number:
    mobile_digits = "".join([char for char in (doc.mobile_number or "") if char.isdigit()])
    if len(mobile_digits) < 10 or len(mobile_digits) > 15:
        frappe.throw("Enter a valid mobile number")

if doc.email:
    email = doc.email.strip()
    if "@" not in email or "." not in email.split("@")[-1]:
        frappe.throw("Enter a valid email address")

if doc.age is not None and doc.age < 0:
    frappe.throw("Age cannot be negative")

if doc.referral_percentage is not None and (doc.referral_percentage < 0 or doc.referral_percentage > 100):
    frappe.throw("Referral Percentage must be between 0 and 100")
"""


REFERRAL_DOCTOR_CLIENT_SCRIPT = """
frappe.ui.form.on('Referral Doctor', {
    refresh(frm) {
        frm.dashboard.clear_headline();

        const headline = [];
        if (frm.doc.status) {
            const color = frm.doc.status === 'Active' ? 'green' : 'gray';
            headline.push(`<span class="indicator-pill ${color}">${frappe.utils.escape_html(frm.doc.status)}</span>`);
        }
        if (frm.doc.referral_percentage !== undefined && frm.doc.referral_percentage !== null) {
            headline.push(`<span class="indicator-pill blue">${frm.doc.referral_percentage}% referral</span>`);
        }
        if (frm.doc.city) {
            headline.push(`<span class="indicator-pill orange">${frappe.utils.escape_html(frm.doc.city)}</span>`);
        }
        if (headline.length) {
            frm.dashboard.set_headline(headline.join(' '));
        }

        if (!frm.is_new()) {
            frm.add_custom_button(__('Referred Patients'), () => {
                frappe.set_route('List', 'Patient', { referred_by_doctor: frm.doc.name });
            }, __('Analytics'));
        }
    }
});
"""


PATIENT_CLIENT_SCRIPT = """
frappe.ui.form.on('Patient', {
    setup(frm) {
        frm.set_query('assigned_doctor', () => ({
            filters: {
                status: 'Active',
                designation: ['in', ['Doctor', 'Radiologist']]
            }
        }));

        frm.set_query('home_branch', () => ({
            filters: { status: 'Active' }
        }));

        frm.set_query('visit_branch', () => ({
            filters: { status: 'Active' }
        }));

        frm.set_query('referred_by_doctor', () => ({
            filters: { status: 'Active' }
        }));

        frm.set_query('selected_scan', () => {
            const filters = {};
            if (frm.doc.home_branch) {
                filters.branch = frm.doc.home_branch;
            }
            return { filters };
        });
    },

    selected_scan(frm) {
        fetch_scan_pricing(frm);
    },

    home_branch(frm) {
        if (frm.doc.selected_scan) {
            fetch_scan_pricing(frm);
        }
    },

    refresh(frm) {
        frm.dashboard.clear_headline();

        const headline = [];
        if (frm.doc.selected_scan_name || frm.doc.selected_scan) {
            headline.push(`<span class="indicator-pill blue">${frappe.utils.escape_html(frm.doc.selected_scan_name || frm.doc.selected_scan)}</span>`);
        }
        if (frm.doc.scan_price !== undefined && frm.doc.scan_price !== null) {
            headline.push(`<span class="indicator-pill green">${format_currency(frm.doc.scan_price)}</span>`);
        }
        if (frm.doc.age !== undefined && frm.doc.age !== null) {
            headline.push(`<span class="indicator-pill blue">${frm.doc.age} yrs</span>`);
        }
        if (frm.doc.home_branch) {
            headline.push(`<span class="indicator-pill green">${frappe.utils.escape_html(frm.doc.home_branch)}</span>`);
        }
        if (frm.doc.status) {
            const color = frm.doc.status === 'Reported' ? 'green' : frm.doc.status === 'On-Hold' ? 'red' : 'yellow';
            headline.push(`<span class="indicator-pill ${color}">${frappe.utils.escape_html(frm.doc.status)}</span>`);
        }
        if (headline.length) {
            frm.dashboard.set_headline(headline.join(' '));
        }

        render_status_management(frm);
        render_patient_doctor_sidebar(frm);

        if (!frm.is_new()) {
            frm.add_custom_button(__('Create Invoice'), () => {
                frappe.new_doc('Sales Invoice', {
                    patient: frm.doc.name,
                    customer_name: frm.doc.patient_name
                });
            }, __('Quick Actions'));

            frm.add_custom_button(__('Schedule Scan'), () => {
                frappe.new_doc('Appointment', {
                    patient: frm.doc.name
                });
            }, __('Quick Actions'));

            frm.add_custom_button(__('View Reports'), () => {
                frappe.set_route('List', 'Imaging Study', { patient: frm.doc.name });
            }, __('Quick Actions'));
        }
    }
});

function fetch_scan_pricing(frm) {
    if (!frm.doc.selected_scan) {
        frm.set_value('selected_scan_name', '');
        frm.set_value('scan_price', 0);
        frm.set_value('scan_modality', '');
        frm.set_value('scan_referral_percentage', 0);
        return;
    }

    frappe.db.get_value('Scan Pricing', frm.doc.selected_scan, ['scan_name', 'selling_price', 'modality', 'referral_percentage'])
        .then((response) => {
            const values = response.message || {};
            frm.set_value('selected_scan_name', values.scan_name || '');
            frm.set_value('scan_price', values.selling_price || 0);
            frm.set_value('scan_modality', values.modality || '');
            frm.set_value('scan_referral_percentage', values.referral_percentage || 0);
        });
}

function render_status_management(frm) {
    const dashboard = frm.dashboard.parent || frm.dashboard.wrapper || frm.dashboard.$wrapper;
    if (!dashboard || dashboard.find('.starlink-status-management-section').length) return;

    const body = `
        <div class="starlink-status-management">
            <div class="d-flex flex-wrap gap-2">
                <button class="btn btn-xs btn-default" data-status="Waiting">${__('Waiting')}</button>
                <button class="btn btn-xs btn-default" data-status="Reported">${__('Reported')}</button>
                <button class="btn btn-xs btn-default" data-status="On-Hold">${__('On-Hold')}</button>
            </div>
        </div>
    `;
    const section = frm.dashboard.add_section(body, __('Status Management'), 'starlink-status-management-section');
    section.find('[data-status]').on('click', function () {
        frm.set_value('status', $(this).attr('data-status'));
        frm.save();
    });
}

function render_patient_doctor_sidebar(frm) {
    const sidebar = frm.page.sidebar;
    if (!sidebar || sidebar.find('.starlink-doctor-sidebar').length) return;

    sidebar.find('.sidebar-section:contains("Assign"), .sidebar-section:contains("Attachments"), .sidebar-section:contains("Tags"), .sidebar-section:contains("Share")').hide();

    const panel = $(`
        <div class="sidebar-section starlink-doctor-sidebar">
            <div class="sidebar-label">${__('Care Team')}</div>
            <div class="sidebar-action">
                <div class="text-muted small">${__('Assigned Doctor')}</div>
                <div class="strong">${frappe.utils.escape_html(frm.doc.assigned_doctor || __('Not Set'))}</div>
            </div>
            <div class="sidebar-action mt-3">
                <div class="text-muted small">${__('Referred By')}</div>
                <div class="strong">${frappe.utils.escape_html(frm.doc.referred_by_doctor || __('Not Set'))}</div>
            </div>
            <button class="btn btn-xs btn-default mt-3 starlink-edit-care-team">${__('Edit Care Team')}</button>
        </div>
    `);
    sidebar.prepend(panel);
    panel.find('.starlink-edit-care-team').on('click', () => {
        frm.scroll_to_field('assigned_doctor');
    });
}
"""


def execute():
    upsert_referral_doctor_doctype()
    upsert_patient_doctype()
    upsert_server_script("Patient Validation", "Patient", PATIENT_SERVER_SCRIPT)
    upsert_server_script("Referral Doctor Validation", "Referral Doctor", REFERRAL_DOCTOR_SERVER_SCRIPT)
    upsert_client_script("Patient Form Enhancements", "Patient", PATIENT_CLIENT_SCRIPT)
    upsert_client_script("Referral Doctor Form Enhancements", "Referral Doctor", REFERRAL_DOCTOR_CLIENT_SCRIPT)
    upsert_referral_doctors_workspace()

    frappe.clear_cache(doctype="Patient")
    frappe.clear_cache(doctype="Referral Doctor")
    frappe.clear_cache(doctype="Referral Doctor Modality")
    frappe.db.commit()

if __name__ == "__main__":
    execute()
