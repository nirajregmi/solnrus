import json
from datetime import datetime, timedelta
from urllib.parse import urlencode

import frappe
import requests
from frappe import _
from frappe.utils import format_date, format_time, get_datetime, get_system_timezone, get_url, now_datetime

from hrms.hr.doctype.interview_feedback.interview_feedback import get_applicable_interviewers


def send_interview_created_email(doc, method=None):
    if doc.doctype != "Interview":
        return

    recipients, cc, applicant_name = _get_interview_email_recipients(doc)
    if not recipients:
        return

    company_name, logo_url = _get_company_branding(doc)
    zoom_meeting_link = _ensure_zoom_meeting_link(doc)
    meeting_link = zoom_meeting_link
    start_datetime = _get_interview_start(doc)
    duration_minutes = _get_interview_duration(doc)
    end_datetime = start_datetime + timedelta(minutes=duration_minutes)

    calendar_links = _build_calendar_links(
        interview=doc,
        start_datetime=start_datetime,
        end_datetime=end_datetime,
        meeting_link=meeting_link,
        company_name=company_name,
    )

    context = {
        "applicant_name": applicant_name,
        "company_name": company_name,
        "interview_name": doc.name,
        "interview_round": doc.interview_round,
        "scheduled_on": format_date(doc.scheduled_on) if doc.scheduled_on else _("TBD"),
        "from_time": format_time(doc.from_time) if doc.from_time else _("TBD"),
        "to_time": format_time(doc.to_time) if doc.to_time else _("TBD"),
        "timezone": get_system_timezone(),
        "meeting_link": meeting_link,
        "zoom_meeting_link": zoom_meeting_link,
        "google_calendar_link": calendar_links.get("google"),
        "outlook_calendar_link": calendar_links.get("outlook"),
        "logo_url": logo_url,
    }

    subject = _("Interview Scheduled: {0} ({1})").format(doc.interview_round or doc.name, context["scheduled_on"])

    frappe.sendmail(
        recipients=recipients,
        cc=cc or None,
        subject=subject,
        message=_render_interview_email_template(context),
        attachments=[
            {
                "fname": f"Interview-{doc.name}.ics",
                "fcontent": _build_ics_content(doc, start_datetime, end_datetime, meeting_link),
            }
        ],
        delayed=False,
    )


def _ensure_zoom_meeting_link(interview):
    meeting_link = (interview.get("custom_zoom_meeting_link") or "").strip()
    if meeting_link:
        return meeting_link

    created = create_zoom_meeting_link(interview.name)
    meeting_link = ((created or {}).get("join_url") or "").strip() if isinstance(created, dict) else ""

    if not meeting_link:
        frappe.throw(_("Zoom meeting link could not be created for interview {0}.").format(interview.name))

    interview.set("custom_zoom_meeting_link", meeting_link)
    return meeting_link


@frappe.whitelist(allow_guest=True)
def join_interview_meeting(interview_name: str):
    if not interview_name:
        return _oauth_response_page(
            _("Meeting is not started yet"),
            _("Meeting is not started yet."),
            success=False,
        )

    interview = frappe.get_doc("Interview", interview_name)
    meeting_link = (interview.get("custom_zoom_meeting_link") or "").strip()

    if not meeting_link:
        return _oauth_response_page(
            _("Meeting Link Unavailable"),
            _("Meeting link is not available yet. Please contact HR."),
            success=False,
        )

    start_datetime = _get_interview_start(interview)
    allow_join_from = start_datetime - timedelta(minutes=5)

    if now_datetime() < allow_join_from:
        return _oauth_response_page(
            _("Meeting is not started yet"),
            _("Meeting is not started yet. You can join from {0} {1} ({2}).").format(
                format_date(interview.scheduled_on),
                format_time(allow_join_from.time()),
                get_system_timezone(),
            ),
            success=False,
        )

    normalized_link = meeting_link if meeting_link.lower().startswith(("http://", "https://")) else f"https://{meeting_link}"
    frappe.local.response["type"] = "redirect"
    frappe.local.response["location"] = normalized_link


def _get_interview_email_recipients(interview):
    recipients = []
    cc = []

    applicant_name = _("Candidate")
    if interview.job_applicant:
        applicant = frappe.db.get_value(
            "Job Applicant",
            interview.job_applicant,
            ["email_id", "applicant_name"],
            as_dict=True,
        )
        if applicant:
            if applicant.get("email_id"):
                recipients.append(applicant.get("email_id"))
            if applicant.get("applicant_name"):
                applicant_name = applicant.get("applicant_name")

    for row in interview.get("interview_details") or []:
        interviewer = row.get("interviewer")
        if not interviewer:
            continue

        user_email = frappe.db.get_value("User", interviewer, "email")
        if user_email:
            cc.append(user_email)

    recipients = list(dict.fromkeys(recipients))
    cc = [email for email in dict.fromkeys(cc) if email not in recipients]

    if not recipients and cc:
        recipients = cc
        cc = []

    return recipients, cc, applicant_name


def _get_company_branding(interview):
    company_name = frappe.defaults.get_global_default("company")

    if interview.get("job_opening"):
        company_name = frappe.db.get_value("Job Opening", interview.job_opening, "company") or company_name

    logo = None
    if company_name:
        logo = frappe.db.get_value("Company", company_name, "company_logo")

    if not logo:
        logo = frappe.db.get_single_value("Website Settings", "app_logo")

    logo_url = ""
    if logo:
        logo_url = get_url(logo) if str(logo).startswith("/") else str(logo)

    return company_name or _("Our Company"), logo_url


def _build_calendar_links(interview, start_datetime, end_datetime, meeting_link, company_name):
    interview_title = _("Interview - {0}").format(interview.interview_round or interview.name)
    description = _(
        "Interview ID: {0}\nMeeting Link: {1}\nPlease join 5 minutes before the scheduled time."
    ).format(interview.name, meeting_link or _("Will be shared separately"))

    google_params = {
        "action": "TEMPLATE",
        "text": interview_title,
        "dates": f"{start_datetime.strftime('%Y%m%dT%H%M%S')}/{end_datetime.strftime('%Y%m%dT%H%M%S')}",
        "details": description,
        "location": meeting_link or company_name,
        "ctz": get_system_timezone(),
    }

    outlook_params = {
        "path": "/calendar/action/compose",
        "rru": "addevent",
        "subject": interview_title,
        "startdt": start_datetime.isoformat(),
        "enddt": end_datetime.isoformat(),
        "body": description,
        "location": meeting_link or company_name,
    }

    return {
        "google": f"https://calendar.google.com/calendar/render?{urlencode(google_params)}",
        "outlook": f"https://outlook.office.com/calendar/0/deeplink/compose?{urlencode(outlook_params)}",
    }


def _build_ics_content(interview, start_datetime, end_datetime, meeting_link):
    timezone = get_system_timezone()
    domain = frappe.local.site or "localhost"
    uid = f"{interview.name}@{domain}"
    now_stamp = now_datetime().strftime("%Y%m%dT%H%M%S")

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//SOLNRUS//Interview Scheduler//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:REQUEST",
        "BEGIN:VEVENT",
        f"UID:{uid}",
        f"DTSTAMP:{now_stamp}",
        f"DTSTART;TZID={timezone}:{start_datetime.strftime('%Y%m%dT%H%M%S')}",
        f"DTEND;TZID={timezone}:{end_datetime.strftime('%Y%m%dT%H%M%S')}",
        f"SUMMARY:Interview - {interview.interview_round or interview.name}",
        f"DESCRIPTION:Interview ID: {interview.name}\\nMeeting Link: {meeting_link or 'Will be shared separately'}",
        f"LOCATION:{meeting_link or 'Online'}",
        "STATUS:CONFIRMED",
        "SEQUENCE:0",
        "END:VEVENT",
        "END:VCALENDAR",
    ]

    return "\r\n".join(lines)


def _get_next_zoom_account():
    """Pick the Zoom Account mapped to the current logged-in user."""
    settings = frappe.get_doc("Zoom Setting")
    accounts = settings.get("zoom_accounts") or []

    if not accounts:
        frappe.throw(
            _("No Zoom accounts configured. Please add at least one account in Zoom Setting.")
        )

    current_user = frappe.session.user

    # Find the account mapped to the current user
    chosen = None
    for account in accounts:
        if account.get("user") == current_user:
            chosen = account
            break

    # If current user is Administrator or no mapping found, fall back to first account
    if not chosen and current_user == "Administrator":
        chosen = accounts[0]

    if not chosen:
        frappe.throw(
            _("No Zoom account is mapped to your user ({0}). Please ask an admin to map your account in Zoom Setting.").format(
                current_user
            )
        )

    client_id = (chosen.get("client_id") or "").strip()
    client_secret = (chosen.get("client_secret") or "").strip()
    account_id = (chosen.get("account_id") or "").strip()

    if not client_id or not client_secret or not account_id:
        frappe.throw(
            _("Zoom Account for '{0}' is incomplete. Please set Client ID, Client Secret and Account ID.").format(
                chosen.get("user") or chosen.name
            )
        )

    return {
        "client_id": client_id,
        "client_secret": client_secret,
        "account_id": account_id,
        "row_name": chosen.name,
        "user": chosen.get("user") or "",
    }


def _mark_zoom_account_used(row_name):
    """Update the last_used timestamp on the chosen Zoom Account child row."""
    frappe.db.set_value("Zoom Accounts", row_name, "last_used", now_datetime(), update_modified=False)


def _render_interview_email_template(context):
    logo_block = ""
    if context.get("logo_url"):
        logo_block = (
            f"<img src=\"{context['logo_url']}\" alt=\"{context['company_name']}\" "
            "style=\"max-height:56px; width:auto; display:block; margin:0 auto 16px auto;\">"
        )

    meeting_link_block = (
        f"<a href=\"{context['meeting_link']}\" "
        "style=\"display:inline-block; padding:12px 20px; background:#1f4fff; color:#ffffff; text-decoration:none; "
        "border-radius:8px; font-weight:600; margin-top:8px;\">Join Meeting</a>"
        if context.get("meeting_link")
        else "<div style=\"color:#6b7280; font-size:14px; margin-top:8px;\">Meeting link will be shared shortly.</div>"
    )

    return f"""
    <div style="background:#f5f7fb; padding:24px; font-family:Arial,Helvetica,sans-serif; color:#111827;">
      <div style="max-width:640px; margin:0 auto; background:#ffffff; border-radius:12px; padding:28px; border:1px solid #e5e7eb;">
        {logo_block}
        <h2 style="margin:0 0 10px 0; font-size:24px; color:#111827; text-align:center;">Interview Invitation</h2>
        <p style="margin:0 0 18px 0; font-size:15px; color:#374151; text-align:center;">{context['company_name']}</p>

        <p style="font-size:15px; margin:0 0 14px 0;">Hi {context['applicant_name']},</p>
        <p style="font-size:15px; margin:0 0 18px 0; line-height:1.6;">
          You are invited to attend your interview. Please find the schedule and meeting details below.
        </p>

        <div style="background:#f9fafb; border:1px solid #e5e7eb; border-radius:10px; padding:16px; margin-bottom:18px;">
          <table style="width:100%; border-collapse:collapse; font-size:14px;">
            <tr><td style="padding:6px 0; color:#6b7280; width:140px;">Interview ID</td><td style="padding:6px 0; color:#111827; font-weight:600;">{context['interview_name']}</td></tr>
            <tr><td style="padding:6px 0; color:#6b7280;">Round</td><td style="padding:6px 0; color:#111827;">{context['interview_round'] or '-'}</td></tr>
            <tr><td style="padding:6px 0; color:#6b7280;">Date</td><td style="padding:6px 0; color:#111827;">{context['scheduled_on']}</td></tr>
            <tr><td style="padding:6px 0; color:#6b7280;">Time</td><td style="padding:6px 0; color:#111827;">{context['from_time']} - {context['to_time']} ({context['timezone']})</td></tr>
          </table>
          {meeting_link_block}
        </div>

                <div style="margin:0 0 18px 0;">
                    <p style="font-size:14px; color:#374151; margin:0 0 10px 0; font-weight:600;">Add to Calendar</p>
                    <a href="{context['google_calendar_link']}" style="display:inline-block; padding:10px 14px; background:#188038; color:#ffffff; text-decoration:none; border-radius:8px; margin-right:8px; font-size:13px;">Google Calendar</a>
                    <a href="{context['outlook_calendar_link']}" style="display:inline-block; padding:10px 14px; background:#0078d4; color:#ffffff; text-decoration:none; border-radius:8px; font-size:13px;">Outlook Calendar</a>
                    <p style="font-size:12px; color:#6b7280; margin:10px 0 0 0;">An ICS calendar file is attached with this email.</p>
                </div>

                <p style="font-size:13px; color:#6b7280; margin:0 0 18px 0;">
                    Direct Zoom Link: <a href="{context['zoom_meeting_link']}" style="color:#1f4fff; text-decoration:none;">{context['zoom_meeting_link']}</a>
                </p>

        <p style="font-size:14px; color:#374151; margin:0; line-height:1.6;">
          Please join 5 minutes before the scheduled time and keep your internet connection stable.
        </p>

        <hr style="border:none; border-top:1px solid #e5e7eb; margin:20px 0 14px 0;">
        <p style="font-size:12px; color:#9ca3af; margin:0;">This is an automated email from {context['company_name']}.</p>
      </div>
    </div>
    """


@frappe.whitelist()
def update_interview_status(interview_name: str, action: str):
    action = (action or "").strip().lower()
    if action not in {"select", "reject", "hold"}:
        frappe.throw(_("Invalid interview action."))

    applicable_interviewers = get_applicable_interviewers(interview_name)
    if frappe.session.user not in applicable_interviewers:
        frappe.throw(_("Only interviewers can perform this action"))

    interview = frappe.get_doc("Interview", interview_name)
    interview.flags.ignore_permissions = True

    if interview.docstatus == 2:
        frappe.throw(_("Cannot update a cancelled interview."))

    if action == "hold":
        if interview.docstatus == 1:
            frappe.throw(_("Submitted interview cannot be moved to Under Review."))

        interview.status = "Under Review"
        interview.save(ignore_permissions=True)
        return {"status": interview.status, "docstatus": interview.docstatus}

    interview.status = "Cleared" if action == "select" else "Rejected"

    if interview.docstatus == 0:
        interview.submit()
    else:
        frappe.throw(_("Interview is already submitted."))

    return {"status": interview.status, "docstatus": interview.docstatus}


@frappe.whitelist()
def get_zoom_authorization_url(interview_name: str):
    if frappe.session.user == "Guest":
        frappe.throw(_("Please login to continue."))

    frappe.get_doc("Interview", interview_name)

    zoom_account = _get_next_zoom_account()
    zoom_client_id = zoom_account["client_id"]
    zoom_redirect_uri = frappe.conf.get("zoom_redirect_uri")

    if not zoom_redirect_uri:
        frappe.throw(
            _(
                "Zoom OAuth is not configured. Please set zoom_redirect_uri in site config."
            )
        )

    state_token = frappe.generate_hash(length=32)
    state_payload = {
        "interview_name": interview_name,
        "zoom_account_row": zoom_account["row_name"],
    }

    frappe.cache().set_value(
        f"zoom_oauth_state:{state_token}",
        json.dumps(state_payload),
        expires_in_sec=600,
    )

    query = urlencode(
        {
            "response_type": "code",
            "client_id": zoom_client_id,
            "redirect_uri": zoom_redirect_uri,
            "state": state_token,
        }
    )

    return {"authorization_url": f"https://zoom.us/oauth/authorize?{query}"}


@frappe.whitelist(allow_guest=True)
def zoom_oauth_callback(code: str | None = None, state: str | None = None, error: str | None = None):
    if error:
        return _oauth_response_page(_("Zoom Authorization Failed"), error, success=False)

    if not code or not state:
        return _oauth_response_page(
            _("Zoom Authorization Failed"),
            _("Missing authorization code or state."),
            success=False,
        )

    state_cache_key = f"zoom_oauth_state:{state}"
    state_payload = frappe.cache().get_value(state_cache_key)
    frappe.cache().delete_value(state_cache_key)

    if not state_payload:
        return _oauth_response_page(
            _("Zoom Authorization Failed"),
            _("Authorization state expired. Please try again."),
            success=False,
        )

    if isinstance(state_payload, bytes):
        state_payload = state_payload.decode("utf-8")
    state_payload = json.loads(state_payload)

    # Reconstruct the zoom account dict from the stored row name
    zoom_account_row = state_payload.get("zoom_account_row")
    zoom_account = None
    if zoom_account_row:
        settings = frappe.get_doc("Zoom Setting")
        for row in settings.get("zoom_accounts") or []:
            if row.name == zoom_account_row:
                zoom_account = {
                    "client_id": (row.get("client_id") or "").strip(),
                    "client_secret": (row.get("client_secret") or "").strip(),
                    "account_id": (row.get("account_id") or "").strip(),
                    "row_name": row.name,
                    "user": row.get("user") or "",
                }
                break

    try:
        token_data = _exchange_zoom_auth_code(code, zoom_account=zoom_account)
        access_token = token_data.get("access_token")
        if not access_token:
            return _oauth_response_page(
                _("Zoom Authorization Failed"),
                _("Could not get Zoom access token."),
                success=False,
            )

        meeting_link = _create_zoom_meeting_for_interview(
            state_payload.get("interview_name"),
            access_token,
        )

        if meeting_link and zoom_account:
            _mark_zoom_account_used(zoom_account["row_name"])

        if not meeting_link:
            return _oauth_response_page(
                _("Meeting Creation Failed"),
                _("Zoom meeting was not created."),
                success=False,
            )

        return _oauth_response_page(
            _("Meeting Link Created"),
            _("Zoom meeting link created successfully. You can close this window."),
            success=True,
        )
    except Exception:
        frappe.log_error(frappe.get_traceback(), "Zoom OAuth callback failed")
        return _oauth_response_page(
            _("Meeting Creation Failed"),
            _("Something went wrong while creating Zoom meeting. Please check Zoom app scopes and redirect URL."),
            success=False,
        )


def _exchange_zoom_auth_code(code: str, zoom_account=None):
    if not zoom_account:
        zoom_account = _get_next_zoom_account()
    zoom_client_id = zoom_account["client_id"]
    zoom_client_secret = zoom_account["client_secret"]
    zoom_redirect_uri = frappe.conf.get("zoom_redirect_uri")

    if not zoom_redirect_uri:
        frappe.throw(
            _(
                "Zoom OAuth is not configured. Please set zoom_redirect_uri in site config."
            )
        )

    response = requests.post(
        "https://zoom.us/oauth/token",
        params={
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": zoom_redirect_uri,
        },
        auth=(zoom_client_id, zoom_client_secret),
        timeout=20,
    )
    try:
        response.raise_for_status()
    except Exception:
        error_text = response.text if response else ""
        frappe.throw(_("Failed to exchange Zoom auth code: {0}").format(error_text or _("Unknown error")))

    return response.json()


def _create_zoom_meeting_for_interview(interview_name: str, access_token: str):
    interview = frappe.get_doc("Interview", interview_name)

    start_datetime = _get_interview_start(interview)
    duration = _get_interview_duration(interview)

    response = requests.post(
        "https://api.zoom.us/v2/users/me/meetings",
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        },
        json={
            "topic": f"Interview - {interview.name}",
            "type": 2,
            "start_time": start_datetime.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "duration": duration,
            "timezone": get_system_timezone(),
            "settings": {
                "join_before_host": True,
                "jbh_time": 5,
                "waiting_room": False,
            },
        },
        timeout=20,
    )
    try:
        response.raise_for_status()
    except Exception:
        error_text = response.text if response else ""
        frappe.throw(_("Failed to create Zoom meeting: {0}").format(error_text or _("Unknown error")))

    data = response.json()
    meeting_link = data.get("join_url")

    if meeting_link:
        frappe.db.set_value(
            "Interview",
            interview.name,
            "custom_zoom_meeting_link",
            meeting_link,
            update_modified=True,
        )

    return meeting_link


def _get_interview_start(interview):
    if interview.scheduled_on and interview.from_time:
        return get_datetime(f"{interview.scheduled_on} {interview.from_time}")
    if interview.scheduled_on:
        return get_datetime(interview.scheduled_on)
    return now_datetime()


def _get_interview_duration(interview):
    if not (interview.from_time and interview.to_time):
        return 60

    start = get_datetime(f"2000-01-01 {interview.from_time}")
    end = get_datetime(f"2000-01-01 {interview.to_time}")
    delta = int((end - start).total_seconds() / 60)
    return delta if delta > 0 else 60


def _oauth_response_page(title, message, success=False):
    indicator = "green" if success else "red"
    html = f"<p>{message}</p><script>setTimeout(function(){{ window.close(); }}, 1500);</script>"
    return frappe.respond_as_web_page(title=title, html=html, indicator_color=indicator)


@frappe.whitelist()
def create_zoom_meeting_link(interview_name: str):
    interview = frappe.get_doc("Interview", interview_name)

    if interview.get("custom_zoom_meeting_link"):
        return {"join_url": interview.custom_zoom_meeting_link}

    if not interview.scheduled_on or not interview.from_time or not interview.to_time:
        frappe.throw(_("Please set Scheduled On, From Time and To Time first."))

    zoom_account = _get_next_zoom_account()
    zoom_access_token = _get_zoom_access_token(zoom_account)

    start_datetime = _get_interview_start(interview)
    duration = _get_interview_duration(interview)

    response = requests.post(
        "https://api.zoom.us/v2/users/me/meetings",
        headers={
            "Authorization": f"Bearer {zoom_access_token}",
            "Content-Type": "application/json",
        },
        json={
            "type": 2,
            "topic": f"Interview - {interview.name}",
            "start_time": start_datetime.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "duration": duration,
            "timezone": get_system_timezone(),
            "settings": {
                "join_before_host": True,
                "jbh_time": 5,
                "waiting_room": False,
            },
        },
        timeout=20,
    )

    if not response.ok:
        error_text = response.text[:500] if response.text else _("Unknown error")
        frappe.throw(_("Failed to create Zoom meeting: {0}").format(error_text))

    data = response.json() or {}
    join_url = data.get("join_url")

    if not join_url:
        frappe.throw(_("Zoom meeting created but join_url is missing in response."))

    frappe.db.set_value(
        "Interview",
        interview.name,
        "custom_zoom_meeting_link",
        join_url,
        update_modified=True,
    )

    _mark_zoom_account_used(zoom_account["row_name"])

    return {"join_url": join_url}


def _get_zoom_access_token(zoom_account):
    cache_key = f"zoom_s2s_access_token:{zoom_account['row_name']}"
    cached_token = frappe.cache().get_value(cache_key)
    if cached_token:
        if isinstance(cached_token, bytes):
            cached_token = cached_token.decode("utf-8")
        return cached_token

    zoom_client_id = zoom_account["client_id"]
    zoom_client_secret = zoom_account["client_secret"]
    zoom_account_id = zoom_account["account_id"]

    token_response = requests.post(
        "https://zoom.us/oauth/token",
        params={
            "grant_type": "account_credentials",
            "account_id": zoom_account_id,
        },
        auth=(zoom_client_id, zoom_client_secret),
        timeout=20,
    )

    if not token_response.ok:
        error_text = token_response.text[:500] if token_response.text else _("Unknown error")
        frappe.throw(
            _("Failed to generate Zoom access token for '{0}': {1}").format(
                zoom_account.get("user", ""), error_text
            )
        )

    token_data = token_response.json() or {}
    access_token = token_data.get("access_token")
    expires_in = int(token_data.get("expires_in") or 3600)

    if not access_token:
        frappe.throw(_("Zoom token API did not return access_token for '{0}'.").format(
            zoom_account.get("user", "")
        ))

    frappe.cache().set_value(
        cache_key,
        access_token,
        expires_in_sec=max(60, expires_in - 120),
    )

    return access_token