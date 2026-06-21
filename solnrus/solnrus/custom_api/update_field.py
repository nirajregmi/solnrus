import frappe
from frappe.utils import cint


@frappe.whitelist()
def backfill_onboarding_branch(dry_run=0):
    """Backfill `asigned_property` from linked Employee.branch for old records."""
    dry_run = cint(dry_run)

    updated = 0
    already_set = 0
    no_employee = 0
    no_employee_branch = 0

    docs = frappe.get_all(
        "Employee Onboardings",
        fields=["name", "employee", "asigned_property"],
    )

    for doc in docs:
        if not doc.employee:
            no_employee += 1
            continue

        employee_branch = frappe.db.get_value("Employee", doc.employee, "branch")
        if not employee_branch:
            no_employee_branch += 1
            continue

        if doc.asigned_property == employee_branch:
            already_set += 1
            continue

        if not dry_run:
            frappe.db.set_value(
                "Employee Onboardings",
                doc.name,
                "asigned_property",
                employee_branch,
                update_modified=False,
            )
        updated += 1

    if not dry_run:
        frappe.db.commit()

    return {
        "dry_run": bool(dry_run),
        "total": len(docs),
        "updated": updated,
        "already_set": already_set,
        "no_employee": no_employee,
        "no_employee_branch": no_employee_branch,
    }