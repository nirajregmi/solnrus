# Copyright (c) 2026, Neeraj Regmi and contributors
# For license information, please see license.txt

import frappe
from frappe.utils import flt, get_first_day, get_last_day, add_days, add_months, money_in_words, getdate
from frappe.model.document import Document
from frappe.query_builder.functions import Sum
from erpnext.accounts.utils import get_fiscal_year


class Paystubs(Document):
	def validate(self):
		self.validate_duplicate_period()
		self.set_payroll_period_dates()
		self.calculate_end_date()
		self.calculate_earning_amounts()
		self.calculate_gross_pay()
		self.calculate_total_deductions()
		self.calculate_net_pay()
		self.calculate_working_hours()
		self.set_net_total_in_words()
		self.compute_year_to_date()
		self.compute_month_to_date()
		self.compute_component_wise_year_to_date()
	
	def on_submit(self):
		self.db_set("status", "Submitted")
	
	def on_cancel(self):
		self.db_set("status", "Draft")
	
	def validate_duplicate_period(self):
		"""Validate that no overlapping paystub exists for the same employee in the given period"""
		if not self.employee or not self.start_date or not self.end_date:
			return
		
		# Check for overlapping paystubs
		# Two date ranges overlap if: start1 <= end2 AND end1 >= start2
		overlapping_paystubs = frappe.get_list(
			"Paystubs",
			filters={
				"employee": self.employee,
				"name": ["!=", self.name or ""],
				"docstatus": ["!=", 2],  # Exclude cancelled documents
				"start_date": ["<=", self.end_date],
				"end_date": [">=", self.start_date]
			},
			fields=["name", "start_date", "end_date"],
			limit=1
		)
		
		if overlapping_paystubs:
			existing = overlapping_paystubs[0]
			frappe.throw(
				f"Paystub already exists for employee {self.employee} "
				f"between {frappe.format(existing.start_date, {'fieldtype': 'Date'})} "
				f"and {frappe.format(existing.end_date, {'fieldtype': 'Date'})}. "
				f"The period you are trying to create ({frappe.format(self.start_date, {'fieldtype': 'Date'})} "
				f"to {frappe.format(self.end_date, {'fieldtype': 'Date'})}) overlaps with the existing paystub."
			)
	
	def calculate_end_date(self):
		"""Calculate end date based on payroll frequency and start date"""
		if self.start_date and self.payroll_frequency:
			start_date = getdate(self.start_date)
			
			if self.payroll_frequency == "Monthly":
				# End date is last day of the month
				self.end_date = get_last_day(start_date)
			elif self.payroll_frequency == "Fortnightly":
				# 14 days from start date
				self.end_date = add_days(start_date, 13)
			elif self.payroll_frequency == "Bimonthly":
				# 2 months from start date
				self.end_date = add_days(add_months(start_date, 2), -1)
			elif self.payroll_frequency == "Weekly":
				# 7 days from start date
				self.end_date = add_days(start_date, 6)
			elif self.payroll_frequency == "Daily":
				# Same day
				self.end_date = start_date
	
	def calculate_earning_amounts(self):
		"""Calculate amount_usd for each earning row based on hours and rate_usd"""
		if self.paystub_earning:
			for earning in self.paystub_earning:
				if earning.hours and earning.rate_usd:
					earning.amount_usd = flt(earning.hours) * flt(earning.rate_usd)
	
	def calculate_gross_pay(self):
		"""Calculate gross pay from earnings child table"""
		self.gross_pay_usd = 0.0
		if self.paystub_earning:
			for earning in self.paystub_earning:
				self.gross_pay_usd += flt(earning.amount_usd)
	
	def calculate_total_deductions(self):
		"""Calculate total deductions from deductions child table"""
		self.total_deduction_usd = 0.0
		if self.paystub_deduction:
			for deduction in self.paystub_deduction:
				self.total_deduction_usd += flt(deduction.amount_usd)
	
	def calculate_net_pay(self):
		"""Calculate net pay (gross pay minus total deductions)"""
		self.net_pay_usd = flt(self.gross_pay_usd) - flt(self.total_deduction_usd)
	
	def calculate_working_hours(self):
		"""Calculate total working hours and overtime hours from earnings"""
		self.total_woring_hours = 0.0
		self.total_overtime_hours = 0.0
		self.overtime_hour_rate_usd = 0.0
		
		if self.paystub_earning:
			for earning in self.paystub_earning:
				# Add to total working hours
				self.total_woring_hours += flt(earning.hours)
				
				# Check if this is an Overtime component
				if earning.component and "overtime" in earning.component.lower():
					self.total_overtime_hours = flt(earning.hours)
					self.overtime_hour_rate_usd = flt(earning.rate_usd)
    
	@frappe.whitelist()
	def set_net_total_in_words(self):
		if not self.net_pay_usd:
			self.total_in_words_usd = ""
			return ""
		
		doc_currency = self.currency
		base_total = self.net_pay_usd
		total_in_words_usd = money_in_words(base_total, doc_currency)
		self.total_in_words_usd = total_in_words_usd
		return total_in_words_usd

	def compute_year_to_date(self):
		"""Calculate year to date for net pay and gross pay - only for submitted documents"""
		period_start_date, period_end_date = self.get_year_to_date_period()

		# Get sum of all submitted paystubs for this employee in the period
		salary_slip_sum = frappe.get_list(
			"Paystubs",
			fields=[{"SUM": "net_pay_usd", "as": "net_sum"}, {"SUM": "gross_pay_usd", "as": "gross_sum"}],
			filters={
				"employee": self.employee,
				"start_date": [">=", period_start_date],
				"end_date": ["<", period_end_date],
				"name": ["!=", self.name],
				"docstatus": 1,  # Only submitted documents
			},
		)

		year_to_date_usd = flt(salary_slip_sum[0].net_sum) if salary_slip_sum else 0.0
		gross_year_to_date_usd = flt(salary_slip_sum[0].gross_sum) if salary_slip_sum else 0.0

		# Add current document values only if it's submitted
		if self.docstatus == 1:
			year_to_date_usd += flt(self.net_pay_usd)
			gross_year_to_date_usd += flt(self.gross_pay_usd)
		
		self.year_to_date_usd = year_to_date_usd
		self.gross_year_to_date_usd = gross_year_to_date_usd

	def compute_month_to_date(self):
		"""Calculate month to date - only for submitted documents"""
		first_day_of_the_month = get_first_day(self.start_date)
		salary_slip_sum = frappe.get_list(
			"Paystubs",
			fields=[{"SUM": "net_pay_usd", "as": "sum"}],
			filters={
				"employee": self.employee,
				"start_date": [">=", first_day_of_the_month],
				"end_date": ["<", self.start_date],
				"name": ["!=", self.name],
				"docstatus": 1,  # Only submitted documents
			},
		)

		month_to_date = flt(salary_slip_sum[0].sum) if salary_slip_sum else 0.0

		# Add current document value only if it's submitted
		if self.docstatus == 1:
			month_to_date += flt(self.net_pay_usd)
		
		self.month_to_date = month_to_date

	def compute_component_wise_year_to_date(self):
		"""Calculate year to date for each component - only for submitted documents"""
		period_start_date, period_end_date = self.get_year_to_date_period()

		ss = frappe.qb.DocType("Paystubs")

		# Process earnings
		if self.paystub_earning:
			se = frappe.qb.DocType("Paystub Earning")
			for earning in self.paystub_earning:
				if not earning.component:
					continue
					
				# Get sum of this component from all submitted paystubs
				component_sum = (
					frappe.qb.from_(se)
					.inner_join(ss)
					.on(se.parent == ss.name)
					.select(Sum(se.amount_usd).as_("sum"))
					.where(
						(ss.employee == self.employee)
						& (se.component == earning.component)
						& (ss.start_date >= period_start_date)
						& (ss.end_date < period_end_date)
						& (ss.name != self.name)
						& (ss.docstatus == 1)  # Only submitted documents
					)
				).run()

				year_to_date = flt(component_sum[0][0]) if component_sum else 0.0
				
				# Add current component amount only if document is submitted
				if self.docstatus == 1:
					year_to_date += flt(earning.amount_usd)
					
				earning.year_to_date_usd = year_to_date

		# Process deductions
		if self.paystub_deduction:
			sd = frappe.qb.DocType("Paystubs Deductions")
			for deduction in self.paystub_deduction:
				if not deduction.component:
					continue
					
				# Get sum of this component from all submitted paystubs
				component_sum = (
					frappe.qb.from_(sd)
					.inner_join(ss)
					.on(sd.parent == ss.name)
					.select(Sum(sd.amount_usd).as_("sum"))
					.where(
						(ss.employee == self.employee)
						& (sd.component == deduction.component)
						& (ss.start_date >= period_start_date)
						& (ss.end_date < period_end_date)
						& (ss.name != self.name)
						& (ss.docstatus == 1)  # Only submitted documents
					)
				).run()

				year_to_date = flt(component_sum[0][0]) if component_sum else 0.0
				
				# Add current component amount only if document is submitted
				if self.docstatus == 1:
					year_to_date += flt(deduction.amount_usd)
					
				deduction.year_to_date_usd = year_to_date

	def set_payroll_period_dates(self):
		"""Set payroll period dates from fiscal year if not already set"""
		if not self.payroll_period_start_date or not self.payroll_period_end_date:
			if self.start_date and self.company:
				fiscal_year = get_fiscal_year(date=self.start_date, company=self.company, as_dict=1)
				self.payroll_period_start_date = fiscal_year.year_start_date
				self.payroll_period_end_date = fiscal_year.year_end_date

	def get_year_to_date_period(self):
		if self.payroll_period_start_date and self.payroll_period_end_date:
			period_start_date = self.payroll_period_start_date
			period_end_date = self.payroll_period_end_date
		else:
			# get dates based on fiscal year if no payroll period exists
			fiscal_year = get_fiscal_year(date=self.start_date, company=self.company, as_dict=1)
			period_start_date = fiscal_year.year_start_date
			period_end_date = fiscal_year.year_end_date

		return period_start_date, period_end_date