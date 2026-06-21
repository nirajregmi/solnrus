app_name = "solnrus"
app_title = "Solnrus"
app_publisher = "Neeraj Regmi"
app_description = "Custom App for Solnrus"
app_email = "nirajregmi13@gmail.com"
app_license = "mit"

doc_events = {
    "Employee": {
        "after_insert": "solnrus.solnrus.employee_onboarding.create_employee_onboarding",
        "on_update": "solnrus.solnrus.employee_onboarding.update_employee_onboarding"
    },
    "Employee Onboardings": {
        "on_update": "solnrus.solnrus.employee_onboarding.update_employee_from_onboarding"
    },
    "Salary Slip": {
        "before_insert": "solnrus.solnrus.salary_slip.get_overtime_hours"
    },
    "User": {
        "before_save": [
            "solnrus.custom_api.user.prevent_default_welcome_email",
        ],
        "after_insert": [
            "solnrus.custom_api.user.send_hr_portal_welcome_email",
            "solnrus.solnrus.custom_api.layout.create_user_layout",
            "solnrus.solnrus.custom_api.restrict_user.user_permission",
        ]
    },
    "Interview": {
        "before_save": "solnrus.custom_api.job_applicant.capture_previous_applicant",
        "after_insert": [
            "solnrus.solnrus.custom_api.interview.send_interview_created_email",
            "solnrus.custom_api.job_applicant.handle_interview_change",
        ],
        "on_update": "solnrus.custom_api.job_applicant.handle_interview_update",
        "on_submit": "solnrus.custom_api.job_applicant.handle_interview_change",
        "on_update_after_submit": "solnrus.custom_api.job_applicant.handle_interview_change",
        "on_cancel": "solnrus.custom_api.job_applicant.handle_interview_change",
        "after_delete": "solnrus.custom_api.job_applicant.handle_interview_delete",
    },
    "Job Applicant": {
        "after_insert": "solnrus.custom_api.job_applicant.handle_applicant_update",
        "on_update": "solnrus.custom_api.job_applicant.handle_applicant_update",
    }
}

# Apps
# ------------------

# required_apps = []

# Each item in the list will be shown as an app in the apps page
# add_to_apps_screen = [
# 	{
# 		"name": "solnrus",
# 		"logo": "/assets/solnrus/logo.png",
# 		"title": "Solnrus",
# 		"route": "/solnrus",
# 		"has_permission": "solnrus.api.permission.has_app_permission"
# 	}
# ]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/solnrus/css/solnrus.css"
app_include_js = "/assets/solnrus/js/desktop_override.js?v=1.0.0"

# include js, css files in header of web template
# web_include_css = "/assets/solnrus/css/solnrus.css"
# web_include_js = "/assets/solnrus/js/solnrus.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "solnrus/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
doctype_js = {
    "Job Applicant": "public/js/job_applicant.js",
    "Interview": "public/js/interview.js",
}
# doctype_list_js = {"Job Applicant" : "public/js/job_applicant_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "solnrus/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# Jinja
# ----------

# add methods and filters to jinja environment
# jinja = {
# 	"methods": "solnrus.utils.jinja_methods",
# 	"filters": "solnrus.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "solnrus.install.before_install"
# after_install = "solnrus.install.after_install"

# Uninstallation
# ------------

# before_uninstall = "solnrus.uninstall.before_uninstall"
# after_uninstall = "solnrus.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "solnrus.utils.before_app_install"
# after_app_install = "solnrus.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "solnrus.utils.before_app_uninstall"
# after_app_uninstall = "solnrus.utils.after_app_uninstall"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "solnrus.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
# has_permission = {
# 	"Event": "frappe.desk.doctype.event.event.has_permission",
# }

# DocType Class
# ---------------
# Override standard doctype classes

# override_doctype_class = {
# 	"ToDo": "custom_app.overrides.CustomToDo"
# }

# Document Events
# ---------------
# Hook on document methods and events

# doc_events = {
# 	"*": {
# 		"on_update": "method",
# 		"on_cancel": "method",
# 		"on_trash": "method"
# 	}
# }

# Scheduled Tasks
# ---------------

scheduler_events = {
    "daily": [
		"solnrus.solnrus.custom_api.birthday.send_today_birthday_emails",
    ],
    "cron": {
        "0 9 * * 1,5": [
            "solnrus.solnrus.custom_api.daily_motivation.send_daily_motivation"
        ]
    },
}
# scheduler_events = {
# 	"all": [
# 		"solnrus.tasks.all"
# 	],
# 	"daily": [
# 		"solnrus.tasks.daily"
# 	],
# 	"hourly": [
# 		"solnrus.tasks.hourly"
# 	],
# 	"weekly": [
# 		"solnrus.tasks.weekly"
# 	],
# 	"monthly": [
# 		"solnrus.tasks.monthly"
# 	],
# }

# Testing
# -------

# before_tests = "solnrus.install.before_tests"

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "solnrus.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "solnrus.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["solnrus.utils.before_request"]
# after_request = ["solnrus.utils.after_request"]

# Job Events
# ----------
# before_job = ["solnrus.utils.before_job"]
# after_job = ["solnrus.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"solnrus.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# Translation
# ------------
# List of apps whose translatable strings should be excluded from this app's translations.
# ignore_translatable_strings_from = []