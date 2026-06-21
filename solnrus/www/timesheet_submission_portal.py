import json

import frappe
from frappe import _
from frappe.utils import flt, getdate


def get_context(context):
	context.no_cache = 1
	context.no_breadcrumbs = True
	context.show_sidebar = False
	context.title = "Timesheet Submission Portal"
	context.body_class = "timesheet-submission-portal"
	context.layout = "full-width"


@frappe.whitelist(allow_guest=True)
def validate_portal_client(email=None, password=None):
	email = (email or "").strip().lower()
	password = password or ""

	if not email or not password:
		return {
			"ok": False,
			"message": _("Email and password are required."),
		}

	client_name = frappe.db.get_value("Timesheet Portal Clients", {"email": email}, "name")
	if not client_name:
		return {
			"ok": False,
			"message": _("Invalid email or password."),
		}

	client = frappe.get_doc("Timesheet Portal Clients", client_name)
	stored_password = client.get_password("password", raise_exception=False)

	if not stored_password or stored_password != password:
		return {
			"ok": False,
			"message": _("Invalid email or password."),
		}

	client_display_name = _get_client_display_name(client)
	employees = _get_assigned_property_employees(client.assigned_property)
	drafts = _get_client_drafts(client.assigned_property, client_display_name)

	return {
		"ok": True,
		"message": _("Login successful."),
		"client": {
			"name": client.name,
			"email": client.email,
			"first_name": client.first_name,
			"last_name": client.last_name,
			"full_name": client_display_name,
			"assigned_property": client.assigned_property,
			"employees": employees,
			"drafts": drafts,
		},
	}


@frappe.whitelist(allow_guest=True)
def save_or_submit_timesheet(client_name=None, from_date=None, to_date=None, rows=None, action="draft", signature=None):
	client_name = (client_name or "").strip()
	if not client_name:
		return {"ok": False, "message": _("Client is missing from request.")}

	action = (action or "draft").strip().lower()
	if action not in {"draft", "submit"}:
		return {"ok": False, "message": _("Invalid action. Use draft or submit.")}

	if not from_date or not to_date:
		return {"ok": False, "message": _("From Date and To Date are required.")}

	start_date = getdate(from_date)
	end_date = getdate(to_date)
	if end_date < start_date:
		return {"ok": False, "message": _("To Date cannot be earlier than From Date.")}

	if not frappe.db.exists("Timesheet Portal Clients", client_name):
		return {"ok": False, "message": _("Invalid client context. Please login again.")}

	client = frappe.get_doc("Timesheet Portal Clients", client_name)
	client_display_name = _get_client_display_name(client)
	assigned_property = client.assigned_property
	if not assigned_property:
		return {"ok": False, "message": _("No assigned property configured for this client.")}

	normalized_rows = _normalize_timesheet_rows(rows)
	if not normalized_rows:
		return {"ok": False, "message": _("Please add at least one employee row to continue.")}

	# One timesheet per client + property + pay period
	doc = _get_or_create_draft_doc(
		assigned_property=assigned_property,
		client_display_name=client_display_name,
		start_date=start_date,
		end_date=end_date,
	)

	overlap_name = _find_overlapping_timesheet(
		assigned_property=assigned_property,
		client_display_name=client_display_name,
		start_date=start_date,
		end_date=end_date,
		exclude_name=doc.name if doc.get("name") else None,
	)
	if overlap_name:
		return {
			"ok": False,
			"message": _("Timesheet is already created for this period. Select another date range."),
		}

	_apply_timesheet_payload(
		doc=doc,
		rows=normalized_rows,
		client=client,
		client_display_name=client_display_name,
		assigned_property=assigned_property,
		start_date=start_date,
		end_date=end_date,
		client_email=client.email,
		action=action,
		signature=signature,
	)

	doc.flags.ignore_permissions = True
	doc.save(ignore_permissions=True)

	if action == "submit" and doc.docstatus == 0:
		doc.flags.ignore_permissions = True
		doc.submit()

	return {
		"ok": True,
		"message": _("Timesheet submitted successfully.") if action == "submit" else _("Timesheet draft saved successfully."),
		"saved_docs": [{"name": doc.name, "docstatus": doc.docstatus, "status": doc.status}],
		"drafts": _get_client_drafts(assigned_property, client_display_name),
	}


def _get_client_display_name(client):
	full_name = (client.full_name or "").strip()
	if full_name:
		return full_name

	computed = " ".join(filter(None, [(client.first_name or "").strip(), (client.last_name or "").strip()])).strip()
	if computed:
		return computed

	return client.email or client.name


def _normalize_timesheet_rows(rows):
	if isinstance(rows, str):
		rows = json.loads(rows)

	if not isinstance(rows, list):
		return []

	normalized = []
	for row in rows:
		if not isinstance(row, dict):
			continue

		employee_name = (row.get("employee") or "").strip()
		week1_regular = flt(row.get("week1Regular") or 0)
		week1_overtime = flt(row.get("week1Overtime") or 0)
		week2_regular = flt(row.get("week2Regular") or 0)
		week2_overtime = flt(row.get("week2Overtime") or 0)

		row_has_hours = any([week1_regular, week1_overtime, week2_regular, week2_overtime])
		if not employee_name and not row_has_hours:
			continue

		if not employee_name and row_has_hours:
			frappe.throw(_("Employee name is required for rows that contain hours."))

		normalized.append(
			{
				"employee_id": (row.get("employee_id") or "").strip(),
				"employee": employee_name,
				"week1Regular": week1_regular,
				"week1Overtime": week1_overtime,
				"week2Regular": week2_regular,
				"week2Overtime": week2_overtime,
			}
		)

	return normalized


def _resolve_employee(row, assigned_property):
	employee_id = (row.get("employee_id") or "").strip()
	employee_name = (row.get("employee") or "").strip()

	if employee_id and frappe.db.exists("Employee", employee_id):
		real_name = frappe.db.get_value("Employee", employee_id, "employee_name")
		return employee_id, real_name or employee_name or employee_id

	if employee_name:
		matched_employee = frappe.db.get_value(
			"Employee",
			{"employee_name": employee_name, "branch": assigned_property, "status": "Active"},
			"name",
		)
		if matched_employee:
			return matched_employee, employee_name

	return "", employee_name


def _get_or_create_draft_doc(assigned_property, client_display_name, start_date, end_date):
	filters = {
		"property": assigned_property,
		"customer_name": client_display_name,
		"timesheet_date": start_date,
		"pay_period_end_date": end_date,
		"docstatus": 0,
	}

	existing_name = frappe.db.get_value("SOLNRUS TIMESHEETS", filters, "name")
	if existing_name:
		return frappe.get_doc("SOLNRUS TIMESHEETS", existing_name)

	return frappe.new_doc("SOLNRUS TIMESHEETS")


def _find_overlapping_timesheet(assigned_property, client_display_name, start_date, end_date, exclude_name=None):
	query = """
		select name
		from `tabSOLNRUS TIMESHEETS`
		where property = %(property)s
		  and customer_name = %(customer_name)s
		  and docstatus < 2
		  and timesheet_date <= %(end_date)s
		  and pay_period_end_date >= %(start_date)s
	"""
	values = {
		"property": assigned_property,
		"customer_name": client_display_name,
		"start_date": start_date,
		"end_date": end_date,
	}

	if exclude_name:
		query += " and name != %(exclude_name)s"
		values["exclude_name"] = exclude_name

	query += " order by modified desc limit 1"

	rows = frappe.db.sql(query, values=values, as_dict=True)
	if not rows:
		return None

	return rows[0].name


def _apply_timesheet_payload(
	doc,
	rows,
	client,
	client_display_name,
	assigned_property,
	start_date,
	end_date,
	action,
	signature,
	client_email=None,
):
	doc.property = assigned_property
	doc.customer_name = client_display_name
	doc.timesheet_date = start_date
	doc.pay_period_end_date = end_date
	doc.status = "Submitted" if action == "submit" else "Draft"
	doc.client_email = (client_email or client.email or "").strip()

	address = frappe.db.get_value("Branch", assigned_property, "custom_assigned_property_working_address")
	if address:
		doc.address = address

	# Aggregate totals across all employee rows
	total_w1_regular = sum(flt(r.get("week1Regular")) for r in rows)
	total_w1_overtime = sum(flt(r.get("week1Overtime")) for r in rows)
	total_w2_regular = sum(flt(r.get("week2Regular")) for r in rows)
	total_w2_overtime = sum(flt(r.get("week2Overtime")) for r in rows)

	doc.total_regular_hours = str(total_w1_regular)
	doc.total_overtime_hours = str(total_w1_overtime)
	doc.total_regular_hours_copy = str(total_w2_regular)
	doc.total_overtime_hours_copy = str(total_w2_overtime)
	doc.week = "Second" if total_w2_regular or total_w2_overtime else "First"

	# Rebuild child table – one row per employee
	doc.table_lhnf = []

	for row in rows:
		employee_id, employee_name = _resolve_employee(row, assigned_property)
		week1_regular = flt(row.get("week1Regular"))
		week1_overtime = flt(row.get("week1Overtime"))
		week2_regular = flt(row.get("week2Regular"))
		week2_overtime = flt(row.get("week2Overtime"))

		doc.append(
			"table_lhnf",
			{
				"employee_id": employee_id or None,
				"employee_name": employee_name,
				"week_1_regular_hours": str(week1_regular),
				"week_1_overtime_hours": str(week1_overtime),
				"week_2_regular_hours": str(week2_regular),
				"week_2_overtime_hours": str(week2_overtime),
			},
		)

	if action == "submit" and signature:
		doc.signature = signature


def _get_assigned_property_employees(assigned_property):
	if not assigned_property:
		return []

	employee_rows = frappe.get_all(
		"Employee",
		filters={"branch": assigned_property, "status": "Active"},
		fields=["name", "employee_name"],
		order_by="employee_name asc",
	)

	return [
		{
			"employee_id": row.name,
			"employee_name": row.employee_name or row.name,
		}
		for row in employee_rows
	]


def _get_client_drafts(assigned_property, client_display_name=None):
	if not assigned_property:
		return []

	filters = {"property": assigned_property, "docstatus": 0}
	if client_display_name:
		filters["customer_name"] = client_display_name

	draft_rows = frappe.get_all(
		"SOLNRUS TIMESHEETS",
		filters=filters,
		fields=["name", "timesheet_date", "pay_period_end_date", "modified", "status"],
		order_by="modified desc",
		limit_page_length=10,
	)

	return [
		{
			"name": row.name,
			"timesheet_date": row.timesheet_date,
			"pay_period_end_date": row.pay_period_end_date,
			"modified": row.modified,
			"status": row.status,
		}
		for row in draft_rows
	]


@frappe.whitelist(allow_guest=True)
def load_draft_timesheet(timesheet_name=None):
	timesheet_name = (timesheet_name or "").strip()
	if not timesheet_name:
		return {"ok": False, "message": _("Timesheet name is required.")}

	if not frappe.db.exists("SOLNRUS TIMESHEETS", timesheet_name):
		return {"ok": False, "message": _("Timesheet not found.")}

	doc = frappe.get_doc("SOLNRUS TIMESHEETS", timesheet_name)

	if doc.docstatus != 0:
		return {"ok": False, "message": _("Only draft timesheets can be edited.")}

	# Map child table rows to frontend format
	rows = []
	for child in doc.get("table_lhnf", []):
		rows.append(
			{
				"employee_id": child.employee_id or "",
				"employee": child.employee_name or "",
				"week1Regular": flt(child.week_1_regular_hours or 0),
				"week1Overtime": flt(child.week_1_overtime_hours or 0),
				"week2Regular": flt(child.week_2_regular_hours or 0),
				"week2Overtime": flt(child.week_2_overtime_hours or 0),
			}
		)

	return {
		"ok": True,
		"timesheet": {
			"name": doc.name,
			"from_date": str(doc.timesheet_date) if doc.timesheet_date else "",
			"to_date": str(doc.pay_period_end_date) if doc.pay_period_end_date else "",
			"rows": rows,
		},
	}
