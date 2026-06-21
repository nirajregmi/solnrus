import frappe

@frappe.whitelist()
def get_unsigned_documents(employee):

    attached_files = frappe.get_all(
        "File",
        filters={
            "attached_to_doctype": "Employee Onboardings",
            "attached_to_name": employee,
            "is_folder": 0
        },
        fields=["name", "file_name"]
    )

    # Exclude already signed files
    signed_files = frappe.get_all(
        "Sign Documents",
        filters={
            "parent": employee,
            "status": ["in", ["completed", "signed"]]
        },
        fields=["document_type"]
    )

    signed_ids = [d.original_file for d in signed_files]

    return [f for f in attached_files if f.name not in signed_ids]
