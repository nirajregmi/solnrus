import frappe
from frappe import _
from frappe.utils import get_url


def prevent_default_welcome_email(doc, method=None):
	# Only for new users
	if not doc.flags.in_insert:
		return
	if not doc.send_welcome_email:
		return
	# Skip for standard users
	from frappe import STANDARD_USERS
	if doc.name in STANDARD_USERS:
		return
	# Prevent the default Frappe welcome email from being sent
	doc.flags.no_welcome_mail = True


def send_hr_portal_welcome_email(doc, method=None):
	# Send email for new users with send_welcome_email enabled
	if not doc.send_welcome_email:
		return
	# Skip for standard users
	from frappe import STANDARD_USERS
	if doc.name in STANDARD_USERS:
		return
	# Generate password reset link
	try:
		from frappe.utils.data import sha256_hash
		from frappe.utils import now_datetime, get_formatted_email
		
		key = frappe.generate_hash()
		hashed_key = sha256_hash(key)
		frappe.db.set_value("User", doc.name, "reset_password_key", hashed_key)
		frappe.db.set_value("User", doc.name, "last_reset_password_key_generated_on", now_datetime())
		link = get_url("/update-password?key=" + key, allow_header_override=False)
		first_name = doc.first_name or doc.last_name or "User"
		
		html_content = """
		<html>
		<head>
			<meta charset="UTF-8">
			<style>
				body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
				.container {{ max-width: 600px; margin: 0 auto; padding: 20px; background-color: #f9f9f9; }}
				.header {{ background-color: #2c5282; color: white; padding: 20px; text-align: center; border-radius: 4px 4px 0 0; }}
				.content {{ background-color: white; padding: 20px; border-radius: 0 0 4px 4px; }}
				.cta-button {{ display: inline-block; background-color: #2c5282; color: white !important; padding: 12px 30px; text-decoration: none; border-radius: 4px; margin: 20px 0; font-weight: bold; }}
				.step {{ margin-bottom: 15px; padding-left: 25px; position: relative; }}
				.step-number {{ position: absolute; left: 0; background-color: #2c5282; color: white; width: 20px; height: 20px; border-radius: 50%; text-align: center; line-height: 20px; font-size: 12px; font-weight: bold; }}
			</style>
		</head>
		<body>
			<div class="container">
				<div class="header"><h1>Welcome to SOLNRUS HR & Payroll Portal</h1></div>
				<div class="content">
					<p>Dear {first_name},</p>
					<p>Welcome to SOLNRUS HR & Payroll Portal.</p>
					<p>Your account has been created. To get started, please set your password using the link below.</p>
					<p style="text-align: center;"><a href="{link}" class="cta-button">Reset Your Password</a></p>
					<p>This link will expire 24 hours after receiving this email.</p>
                    
					<div>
						<div class="step"><div class="step-number">1</div><p><strong>Complete your personal profile</strong></p></div>
						<div class="step"><div class="step-number">2</div><p><strong>Review and submit your information</strong></p></div>
						<div class="step"><div class="step-number">3</div><p><strong>Sign your onboarding documents</strong></p></div>
					</div>
					<p>If you have any questions or did not expect this email, please contact support.</p>
				</div>
			</div>
		</body>
		</html>
		""".format(first_name=first_name, link=link)
		
		sender = (frappe.session.user not in STANDARD_USERS and get_formatted_email(frappe.session.user)) or None
		subject = _("Welcome to SOLNRUS HR & Payroll Portal")
		frappe.sendmail(
			recipients=doc.email,
			sender=sender,
			subject=subject,
			message=html_content,
			header=[subject, "green"],
			delayed=True,
			retry=3,
		)
	except Exception as e:
		frappe.log_error(
			f"Error sending HR Portal welcome email to {doc.email}: {str(e)}",
			title="HR Portal Welcome Email Error"
		)
