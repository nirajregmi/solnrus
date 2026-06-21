import frappe


def _is_missing(value):
    if value is None:
        return True
    if isinstance(value, str) and not value.strip():
        return True
    return False


@frappe.whitelist()
def check_employee_onboarding():
    user = frappe.session.user

    if not user or user == "Guest":
        return {"missing": False}

    employee_id = frappe.db.get_value("Employee", {"user_id": user}, "name")
    if not employee_id:
        return {"missing": False}

    required_fields = [
        "address",
        "contact",
        "emergency_contact",
        "custom_emergency_contact_number",
        "custom_contact_email_address",
        "custom_emergency_contact_email_address",
        "date_of_birth",
    ]

    fields_to_fetch = ["name", *required_fields]
    doc = frappe.db.get_value(
        "Employee Onboardings",
        {"employee": employee_id},
        fields_to_fetch,
        as_dict=True,
    )

    if not doc:
        return {"missing": False}

    labels = {
        "address": "Address",
        "contact": "Contact",
        "emergency_contact": "Emergency Contact",
        "custom_emergency_contact_number": "Emergency Contact Number",
        "custom_contact_email_address": "Contact Email Address",
        "custom_emergency_contact_email_address": "Emergency Contact Email Address",
        "date_of_birth": "Date of Birth",
    }
    missing_fields = [labels[f] for f in required_fields if _is_missing(doc.get(f))]

    return {
        "missing": bool(missing_fields),
        "docname": doc.name,
        "employee": employee_id,
        "missing_fields": missing_fields,
    }