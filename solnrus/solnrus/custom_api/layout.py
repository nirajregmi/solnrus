import frappe

def create_user_layout(doc, method):
    default_layout = frappe.get_doc("Desktop Layout", "Administrator")
    layout = frappe.new_doc("Desktop Layout")
    layout.user = doc.name
    layout.layout = default_layout.layout
    layout.insert(ignore_permissions=True)