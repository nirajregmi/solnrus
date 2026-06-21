import frappe


def _sync_employee_onboarding(doc):
    if doc.flags.get("from_onboarding_sync"):
        return

    onboarding_name = frappe.db.exists("Employee Onboardings", {"employee": doc.name})

    if onboarding_name:
        onboarding = frappe.get_doc("Employee Onboardings", onboarding_name)
    else:
        onboarding = frappe.new_doc("Employee Onboardings")
        onboarding.employee = doc.name

    # Use safe reads so Employee save does not fail when optional/custom fields are absent.
    field_map = {
        "legal_name":"employee_name",
        "address": "current_address",
        "contact": "cell_number",
        "emergency_contact": "person_to_be_contacted",
        "custom_emergency_contact_number":"emergency_phone_number",
        "custom_contact_email_address": "prefered_email",
        "custom_emergency_contact_email_address": "custom_emergency_contact_email_address",
        "date_of_birth": "date_of_birth",
    }
    for onboarding_field, employee_field in field_map.items():
        if onboarding.meta.has_field(onboarding_field):
            onboarding.set(onboarding_field, doc.get(employee_field))

    # Skip mandatory validation for integration-style sync.
    onboarding.flags.ignore_mandatory = True

    if onboarding_name:
        onboarding.save(ignore_permissions=True)
    else:
        onboarding.insert(ignore_permissions=True)


def _sync_employee_from_onboarding(doc):
    if doc.flags.get("from_employee_sync"):
        return

    if not doc.get("employee"):
        return

    if not frappe.db.exists("Employee", doc.employee):
        return

    employee = frappe.get_doc("Employee", doc.employee)

    # Keep reverse mapping aligned with _sync_employee_onboarding.
    field_map = {
        "legal_name": "employee_name",
        "address": "current_address",
        "contact": "cell_number",
        "emergency_contact": "person_to_be_contacted",
        "custom_emergency_contact_number": "custom_emergency_contact_number",
        "custom_contact_email_address": "custom_contact_email_address",
        "custom_emergency_contact_email_address": "custom_emergency_contact_email_address",
        "date_of_birth": "date_of_birth",
    }

    for onboarding_field, employee_field in field_map.items():
        if employee.meta.has_field(employee_field):
            employee.set(employee_field, doc.get(onboarding_field))

    employee.flags.from_onboarding_sync = True
    employee.save(ignore_permissions=True)


def create_employee_onboarding(doc, method):
    _sync_employee_onboarding(doc)


def update_employee_onboarding(doc, method):
    _sync_employee_onboarding(doc)


def update_employee_from_onboarding(doc, method):
    _sync_employee_from_onboarding(doc)
