import frappe


ACCOUNT_ROLES = ("Accounts Manager", "Branch Manager", "Receptionist", "HR Manager", "System Manager")


def ensure_module():
    if not frappe.db.exists("Module Def", "Accounts"):
        doc = frappe.new_doc("Module Def")
        doc.module_name = "Accounts"
        doc.app_name = "erpnext"
        doc.save(ignore_permissions=True)


def ensure_roles():
    for role in ACCOUNT_ROLES:
        if not frappe.db.exists("Role", role):
            doc = frappe.new_doc("Role")
            doc.role_name = role
            doc.desk_access = 1
            doc.save(ignore_permissions=True)


def field(fieldtype, fieldname, label=None, **kwargs):
    row = {
        "fieldtype": fieldtype,
        "fieldname": fieldname,
        "label": label or fieldname.replace("_", " ").title(),
    }
    row.update(kwargs)
    return row


def add_permissions(doc, readonly_roles=()):
    doc.permissions = []
    for role in ACCOUNT_ROLES:
        can_write = role not in readonly_roles
        doc.append(
            "permissions",
            {
                "role": role,
                "read": 1,
                "write": 1 if can_write else 0,
                "create": 1 if can_write else 0,
                "delete": 1 if role in ("Accounts Manager", "System Manager") else 0,
                "print": 1,
                "email": 1,
                "report": 1,
                "export": 1,
                "share": 1 if role in ("Accounts Manager", "System Manager") else 0,
            },
        )


def save_doctype(name, fields, autoname, title_field=None, search_fields=None, states=None, readonly_roles=()):
    if frappe.db.exists("DocType", name):
        doc = frappe.get_doc("DocType", name)
    else:
        doc = frappe.new_doc("DocType")
        doc.name = name

    doc.update(
        {
            "module": "Accounts",
            "custom": 1,
            "track_changes": 1,
            "allow_rename": 0,
            "autoname": autoname,
            "title_field": title_field,
            "search_fields": search_fields,
            "sort_field": "creation",
            "sort_order": "DESC",
            "istable": 0,
            "editable_grid": 1,
        }
    )

    doc.fields = []
    for row in fields:
        doc.append("fields", row)

    add_permissions(doc, readonly_roles=readonly_roles)

    doc.states = []
    for title, color in states or ():
        doc.append("states", {"title": title, "color": color})

    doc.save(ignore_permissions=True, ignore_version=True)
    return doc


def setup_diagnostic_invoice():
    save_doctype(
        "Diagnostic Invoice",
        [
            field("Section Break", "invoice_information_section", "Invoice Information"),
            field("Data", "invoice_id", "Invoice ID", read_only=1, in_list_view=1),
            field("Link", "patient", "Patient", options="Patient", reqd=1, in_list_view=1, in_standard_filter=1),
            field("Link", "branch", "Branch", options="Branch", reqd=1, in_list_view=1, in_standard_filter=1),
            field("Column Break", "invoice_information_column"),
            field("Select", "scan_test_type", "Scan/Test Type", options="Ultrasound\nX-Ray\nCT\nMRI\nPathology\nECG\nOther", reqd=1, in_list_view=1),
            field("Link", "referral_doctor", "Referral Doctor", options="Referral Doctor"),
            field("Link", "created_by", "Created By", options="User", default="__user", read_only=1),
            field("Section Break", "amounts_section", "Amounts"),
            field("Currency", "amount", "Amount", reqd=1, in_list_view=1),
            field("Currency", "tax", "Tax"),
            field("Currency", "discount", "Discount"),
            field("Currency", "total_amount", "Total Amount", read_only=1, in_list_view=1),
            field("Column Break", "payment_column"),
            field("Select", "payment_mode", "Payment Mode", options="Cash\nUPI\nRazorpay\nCard\nBank Transfer\nInsurance\nOther", in_list_view=1),
            field("Select", "payment_status", "Payment Status", options="Pending\nPartially Paid\nPaid\nRefunded\nCancelled", default="Pending", in_list_view=1, in_standard_filter=1),
            field("Currency", "paid_amount", "Paid Amount"),
            field("Currency", "pending_due", "Pending Due", read_only=1),
            field("Data", "razorpay_payment_id", "Razorpay Payment ID"),
            field("Section Break", "notes_section", "Notes"),
            field("Small Text", "notes", "Notes"),
        ],
        "format:DINV-{YYYY}-{#####}",
        title_field="patient",
        search_fields="patient, branch, scan_test_type, payment_status",
        states=(("Pending", "Orange"), ("Partially Paid", "Yellow"), ("Paid", "Green"), ("Refunded", "Blue"), ("Cancelled", "Red")),
    )


def setup_diagnostic_expense():
    save_doctype(
        "Diagnostic Expense",
        [
            field("Section Break", "expense_information_section", "Expense Information"),
            field("Date", "expense_date", "Expense Date", reqd=1, in_list_view=1, in_standard_filter=1),
            field("Link", "branch", "Branch", options="Branch", reqd=1, in_list_view=1, in_standard_filter=1),
            field("Select", "expense_category", "Expense Category", options="Rent\nElectricity\nInternet\nMachine Maintenance\nStaff Expense\nConsumables\nMarketing\nFuel\nMiscellaneous", reqd=1, in_list_view=1, in_standard_filter=1),
            field("Column Break", "expense_information_column"),
            field("Data", "vendor", "Vendor", in_list_view=1),
            field("Currency", "amount", "Amount", reqd=1, in_list_view=1),
            field("Currency", "gst", "GST"),
            field("Currency", "total_amount", "Total Amount", read_only=1),
            field("Select", "payment_status", "Payment Status", options="Pending\nPaid\nPartially Paid", default="Pending", in_list_view=1, in_standard_filter=1),
            field("Section Break", "supporting_details_section", "Supporting Details"),
            field("Small Text", "notes", "Notes"),
            field("Attach", "bill_upload", "Attachment/Bill Upload"),
        ],
        "format:DEXP-{YYYY}-{#####}",
        title_field="expense_category",
        search_fields="expense_category, vendor, branch, payment_status",
        states=(("Pending", "Orange"), ("Partially Paid", "Yellow"), ("Paid", "Green")),
    )


def setup_scan_financial_analytics():
    save_doctype(
        "Scan Financial Analytics",
        [
            field("Section Break", "scan_profitability_section", "Scan Profitability"),
            field("Select", "scan_type", "Scan Type", options="Ultrasound\nX-Ray\nCT\nMRI\nPathology\nECG", reqd=1, in_list_view=1, in_standard_filter=1),
            field("Link", "branch", "Branch", options="Branch", reqd=1, in_list_view=1, in_standard_filter=1),
            field("Currency", "cost_per_scan", "Cost Per Scan"),
            field("Currency", "selling_price", "Selling Price", in_list_view=1),
            field("Column Break", "scan_profitability_column"),
            field("Percent", "profit_margin", "Profit Margin", read_only=1, in_list_view=1),
            field("Percent", "referral_percentage", "Referral Percentage"),
            field("Currency", "referral_cost", "Referral Cost", read_only=1),
            field("Currency", "machine_cost_allocation", "Machine Cost Allocation"),
            field("Currency", "technician_cost", "Technician Cost"),
            field("Currency", "net_profit_per_scan", "Net Profit Per Scan", read_only=1, in_list_view=1),
        ],
        "format:SCAN-FIN-{YYYY}-{#####}",
        title_field="scan_type",
        search_fields="scan_type, branch",
    )


def setup_scan_pricing():
    save_doctype(
        "Scan Pricing",
        [
            field("Section Break", "scan_pricing_section", "Scan Pricing"),
            field("Data", "scan_name", "Scan Name", reqd=1, in_list_view=1, in_standard_filter=1),
            field("Select", "modality", "Modality", options="Ultrasound\nX-Ray\nCT\nMRI\nPathology\nECG\nOther", reqd=1, in_list_view=1, in_standard_filter=1),
            field("Link", "branch", "Branch", options="Branch", reqd=1, in_list_view=1, in_standard_filter=1),
            field("Column Break", "pricing_column"),
            field("Currency", "base_cost", "Base Cost", in_list_view=1),
            field("Currency", "selling_price", "Selling Price", reqd=1, in_list_view=1),
            field("Percent", "referral_percentage", "Referral %", in_list_view=1),
            field("Currency", "referral_cost", "Referral Cost", read_only=1),
            field("Percent", "profit_margin", "Profit Margin", read_only=1, in_list_view=1),
            field("Currency", "net_profit", "Net Profit", read_only=1),
            field("Section Break", "future_pricing_section", "Future Pricing Support"),
            field("Small Text", "package_pricing_notes", "Package Pricing Notes"),
            field("Small Text", "insurance_pricing_notes", "Insurance Pricing Notes"),
            field("Small Text", "discount_notes", "Discount Notes"),
        ],
        "format:{scan_name} - {branch}",
        title_field="scan_name",
        search_fields="scan_name, modality, branch",
    )

    old_columns = []
    if frappe.db.exists("DocType", "Scan Financial Analytics"):
        old_columns = [row[0] for row in frappe.db.sql("show columns from `tabScan Financial Analytics`")]
    if old_columns and not frappe.db.count("Scan Pricing"):
        rows = frappe.get_all(
            "Scan Financial Analytics",
            fields=["scan_type", "branch", "cost_per_scan", "selling_price", "referral_percentage"],
        )
        for row in rows:
            doc = frappe.new_doc("Scan Pricing")
            doc.scan_name = row.scan_type
            doc.modality = row.scan_type if row.scan_type in ("Ultrasound", "X-Ray", "CT", "MRI", "Pathology", "ECG") else "Other"
            doc.branch = row.branch
            doc.base_cost = row.cost_per_scan
            doc.selling_price = row.selling_price
            doc.referral_percentage = row.referral_percentage
            doc.insert(ignore_permissions=True)

    if not frappe.db.count("Scan Pricing"):
        default_scans = [
            ("Ultrasound", "Ultrasound", 500, 1200, 10),
            ("X-Ray", "X-Ray", 150, 500, 8),
            ("CT", "CT", 2500, 6500, 12),
            ("MRI", "MRI", 3500, 9000, 12),
            ("Pathology", "Pathology", 200, 800, 10),
            ("ECG", "ECG", 100, 300, 5),
        ]
        branches = frappe.get_all("Branch", pluck="name")
        for branch in branches:
            for scan_name, modality, base_cost, selling_price, referral_percentage in default_scans:
                doc = frappe.new_doc("Scan Pricing")
                doc.scan_name = scan_name
                doc.modality = modality
                doc.branch = branch
                doc.base_cost = base_cost
                doc.selling_price = selling_price
                doc.referral_percentage = referral_percentage
                doc.insert(ignore_permissions=True)

    rename_scan_pricing_records()


def rename_scan_pricing_records():
    for row in frappe.get_all("Scan Pricing", fields=["name", "scan_name", "branch"]):
        if not row.scan_name or not row.branch:
            continue
        target_name = f"{row.scan_name} - {row.branch}"
        if row.name == target_name:
            continue
        if frappe.db.exists("Scan Pricing", target_name):
            continue
        frappe.rename_doc("Scan Pricing", row.name, target_name, force=True)


def setup_referral_commission():
    save_doctype(
        "Referral Commission",
        [
            field("Section Break", "commission_information_section", "Commission Information"),
            field("Link", "referral_doctor", "Referral Doctor", options="Referral Doctor", reqd=1, in_list_view=1, in_standard_filter=1),
            field("Link", "patient", "Patient", options="Patient", reqd=1, in_list_view=1),
            field("Select", "scan_type", "Scan Type", options="Ultrasound\nX-Ray\nCT\nMRI\nPathology\nECG\nOther", reqd=1, in_list_view=1),
            field("Link", "invoice", "Invoice", options="Diagnostic Invoice", in_list_view=1),
            field("Column Break", "commission_information_column"),
            field("Percent", "referral_percentage", "Referral %"),
            field("Currency", "invoice_amount", "Invoice Amount"),
            field("Currency", "commission_amount", "Commission Amount", read_only=1, in_list_view=1),
            field("Select", "payment_status", "Payment Status", options="Pending\nPaid\nOn Hold", default="Pending", in_list_view=1, in_standard_filter=1),
            field("Link", "branch", "Branch", options="Branch", reqd=1, in_list_view=1, in_standard_filter=1),
            field("Date", "date", "Date", reqd=1, in_list_view=1, in_standard_filter=1),
        ],
        "format:REF-COM-{YYYY}-{#####}",
        title_field="referral_doctor",
        search_fields="referral_doctor, patient, invoice, branch, payment_status",
        states=(("Pending", "Orange"), ("Paid", "Green"), ("On Hold", "Gray")),
    )


def setup_diagnostic_payroll():
    save_doctype(
        "Diagnostic Payroll",
        [
            field("Section Break", "payroll_information_section", "Payroll Information"),
            field("Link", "employee", "Employee", options="Employee", reqd=1, in_list_view=1, in_standard_filter=1),
            field("Data", "role", "Role", in_list_view=1),
            field("Link", "branch", "Branch", options="Branch", reqd=1, in_list_view=1, in_standard_filter=1),
            field("Int", "attendance", "Attendance"),
            field("Column Break", "salary_column"),
            field("Currency", "base_salary", "Base Salary", reqd=1),
            field("Currency", "overtime", "Overtime"),
            field("Currency", "deductions", "Deductions"),
            field("Currency", "bonus", "Bonus"),
            field("Currency", "final_salary", "Final Salary", read_only=1, in_list_view=1),
            field("Select", "payment_status", "Payment Status", options="Pending\nPaid\nOn Hold", default="Pending", in_list_view=1, in_standard_filter=1),
            field("Date", "payment_date", "Payment Date", in_list_view=1),
        ],
        "format:DPAY-{YYYY}-{#####}",
        title_field="employee",
        search_fields="employee, role, branch, payment_status",
        states=(("Pending", "Orange"), ("Paid", "Green"), ("On Hold", "Gray")),
    )


def setup_diagnostic_bank_account():
    save_doctype(
        "Diagnostic Bank Account",
        [
            field("Section Break", "bank_information_section", "Bank Information"),
            field("Data", "bank_name", "Bank Name", reqd=1, in_list_view=1, in_standard_filter=1),
            field("Data", "account_holder", "Account Holder", reqd=1, in_list_view=1),
            field("Data", "account_number", "Account Number", reqd=1),
            field("Data", "ifsc", "IFSC"),
            field("Column Break", "payment_identity_column"),
            field("Link", "branch", "Branch", options="Branch", reqd=1, in_list_view=1, in_standard_filter=1),
            field("Data", "upi_id", "UPI ID", in_list_view=1),
            field("Data", "razorpay_account_id", "Razorpay Account ID"),
            field("Currency", "current_balance", "Current Balance", in_list_view=1),
            field("Select", "status", "Status", options="Active\nInactive", default="Active", in_list_view=1, in_standard_filter=1),
            field("Section Break", "settlement_notes_section", "Settlement & Reconciliation"),
            field("Small Text", "settlement_notes", "Settlement Notes"),
            field("Small Text", "transfer_logs", "Transfer Logs"),
        ],
        "format:DBANK-{YYYY}-{#####}",
        title_field="bank_name",
        search_fields="bank_name, account_holder, branch, upi_id, razorpay_account_id",
        states=(("Active", "Green"), ("Inactive", "Gray")),
    )


def setup_machine_cost_tracking():
    save_doctype(
        "Machine Cost Tracking",
        [
            field("Section Break", "machine_cost_section", "Machine Cost"),
            field("Data", "machine", "Machine", reqd=1, in_list_view=1, in_standard_filter=1),
            field("Link", "branch", "Branch", options="Branch", reqd=1, in_list_view=1, in_standard_filter=1),
            field("Currency", "amc_cost", "AMC Cost"),
            field("Currency", "electricity_estimate", "Electricity Estimate"),
            field("Column Break", "machine_revenue_column"),
            field("Currency", "repairs", "Repairs"),
            field("Float", "downtime", "Downtime"),
            field("Currency", "revenue_generated", "Revenue Generated", in_list_view=1),
            field("Percent", "roi", "ROI", read_only=1, in_list_view=1),
            field("Section Break", "machine_alerts_section", "Maintenance Alerts"),
            field("Date", "next_amc_due", "Next AMC Due"),
            field("Small Text", "notes", "Notes"),
        ],
        "format:MCOST-{YYYY}-{#####}",
        title_field="machine",
        search_fields="machine, branch",
    )


def setup_accounts_automation_rule():
    save_doctype(
        "Accounts Automation Rule",
        [
            field("Section Break", "automation_section", "Automation Rule"),
            field(
                "Select",
                "automation_type",
                "Automation Type",
                options="Recurring Expense\nSalary Reminder\nRent Reminder\nAMC Renewal Reminder\nRazorpay Webhook Reconciliation\nGST Invoice Calculation",
                reqd=1,
                in_list_view=1,
                in_standard_filter=1,
            ),
            field("Link", "branch", "Branch", options="Branch", in_list_view=1, in_standard_filter=1),
            field("Select", "frequency", "Frequency", options="Daily\nWeekly\nMonthly\nQuarterly\nYearly\nOn Event", default="Monthly", in_list_view=1),
            field("Column Break", "automation_status_column"),
            field("Date", "next_run_date", "Next Run Date", in_list_view=1),
            field("Select", "status", "Status", options="Active\nInactive", default="Active", in_list_view=1, in_standard_filter=1),
            field("Small Text", "notes", "Notes"),
        ],
        "format:AUTO-ACC-{YYYY}-{#####}",
        title_field="automation_type",
        search_fields="automation_type, branch, status",
        states=(("Active", "Green"), ("Inactive", "Gray")),
    )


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
            "disabled": 0,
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


def setup_accounts_sidebar():
    if not frappe.db.exists("Workspace Sidebar", "Imaging Centre"):
        return

    sidebar = frappe.get_doc("Workspace Sidebar", "Imaging Centre")
    sidebar.items = []

    def append_item(label, link_type, icon, type_="Link", link_to=None, url=None, child=0, indent=0):
        sidebar.append(
            "items",
            {
                "label": label,
                "link_type": link_type,
                "icon": icon,
                "type": type_,
                "link_to": link_to,
                "url": url,
                "child": child,
                "collapsible": 1,
                "indent": indent,
            },
        )

    append_item("Home", "Workspace", "heart-pulse", link_to="Imaging Centre")
    append_item("Patients", "DocType", "user-round", link_to="Patient")
    append_item("Branches", "DocType", "map-pinned", link_to="Branch")

    append_item("Human Resources", "DocType", "users", type_="Section Break", indent=1)
    append_item("Employees", "DocType", "id-card", link_to="Employee", child=1)
    append_item("Departments", "DocType", "building-2", link_to="Department", child=1)
    append_item("Cost Centers", "DocType", "landmark", link_to="Cost Center", child=1)
    append_item("Referral Doctors", "DocType", "users", link_to="Referral Doctor", child=1)

    append_item("Accounts", "DocType", "wallet-cards", type_="Section Break", indent=1)
    append_item("Financial Dashboard", "URL", "wallet-cards", url="/desk/imaging-centre/accounts", child=1)
    append_item("Patient Invoices", "DocType", "wallet-cards", link_to="Diagnostic Invoice", child=1)
    append_item("Expense Management", "DocType", "wallet-cards", link_to="Diagnostic Expense", child=1)
    append_item("Scans Pricing", "DocType", "wallet-cards", link_to="Scan Pricing", child=1)
    append_item("Referral Commissions", "DocType", "wallet-cards", link_to="Referral Commission", child=1)
    append_item("Employee Payroll", "DocType", "wallet-cards", link_to="Diagnostic Payroll", child=1)
    append_item("Bank & Payment Accounts", "DocType", "wallet-cards", link_to="Diagnostic Bank Account", child=1)
    append_item("Machine Cost Tracking", "DocType", "wallet-cards", link_to="Machine Cost Tracking", child=1)
    append_item("Automation Rules", "DocType", "wallet-cards", link_to="Accounts Automation Rule", child=1)
    sidebar.save(ignore_permissions=True, ignore_version=True)


CALCULATION_SCRIPT = """
if doc.doctype == "Diagnostic Invoice":
    amount = doc.amount or 0
    tax = doc.tax or 0
    discount = doc.discount or 0
    paid = doc.paid_amount or 0
    doc.total_amount = amount + tax - discount
    doc.pending_due = doc.total_amount - paid
    if not doc.invoice_id:
        doc.invoice_id = doc.name
    if doc.pending_due <= 0 and doc.total_amount > 0:
        doc.payment_status = "Paid"

if doc.doctype == "Diagnostic Expense":
    doc.total_amount = (doc.amount or 0) + (doc.gst or 0)

if doc.doctype == "Scan Financial Analytics":
    referral_cost = (doc.selling_price or 0) * (doc.referral_percentage or 0) / 100
    doc.referral_cost = referral_cost
    doc.net_profit_per_scan = (doc.selling_price or 0) - (doc.cost_per_scan or 0) - referral_cost - (doc.machine_cost_allocation or 0) - (doc.technician_cost or 0)
    if doc.selling_price:
        doc.profit_margin = doc.net_profit_per_scan * 100 / doc.selling_price

if doc.doctype == "Scan Pricing":
    referral_cost = (doc.selling_price or 0) * (doc.referral_percentage or 0) / 100
    doc.referral_cost = referral_cost
    doc.net_profit = (doc.selling_price or 0) - (doc.base_cost or 0) - referral_cost
    if doc.selling_price:
        doc.profit_margin = doc.net_profit * 100 / doc.selling_price

if doc.doctype == "Referral Commission":
    doc.commission_amount = (doc.invoice_amount or 0) * (doc.referral_percentage or 0) / 100

if doc.doctype == "Diagnostic Payroll":
    doc.final_salary = (doc.base_salary or 0) + (doc.overtime or 0) + (doc.bonus or 0) - (doc.deductions or 0)

if doc.doctype == "Machine Cost Tracking":
    total_cost = (doc.amc_cost or 0) + (doc.electricity_estimate or 0) + (doc.repairs or 0)
    if total_cost:
        doc.roi = ((doc.revenue_generated or 0) - total_cost) * 100 / total_cost
"""


def client_indicator_script(doctype):
    return f"""
frappe.ui.form.on('{doctype}', {{
    refresh(frm) {{
        frm.dashboard.clear_headline();
        const chips = [];
        if (frm.doc.branch) chips.push(`<span class="indicator-pill blue">${{frappe.utils.escape_html(frm.doc.branch)}}</span>`);
        if (frm.doc.payment_status) chips.push(`<span class="indicator-pill ${{frm.doc.payment_status === 'Paid' ? 'green' : 'orange'}}">${{frappe.utils.escape_html(frm.doc.payment_status)}}</span>`);
        if (frm.doc.status) chips.push(`<span class="indicator-pill ${{frm.doc.status === 'Active' ? 'green' : 'gray'}}">${{frappe.utils.escape_html(frm.doc.status)}}</span>`);
        if (chips.length) frm.dashboard.set_headline(chips.join(' '));
    }}
}});
"""


def setup_scripts():
    for doctype in (
        "Diagnostic Invoice",
        "Diagnostic Expense",
        "Scan Pricing",
        "Scan Financial Analytics",
        "Referral Commission",
        "Diagnostic Payroll",
        "Machine Cost Tracking",
    ):
        upsert_server_script(f"{doctype} Calculation", doctype, CALCULATION_SCRIPT)
        upsert_client_script(f"{doctype} Form Indicators", doctype, client_indicator_script(doctype))
    upsert_client_script(
        "Diagnostic Bank Account Form Indicators",
        "Diagnostic Bank Account",
        client_indicator_script("Diagnostic Bank Account"),
    )


def execute():
    ensure_module()
    ensure_roles()
    setup_diagnostic_invoice()
    setup_diagnostic_expense()
    setup_scan_pricing()
    setup_scan_financial_analytics()
    setup_referral_commission()
    setup_diagnostic_payroll()
    setup_diagnostic_bank_account()
    setup_machine_cost_tracking()
    setup_accounts_automation_rule()
    setup_scripts()
    setup_accounts_sidebar()
    for doctype in (
        "Diagnostic Invoice",
        "Diagnostic Expense",
        "Scan Pricing",
        "Scan Financial Analytics",
        "Referral Commission",
        "Diagnostic Payroll",
        "Diagnostic Bank Account",
        "Machine Cost Tracking",
        "Accounts Automation Rule",
    ):
        frappe.clear_cache(doctype=doctype)
    frappe.db.commit()


if __name__ == "__main__":
    execute()
