import frappe
from frappe import _
import openpyxl
from openpyxl.styles import Font, Alignment, PatternFill
from openpyxl.utils import get_column_letter
import io


@frappe.whitelist()
def download_paystub_template(branch=None):
	"""
	Generate and download Excel template for paystubs with employee data from selected branch
	
	Args:
		branch: Branch name to filter employees
	
	Returns:
		Excel file with prefilled employee data
	"""
	
	# Create a new workbook
	wb = openpyxl.Workbook()
	ws = wb.active
	ws.title = "Paystub Template"
	
	# Define headers
	headers = [
		"Employee",
		"Employee Name",
		"Posting Date",
		"Paystub Start Date",
		"Paystub End Date",
		"Payroll Frequency",
		"Component (Earnings)",
		"Hours (Earnings)",
		"Rate (USD) (Earnings)",
		"Component (Deductions)",
		"Amount (USD) (Deductions)"
	]
	
	# Style for headers
	header_fill = PatternFill(start_color="4F81BD", end_color="4F81BD", fill_type="solid")
	header_font = Font(bold=True, color="FFFFFF", size=11)
	header_alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
	
	# Write headers
	for col_num, header in enumerate(headers, 1):
		cell = ws.cell(row=1, column=col_num)
		cell.value = header
		cell.fill = header_fill
		cell.font = header_font
		cell.alignment = header_alignment
	
	# Adjust column widths
	column_widths = [15, 15, 18, 18, 25, 18, 22, 18, 22, 22, 25]
	for col_num, width in enumerate(column_widths, 1):
		ws.column_dimensions[get_column_letter(col_num)].width = width
	
	# Fetch employees based on branch
	employees = []
	if branch:
		employees = frappe.get_all(
			"Employee",
			filters={"branch": branch, "status": "Active"},
			fields=["name", "employee_name"],
			order_by="name"
		)
	
	# Populate employee data in rows
	if employees:
		for row_num, emp in enumerate(employees, 2):  # Start from row 2
			ws.cell(row=row_num, column=1).value = emp.name  # Employee ID
			ws.cell(row=row_num, column=2).value = emp.employee_name  # Employee Name
			
			# Apply basic alignment for data rows
			for col in range(1, len(headers) + 1):
				ws.cell(row=row_num, column=col).alignment = Alignment(vertical="top")
	else:
		# Add at least one empty row for template
		for col in range(1, len(headers) + 1):
			ws.cell(row=2, column=col).value = ""
	
	# Freeze the header row
	ws.freeze_panes = "A2"
	
	# Save to BytesIO object
	output = io.BytesIO()
	wb.save(output)
	output.seek(0)
	
	# Get the binary data
	file_data = output.getvalue()
	
	# Generate filename
	filename = f"Paystub_Template_{branch if branch else 'All'}.xlsx"
	
	# Send the file to the client using Frappe's response object
	frappe.response['filename'] = filename
	frappe.response['filecontent'] = file_data
	frappe.response['type'] = 'binary'
