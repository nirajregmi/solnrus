import frappe

def user_permission(doc, method):
    user_permission = frappe.get_doc({
            "doctype": "User Permission",
            "user": doc.name,
            "allow": "User",
            "for_value": doc.name
        })
    user_permission.insert(ignore_permissions=True)