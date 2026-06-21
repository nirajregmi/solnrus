import frappe

def get_overtime_hours(doc, method):

    if not doc.employee or not doc.start_date or not doc.end_date:
        return

    # -------------------------
    # 1️⃣ Fetch Overtime Hours
    # -------------------------
    total_overtime = frappe.db.sql("""
        SELECT SUM(total_overtime_duration) as total
        FROM `tabOvertime Slip`
        WHERE employee=%s
        AND docstatus=1
        AND start_date <= %s
        AND end_date >= %s
    """, (doc.employee, doc.end_date, doc.start_date), as_dict=True)

    overtime_hours = total_overtime[0]["total"] or 0
    doc.custom_total_overtime_hours = overtime_hours
