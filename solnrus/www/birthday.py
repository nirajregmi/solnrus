import frappe
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired

EXPIRY_SECONDS = 86400


def get_serializer():
    secret = frappe.local.conf.encryption_key
    return URLSafeTimedSerializer(secret)


def get_context(context):
    # Block direct access completely
    token = frappe.form_dict.get("token")
    if not token:
        frappe.local.flags.redirect_location = "/404"
        raise frappe.Redirect

    serializer = get_serializer()

    try:
        data = serializer.loads(
            token,
            max_age=EXPIRY_SECONDS
        )

    except SignatureExpired:
        frappe.local.flags.redirect_location = "/404"
        raise frappe.Redirect

    except BadSignature:
        frappe.local.flags.redirect_location = "/404"
        raise frappe.Redirect

    employee = frappe.get_doc("Employee", data["employee"])

    context.employee_name = employee.employee_name