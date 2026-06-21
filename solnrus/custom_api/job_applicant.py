import frappe


def _has_active_interview(job_applicant):
    return frappe.db.exists(
        "Interview",
        {
            "job_applicant": job_applicant,
            "docstatus": ["!=", 2],
            "status": ["!=", "Cancelled"],
        },
    )


def update_applicant_interview_status(job_applicant):
    if not job_applicant:
        return

    exists = _has_active_interview(job_applicant)

    frappe.db.set_value(
        "Job Applicant",
        job_applicant,
        "custom_interview_scheduled",
        "Scheduled" if exists else "Not Scheduled",
        update_modified=False,
    )


def _recalculate_for_impacted_applicants(doc):
    impacted = set()

    current_applicant = doc.get("job_applicant")
    old_applicant = getattr(doc, "_old_job_applicant", None)

    if current_applicant:
        impacted.add(current_applicant)
    if old_applicant:
        impacted.add(old_applicant)

    for applicant in impacted:
        update_applicant_interview_status(applicant)


def capture_previous_applicant(doc, method):
    # Capture the previous applicant before save so reassignment can be reconciled.
    doc._old_job_applicant = None
    if not doc.is_new():
        doc._old_job_applicant = doc.get_db_value("job_applicant")


def handle_interview_change(doc, method):
    _recalculate_for_impacted_applicants(doc)


def handle_interview_delete(doc, method):
    # Runs after interview is deleted.
    _recalculate_for_impacted_applicants(doc)


def handle_interview_update(doc, method):
    _recalculate_for_impacted_applicants(doc)


def handle_applicant_update(doc, method):
    update_applicant_interview_status(doc.name)


@frappe.whitelist()
def backfill_all_applicant_interview_status():
    applicants = frappe.get_all("Job Applicant", pluck="name")

    for applicant in applicants:
        update_applicant_interview_status(applicant)

    frappe.db.commit()
    return {"updated": len(applicants)}