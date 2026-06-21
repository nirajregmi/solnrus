import frappe
import random


USED_PROVERBS_CACHE_KEY = "solnrus_daily_motivation_used_proverbs"


def get_non_repeating_proverb(proverbs):
  """Return a proverb not yet used; reset after full cycle."""
  raw_used_proverbs = frappe.cache().get_value(USED_PROVERBS_CACHE_KEY)
  used_proverbs = frappe.parse_json(raw_used_proverbs) if raw_used_proverbs else []

  if not isinstance(used_proverbs, list):
    used_proverbs = []

  # Keep only entries that still exist in the source file.
  used_proverbs = [item for item in used_proverbs if item in proverbs]
  unused_proverbs = [item for item in proverbs if item not in used_proverbs]

  if not unused_proverbs:
    used_proverbs = []
    unused_proverbs = proverbs[:]

  proverb = random.choice(unused_proverbs)
  used_proverbs.append(proverb)
  frappe.cache().set_value(USED_PROVERBS_CACHE_KEY, frappe.as_json(used_proverbs))
  return proverb


def get_random_quote():
    """Fetch a random proverb from local file with fallback."""
    try:
        proverb_file = frappe.get_app_path(
            "solnrus", "solnrus", "custom_api", "jamaican_proverbs_only.txt"
        )

        with open(proverb_file, "r", encoding="utf-8") as file:
            proverbs = [line.strip() for line in file if line.strip()]

        if not proverbs:
            raise ValueError("No proverbs found in jamaican_proverbs_only.txt")

        proverb = get_non_repeating_proverb(proverbs)

        return {
            "quote": proverb,
            "author": "Jamaican Proverb",
        }

    except Exception:
        # Fallback quote if file is missing or empty.
        return {
            "quote": "Every mickle mek a muckle.",
            "author": "Jamaican Proverb",
        }


def get_active_employee_emails():
    """Fetch all active employee emails"""
    employees = frappe.get_all(
        "Employee",
        filters={"status": "Active"},
        fields=["prefered_email"]
    )

    emails = []
    for emp in employees:
        if emp.prefered_email:
            emails.append(emp.prefered_email)

    return emails


def build_email_template(quote_text, author):
    portal_url = frappe.utils.get_url()

    logo_url = f"{portal_url}/files/1000029520.png"

    return f"""
<table width="100%" cellpadding="0" cellspacing="0" border="0"
       style="margin:0;padding:0;background:#667eea;font-family:Arial,Helvetica,sans-serif;">
  <tr>
    <td align="center" style="padding:40px 15px;">

      <!-- Main Card -->
      <table width="650" cellpadding="0" cellspacing="0" border="0"
             style="background:#ffffff;border-radius:18px;">
        
        <!-- Logo -->
        <tr>
          <td align="center" style="padding-top:40px;padding-bottom:10px;">
            <img src="{logo_url}"
                 width="90"
                 style="display:block;">
          </td>
        </tr>

        <!-- Heading -->
        <tr>
          <td align="center"
              style="font-size:14px;letter-spacing:2px;color:#888;
                     text-transform:uppercase;padding-bottom:10px;">
            Wisdom Of the Day
          </td>
        </tr>

        <!-- Quote -->
        <tr>
          <td align="center"
              style="padding:10px 40px;
                     font-size:26px;
                     line-height:1.6;
                     color:#333;
                     font-weight:600;">
            “{quote_text}”
          </td>
        </tr>

        <!-- Author -->
        <tr>
          <td align="center"
              style="padding-top:20px;
                     font-size:18px;
                     color:#764ba2;
                     font-weight:bold;">
            — {author}
          </td>
        </tr>

        <!-- Button -->
        <tr>
          <td align="center" style="padding:35px 0 45px 0;">
            <table cellpadding="0" cellspacing="0" border="0">
              <tr>
                <td align="center"
                    style="background:#764ba2;
                           padding:14px 28px;
                           border-radius:30px;
                           color:white;
                           font-size:15px;
                           font-weight:bold;">
                  We are SOLNRUS Family
                </td>
              </tr>
            </table>
          </td>
        </tr>

      </table>

      <!-- Footer -->
      <table width="650" cellpadding="0" cellspacing="0" border="0">
        <tr>
          <td align="center"
              style="color:white;
                     padding-top:20px;
                     font-size:13px;">
            Keep learning • Keep growing • Keep achieving
          </td>
        </tr>
      </table>

    </td>
  </tr>
</table>
"""


def send_daily_motivation():


    quote_data = get_random_quote()
    recipients = get_active_employee_emails()

    if not recipients:
        frappe.log_error("No employee emails found", "Daily Motivation")
        return

    message = build_email_template(
        quote_data["quote"],
        quote_data["author"]
    )

    frappe.sendmail(
        recipients=recipients,
        subject="Wisdom Of the Day",
        message=message
    )