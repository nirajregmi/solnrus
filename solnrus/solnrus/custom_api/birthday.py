import frappe
from frappe.utils import nowdate, get_url
from itsdangerous import URLSafeTimedSerializer

EXPIRY_SECONDS = 86400  # 24 hours


def get_serializer():
    """
    Use site encryption key for signing.
    """
    secret = frappe.local.conf.encryption_key
    return URLSafeTimedSerializer(secret)


def send_today_birthday_emails():
    today = nowdate()

    employees = frappe.db.sql("""
        SELECT name, employee_name, prefered_email
        FROM `tabEmployee`
        WHERE
            DAY(date_of_birth) = DAY(%s)
            AND MONTH(date_of_birth) = MONTH(%s)
            AND status = 'Active'
    """, (today, today), as_dict=True)

    for emp in employees:
        if emp.prefered_email:
            send_birthday_email(emp)


def send_birthday_email(emp):
    serializer = get_serializer()

    token = serializer.dumps({
        "employee": emp.name
    })

    link = f"{get_url()}/birthday?token={token}"

    html = f"""
    <div style="text-align:center;font-family:sans-serif">
        <h1>🎉 Happy Birthday {emp.employee_name}! 🎂</h1>

        <p>Wishing you a wonderful day filled with happiness.</p>

        <a href="{link}"
           style="
            background:#808080;
            padding:14px 28px;
            color:white;
            text-decoration:none;
            border-radius:8px;
            font-size:18px;">
            Open Your Birthday Card 🎁
        </a>
    </div>
    """

    frappe.sendmail(
        recipients=emp.prefered_email,
        subject=f"Happy Birthday {emp.employee_name} 🎉",
        message=html
    )