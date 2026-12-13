frappe.pages["imaging-centre"].on_page_load = function (wrapper) {
	const state = {
		page: frappe.ui.make_app_page({
			parent: wrapper,
			title: __("Starlink"),
			single_column: true,
		}),
		current: null,
	};

	wrapper.starlink_page = state;
	state.page.body.addClass("starlink-page");
	starlink_render_page(wrapper, true);
};

frappe.pages["imaging-centre"].on_page_show = function (wrapper) {
	starlink_render_page(wrapper);
};

function starlink_icon(icon, size = "sm") {
	try {
		return frappe.utils.icon(icon, size);
	} catch (error) {
		return frappe.utils.icon("folder-normal", size);
	}
}

const starlink_modules = {
	home: {
		title: "Home",
	},
	patients: {
		title: "Patients",
		doctype: "Patient",
		fields: ["name", "patient_name", "status", "mobile", "selected_scan", "scan_price", "modified"],
		columns: [
			{ label: "Patient", field: "patient_name" },
			{ label: "Status", field: "status" },
			{ label: "Mobile", field: "mobile" },
			{ label: "Scan", field: "selected_scan" },
			{ label: "Price", field: "scan_price" },
			{ label: "ID", field: "name" },
		],
	},
	"referral-doctors": {
		title: "Referral Doctors",
		doctype: "Referral Doctor",
		fields: ["name", "doctor_name", "organization_clinic_name", "mobile_number", "city", "status", "modified"],
		columns: [
			{ label: "Doctor", field: "doctor_name" },
			{ label: "Clinic", field: "organization_clinic_name" },
			{ label: "Mobile", field: "mobile_number" },
			{ label: "City", field: "city" },
			{ label: "Status", field: "status" },
		],
		group: "Human Resources",
	},
	branches: {
		title: "Branches",
		doctype: "Branch",
		fields: ["name", "branch_name", "branch_code", "city", "status", "modified"],
		columns: [
			{ label: "Branch", field: "branch_name" },
			{ label: "Code", field: "branch_code" },
			{ label: "City", field: "city" },
			{ label: "Status", field: "status" },
		],
	},
	employees: {
		title: "Employees",
		doctype: "Employee",
		fields: ["name", "employee_name", "branch", "department", "status", "modified"],
		columns: [
			{ label: "Employee", field: "employee_name" },
			{ label: "Branch", field: "branch" },
			{ label: "Department", field: "department" },
			{ label: "Status", field: "status" },
		],
		group: "Human Resources",
	},
	departments: {
		title: "Departments",
		doctype: "Department",
		fields: ["name", "department_name", "company", "modified"],
		columns: [
			{ label: "Department", field: "department_name" },
			{ label: "Company", field: "company" },
			{ label: "ID", field: "name" },
		],
		group: "Human Resources",
	},
	"cost-centers": {
		title: "Cost Centers",
		doctype: "Cost Center",
		fields: ["name", "cost_center_name", "company", "is_group", "modified"],
		columns: [
			{ label: "Cost Center", field: "cost_center_name" },
			{ label: "Company", field: "company" },
			{ label: "Group", field: "is_group" },
		],
		group: "Human Resources",
	},
	accounts: {
		title: "Accounts",
		group: "Financial Dashboard",
		dashboard: true,
	},
	"patient-invoices": {
		title: "Patient Invoices",
		doctype: "Diagnostic Invoice",
		fields: ["name", "patient", "branch", "scan_test_type", "total_amount", "payment_mode", "payment_status", "modified"],
		columns: [
			{ label: "Invoice", field: "name" },
			{ label: "Patient", field: "patient" },
			{ label: "Branch", field: "branch" },
			{ label: "Scan/Test", field: "scan_test_type" },
			{ label: "Total", field: "total_amount" },
			{ label: "Status", field: "payment_status" },
		],
		group: "Accounts",
	},
	"expense-management": {
		title: "Expense Management",
		doctype: "Diagnostic Expense",
		fields: ["name", "expense_date", "branch", "expense_category", "vendor", "total_amount", "payment_status", "modified"],
		columns: [
			{ label: "Date", field: "expense_date" },
			{ label: "Branch", field: "branch" },
			{ label: "Category", field: "expense_category" },
			{ label: "Vendor", field: "vendor" },
			{ label: "Total", field: "total_amount" },
			{ label: "Status", field: "payment_status" },
		],
		group: "Accounts",
	},
	"scans-pricing": {
		title: "Scans Pricing",
		doctype: "Scan Pricing",
		fields: ["name", "scan_name", "modality", "branch", "base_cost", "selling_price", "referral_percentage", "profit_margin", "modified"],
		columns: [
			{ label: "Scan", field: "scan_name" },
			{ label: "Modality", field: "modality" },
			{ label: "Branch", field: "branch" },
			{ label: "Base Cost", field: "base_cost" },
			{ label: "Selling Price", field: "selling_price" },
			{ label: "Referral %", field: "referral_percentage" },
			{ label: "Margin", field: "profit_margin" },
		],
		group: "Accounts",
	},
	"referral-commissions": {
		title: "Referral Commissions",
		doctype: "Referral Commission",
		fields: ["name", "referral_doctor", "patient", "scan_type", "commission_amount", "payment_status", "branch", "date", "modified"],
		columns: [
			{ label: "Doctor", field: "referral_doctor" },
			{ label: "Patient", field: "patient" },
			{ label: "Scan", field: "scan_type" },
			{ label: "Commission", field: "commission_amount" },
			{ label: "Status", field: "payment_status" },
			{ label: "Branch", field: "branch" },
		],
		group: "Accounts",
	},
	"employee-payroll": {
		title: "Employee Payroll",
		doctype: "Diagnostic Payroll",
		fields: ["name", "employee", "role", "branch", "final_salary", "payment_status", "payment_date", "modified"],
		columns: [
			{ label: "Employee", field: "employee" },
			{ label: "Role", field: "role" },
			{ label: "Branch", field: "branch" },
			{ label: "Final Salary", field: "final_salary" },
			{ label: "Status", field: "payment_status" },
		],
		group: "Accounts",
	},
	"bank-payment-accounts": {
		title: "Bank & Payment Accounts",
		doctype: "Diagnostic Bank Account",
		fields: ["name", "bank_name", "account_holder", "branch", "upi_id", "current_balance", "status", "modified"],
		columns: [
			{ label: "Bank", field: "bank_name" },
			{ label: "Holder", field: "account_holder" },
			{ label: "Branch", field: "branch" },
			{ label: "UPI", field: "upi_id" },
			{ label: "Balance", field: "current_balance" },
			{ label: "Status", field: "status" },
		],
		group: "Accounts",
	},
	"machine-cost-tracking": {
		title: "Machine Cost Tracking",
		doctype: "Machine Cost Tracking",
		fields: ["name", "machine", "branch", "revenue_generated", "roi", "next_amc_due", "modified"],
		columns: [
			{ label: "Machine", field: "machine" },
			{ label: "Branch", field: "branch" },
			{ label: "Revenue", field: "revenue_generated" },
			{ label: "ROI", field: "roi" },
			{ label: "Next AMC", field: "next_amc_due" },
		],
		group: "Accounts",
	},
	"automation-rules": {
		title: "Automation Rules",
		doctype: "Accounts Automation Rule",
		fields: ["name", "automation_type", "branch", "frequency", "next_run_date", "status", "modified"],
		columns: [
			{ label: "Automation", field: "automation_type" },
			{ label: "Branch", field: "branch" },
			{ label: "Frequency", field: "frequency" },
			{ label: "Next Run", field: "next_run_date" },
			{ label: "Status", field: "status" },
		],
		group: "Accounts",
	},
};

function starlink_render_page(wrapper, force = false) {
	const state = wrapper.starlink_page;
	if (!state) return;

	const route = frappe.get_route();
	const slug = starlink_modules[route[1]] ? route[1] : "home";
	const config = starlink_modules[slug];

	if (!force && state.current === slug && state.page.body.children().length) return;
	state.current = slug;

	const target_path = slug === "home" ? "/desk/imaging-centre" : `/desk/imaging-centre/${slug}`;
	if (location.pathname !== target_path) {
		history.replaceState(history.state, "", target_path);
	}

	frappe.app?.sidebar?.setup?.("Imaging Centre");
	state.page.set_title(__(config.title));
	state.page.clear_inner_toolbar();
	state.page.body.empty();

	if (slug === "home") {
		render_starlink_home(wrapper);
		return;
	}

	if (config.dashboard) {
		render_accounts_dashboard(wrapper);
		return;
	}

	if (config.doctype) {
		frappe.set_route("List", config.doctype);
		return;
	}

	const shell = $(`
		<div class="starlink-shell">
			<div class="starlink-toolbar">
				<div>
					<div class="starlink-kicker">${frappe.utils.escape_html(config.group || "Starlink Imaging Centre")}</div>
					<h2>${frappe.utils.escape_html(__(config.title))}</h2>
				</div>
				<button class="btn btn-primary btn-sm starlink-new">${__("New")}</button>
			</div>
			<div class="starlink-table-wrap">
				<table class="table starlink-table">
					<thead></thead>
					<tbody><tr><td>${__("Loading")}</td></tr></tbody>
				</table>
			</div>
		</div>
	`).appendTo(state.page.body);

	shell.find(".starlink-new").on("click", () => frappe.new_doc(config.doctype));

	shell.find("thead").html(
		`<tr>${config.columns.map((column) => `<th>${frappe.utils.escape_html(__(column.label))}</th>`).join("")}<th></th></tr>`
	);

	load_starlink_rows(wrapper, shell, config);
}

function render_starlink_home(wrapper) {
	const state = wrapper.starlink_page;
	const cards = [
		{ label: "Patients", doctype: "Patient", icon: "user-round" },
		{ label: "Referral Doctors", doctype: "Referral Doctor", icon: "users" },
		{ label: "Branches", doctype: "Branch", icon: "map-pinned" },
		{ label: "Employees", doctype: "Employee", icon: "id-card" },
		{ label: "Departments", doctype: "Department", icon: "building-2" },
		{ label: "Cost Centers", doctype: "Cost Center", icon: "landmark" },
		{ label: "Accounts", route: "accounts", icon: "wallet-cards" },
		{ label: "Patient Invoices", doctype: "Diagnostic Invoice", icon: "wallet-cards" },
		{ label: "Expense Management", doctype: "Diagnostic Expense", icon: "wallet-cards" },
		{ label: "Scans Pricing", doctype: "Scan Pricing", icon: "wallet-cards" },
		{ label: "Referral Commissions", doctype: "Referral Commission", icon: "wallet-cards" },
		{ label: "Employee Payroll", doctype: "Diagnostic Payroll", icon: "wallet-cards" },
		{ label: "Bank Accounts", doctype: "Diagnostic Bank Account", icon: "wallet-cards" },
		{ label: "Machine Costs", doctype: "Machine Cost Tracking", icon: "wallet-cards" },
		{ label: "Automation Rules", doctype: "Accounts Automation Rule", icon: "wallet-cards" },
	];

	const shell = $(`
		<div class="starlink-shell">
			<div class="starlink-toolbar">
				<div>
					<div class="starlink-kicker">Starlink Imaging Centre</div>
					<h2>${__("Home")}</h2>
				</div>
			</div>
			<div class="starlink-home-grid">
				${cards
					.map(
						(card) => `
							<button class="starlink-home-card" data-route="${card.route || ""}" data-doctype="${card.doctype || ""}">
								<span>${starlink_icon(card.icon, "sm")}</span>
								<strong>${frappe.utils.escape_html(__(card.label))}</strong>
							</button>
						`
					)
					.join("")}
			</div>
		</div>
	`).appendTo(state.page.body);

	shell.find(".starlink-home-card").on("click", function () {
		const doctype = $(this).attr("data-doctype");
		if (doctype) {
			frappe.set_route("List", doctype);
			return;
		}
		frappe.set_route("imaging-centre", $(this).attr("data-route"));
	});
}

function render_accounts_dashboard(wrapper) {
	const state = wrapper.starlink_page;
	const cards = [
		{ label: "Today's Revenue", value: "Loading", key: "today_revenue" },
		{ label: "Monthly Revenue", value: "Loading", key: "monthly_revenue" },
		{ label: "Total Expenses", value: "Loading", key: "expenses" },
		{ label: "Net Profit", value: "Loading", key: "net_profit" },
		{ label: "Pending Payments", value: "Loading", key: "pending" },
		{ label: "Referral Payouts", value: "Loading", key: "referrals" },
		{ label: "Salary Expense", value: "Loading", key: "salary" },
		{ label: "Branch Performance", value: "Multi-branch", key: "branches" },
	];

	const shell = $(`
		<div class="starlink-shell">
			<div class="starlink-toolbar">
				<div>
					<div class="starlink-kicker">Accounts</div>
					<h2>${__("Financial Dashboard")}</h2>
				</div>
			</div>
			<div class="starlink-home-grid starlink-metrics">
				${cards
					.map((card) => `
						<button class="starlink-home-card" data-key="${card.key}">
							<span>${starlink_icon("wallet-cards", "sm")}</span>
							<strong>${frappe.utils.escape_html(__(card.label))}</strong>
							<small class="starlink-metric-value">${frappe.utils.escape_html(__(card.value))}</small>
						</button>
					`)
					.join("")}
			</div>
			<div class="starlink-home-grid" style="margin-top: 16px;">
				${[
					["Patient Invoices", "patient-invoices"],
					["Expense Management", "expense-management"],
					["Scans Pricing", "scans-pricing"],
					["Referral Commissions", "referral-commissions"],
					["Employee Payroll", "employee-payroll"],
					["Bank & Payment Accounts", "bank-payment-accounts"],
					["Machine Cost Tracking", "machine-cost-tracking"],
					["Automation Rules", "automation-rules"],
				]
					.map(([label, route]) => `
						<button class="starlink-home-card" data-route="${route}">
							<span>${starlink_icon("folder-normal", "sm")}</span>
							<strong>${frappe.utils.escape_html(__(label))}</strong>
						</button>
					`)
					.join("")}
			</div>
		</div>
	`).appendTo(state.page.body);

	shell.find(".starlink-home-card[data-route]").on("click", function () {
		const route = $(this).attr("data-route");
		const config = starlink_modules[route];
		if (config?.doctype) {
			frappe.set_route("List", config.doctype);
			return;
		}
		frappe.set_route("imaging-centre", route);
	});

	load_accounts_metrics(shell);
}

function load_accounts_metrics(shell) {
	Promise.all([
		frappe.call({ method: "frappe.client.get_list", args: { doctype: "Diagnostic Invoice", fields: ["total_amount", "payment_status", "creation"], limit_page_length: 500 } }),
		frappe.call({ method: "frappe.client.get_list", args: { doctype: "Diagnostic Expense", fields: ["total_amount"], limit_page_length: 500 } }),
		frappe.call({ method: "frappe.client.get_list", args: { doctype: "Referral Commission", fields: ["commission_amount", "payment_status"], limit_page_length: 500 } }),
		frappe.call({ method: "frappe.client.get_list", args: { doctype: "Diagnostic Payroll", fields: ["final_salary", "payment_status"], limit_page_length: 500 } }),
	]).then(([invoiceResponse, expenseResponse, referralResponse, payrollResponse]) => {
		const invoices = invoiceResponse.message || [];
		const expenses = expenseResponse.message || [];
		const referrals = referralResponse.message || [];
		const payroll = payrollResponse.message || [];
		const today = frappe.datetime.get_today();
		const month = today.slice(0, 7);
		const sum = (rows, field) => rows.reduce((total, row) => total + flt(row[field]), 0);
		const revenue = sum(invoices, "total_amount");
		const monthlyRevenue = sum(invoices.filter((row) => String(row.creation || "").slice(0, 7) === month), "total_amount");
		const todayRevenue = sum(invoices.filter((row) => String(row.creation || "").slice(0, 10) === today), "total_amount");
		const totalExpenses = sum(expenses, "total_amount");
		const referralPayouts = sum(referrals, "commission_amount");
		const salaryExpense = sum(payroll, "final_salary");
		const pending = sum(invoices.filter((row) => row.payment_status !== "Paid"), "total_amount");
		const metrics = {
			today_revenue: todayRevenue,
			monthly_revenue: monthlyRevenue,
			expenses: totalExpenses,
			net_profit: revenue - totalExpenses - referralPayouts - salaryExpense,
			pending,
			referrals: referralPayouts,
			salary: salaryExpense,
		};
		Object.entries(metrics).forEach(([key, value]) => {
			shell.find(`[data-key="${key}"] .starlink-metric-value`).text(format_currency(value));
		});
	});
}

function load_starlink_rows(wrapper, shell, config) {
	frappe.call({
		method: "frappe.client.get_list",
		args: {
			doctype: config.doctype,
			fields: config.fields,
			limit_page_length: 20,
			order_by: "modified desc",
		},
		callback: (response) => {
			const rows = response.message || [];
			if (!rows.length) {
				shell.find("tbody").html(`<tr><td colspan="${config.columns.length + 1}" class="text-muted">${__("No records yet")}</td></tr>`);
				return;
			}

			shell.find("tbody").html(
				rows
					.map((doc) => {
						const cells = config.columns
							.map((column) => `<td>${frappe.utils.escape_html(format_starlink_value(doc[column.field]))}</td>`)
							.join("");
						return `<tr data-name="${frappe.utils.escape_html(doc.name)}">${cells}<td class="text-right">${starlink_icon("chevron-right", "sm")}</td></tr>`;
					})
					.join("")
			);

			shell.find("tbody tr[data-name]").on("click", function () {
				frappe.set_route("Form", config.doctype, $(this).attr("data-name"));
			});
		},
	});
}

function format_starlink_value(value) {
	if (value === 1) return __("Yes");
	if (value === 0) return __("No");
	return value || "";
}
