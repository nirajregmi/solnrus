// Copyright (c) 2026, Neeraj Regmi and contributors
// For license information, please see license.txt

frappe.ui.form.on("Paystubs", {
	
	setup(frm) {
		frm.set_query("component", "paystub_earning", function () {
			return {
				filters: {
					type: "earning",
				},
			};
		});

		frm.set_query("component", "paystub_deduction", function () {
			return {
				filters: {
					type: "deduction",
				},
			};
		});
	},

	onload(frm) {
		// Set payroll period dates when form is loaded
		if (frm.is_new()) {
			set_payroll_period_dates(frm);
		}
	},

	
	
	payroll_frequency(frm) {
		// Calculate end date whenever payroll_frequency changes
		calculate_end_date(frm);
	},
	gross_pay_usd(frm) {
		// Recalculate net pay when gross pay changes
		calculate_totals(frm);
	},
	total_deduction_usd(frm) {
		// Recalculate net pay when total deductions change
		calculate_totals(frm);
	},

	net_pay_usd(frm) {
		// Call backend method to convert net pay to words
		if (frm.doc.net_pay_usd) {
			frappe.call({
				method: "set_net_total_in_words",
				doc: frm.doc,
				callback: function(r) {
					if (r.message) {
						frm.set_value("total_in_words_usd", r.message);
					}
				}
			});
		}
	}
});

// Child table event handlers for Paystub Earning
frappe.ui.form.on("Paystub Earning", {

	hours(frm, cdt, cdn) {
		// Calculate amount when hours change
		calculate_earning_amount(frm, cdt, cdn);
		calculate_working_hours(frm);
	},

	rate_usd(frm, cdt, cdn) {
		// Calculate amount when rate changes
		calculate_earning_amount(frm, cdt, cdn);
		calculate_working_hours(frm);
	},

	amount_usd(frm) {
		// Recalculate totals when amount changes
		calculate_totals(frm);
		calculate_working_hours(frm);
	},

	component(frm) {
		// Recalculate working hours when component changes
		calculate_working_hours(frm);
	},

	paystub_earning_add(frm) {
		// Recalculate totals when row is added
		calculate_totals(frm);
		calculate_working_hours(frm);
	},

	paystub_earning_remove(frm) {
		// Recalculate totals when row is removed
		calculate_totals(frm);
		calculate_working_hours(frm);
	}
});

frappe.ui.form.on("Paystubs Deductions", {
	amount_usd(frm) {
		// Recalculate totals when amount changes
		calculate_totals(frm);
	},

	paystub_deduction_add(frm) {
		// Recalculate totals when deduction row is added
		calculate_totals(frm);
	},

	paystub_deduction_remove(frm) {
		// Recalculate totals when deduction row is removed
		calculate_totals(frm);
	}
});


// Function to recalculate gross pay, deductions, and net pay
var calculate_totals = function(frm) {
	if (frm.doc.docstatus === 0) {
		let gross_pay = 0;
		let total_deductions = 0;

		// Calculate gross pay from earnings
		if (frm.doc.paystub_earning) {
			frm.doc.paystub_earning.forEach(function(row) {
				gross_pay += flt(row.amount_usd);
			});
		}

		// Calculate total deductions
		if (frm.doc.paystub_deduction) {
			frm.doc.paystub_deduction.forEach(function(row) {
				total_deductions += flt(row.amount_usd);
			});
		}

		// Set the calculated values
		frm.set_value("gross_pay_usd", gross_pay);
		frm.set_value("total_deduction_usd", total_deductions);
		
		// Calculate net pay (gross - deductions)
		let net_pay = gross_pay - total_deductions;
		frm.set_value("net_pay_usd", net_pay);
	}
};

// Function to calculate earning amount based on hours and rate
var calculate_earning_amount = function(frm, cdt, cdn) {
	let row = locals[cdt][cdn];
	if (row.hours || row.rate_usd) {
		let amount = flt(row.hours) * flt(row.rate_usd);
		frappe.model.set_value(cdt, cdn, "amount_usd", amount);
	}
};

// Function to calculate total working hours and overtime
var calculate_working_hours = function(frm) {
	if (frm.doc.docstatus === 0) {
		let total_working_hours = 0;
		let total_overtime_hours = 0;
		let overtime_hour_rate = 0;

		// Calculate total working hours from all earnings
		if (frm.doc.paystub_earning) {
			frm.doc.paystub_earning.forEach(function(row) {
				// Add to total working hours
				total_working_hours += flt(row.hours);

				// Check if this is an Overtime component
				if (row.component && row.component.toLowerCase().includes('overtime')) {
					total_overtime_hours = flt(row.hours);
					overtime_hour_rate = flt(row.rate_usd);
				}
			});
		}

		// Set the calculated values
		frm.set_value("total_woring_hours", total_working_hours);
		frm.set_value("total_overtime_hours", total_overtime_hours);
		frm.set_value("overtime_hour_rate_usd", overtime_hour_rate);
	}
};

function set_payroll_period_dates(frm) {
	// Only set if not already set and we have required fields
	if ((!frm.doc.payroll_period_start_date || !frm.doc.payroll_period_end_date)) {
		
		frappe.call({
			method: "erpnext.accounts.utils.get_fiscal_year",
			args: {
				date: frm.doc.start_date,
				company: frm.doc.company,
				as_dict: 1
			},
			callback: function(r) {
				if (r.message && !r.exc) {
					frm.set_value("payroll_period_start_date", r.message.year_start_date);
					frm.set_value("payroll_period_end_date", r.message.year_end_date);
				}
			}
		});
	}
}

function calculate_end_date(frm) {
	if (frm.doc.start_date && frm.doc.payroll_frequency) {
		let start_date = frappe.datetime.str_to_obj(frm.doc.start_date);
		let end_date;
		
		if (frm.doc.payroll_frequency === "Monthly") {
			// Last day of the month
			end_date = frappe.datetime.month_end(start_date);
		} else if (frm.doc.payroll_frequency === "Fortnightly") {
			// 14 days (13 days added to start date)
			end_date = frappe.datetime.add_days(start_date, 13);
		} else if (frm.doc.payroll_frequency === "Bimonthly") {
			// 2 months minus 1 day
			let temp_date = frappe.datetime.add_months(start_date, 2);
			end_date = frappe.datetime.add_days(temp_date, -1);
		} else if (frm.doc.payroll_frequency === "Weekly") {
			// 7 days (6 days added to start date)
			end_date = frappe.datetime.add_days(start_date, 6);
		} else if (frm.doc.payroll_frequency === "Daily") {
			// Same day
			end_date = start_date;
		}
		
		if (end_date) {
			frm.set_value("end_date", frappe.datetime.obj_to_str(end_date));
		}
	}
}
