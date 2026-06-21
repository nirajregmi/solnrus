# frappe_hrms/opensign_integration.py
import frappe
import requests
import json

OPENSIGN_API_URL = "https://app.opensignlabs.com/api/v1.1/createdocument"
OPENSIGN_TEMPLATE_API_URL = "https://app.opensignlabs.com/api/v1.1/templatelist"
OPENSIGN_API_KEY = "opensign.y8XuLqAD4QngtsItQ6O3Z"

@frappe.whitelist()
def get_templates():
    """
    Fetch all available templates from OpenSign.
    
    Returns:
        list: List of templates with id and name
    """
    try:
        headers = {
            "X-API-Token": OPENSIGN_API_KEY,
            "Content-Type": "application/json"
        }
        
        response = requests.get(OPENSIGN_TEMPLATE_API_URL, headers=headers, timeout=10)
        
        if response.status_code == 200:
            response_data = response.json()
            # Extract templates from result array
            templates = response_data.get("result", [])
            
            # Ensure templates is a list
            if not isinstance(templates, list):
                frappe.log_error(f"Expected list but got {type(templates).__name__}: {templates}", "OpenSign API Response Error")
                templates = []
            
            # Format templates for frontend consumption
            template_list = []
            for template in templates:
                # Ensure template is a dictionary
                if not isinstance(template, dict):
                    frappe.log_error(f"Template is not a dict: {type(template).__name__} - {template}", "OpenSign Template Format Error")
                    continue
                    
                template_list.append({
                    "id": template.get("objectId", ""),
                    "title": template.get("title", "Untitled Template"),
                    "note": template.get("note", ""),
                    "createdAt": template.get("createdAt", "")
                })
            return template_list
        else:
            frappe.log_error(f"OpenSign API Error: {response.text}", "Get Templates Error")
            frappe.throw(f"Failed to fetch templates from OpenSign: {response.text}")
            
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Get Templates Error")
        frappe.throw(f"Error fetching templates: {str(e)}")

@frappe.whitelist()
def get_available_templates(onboarding_name):
    """
    Fetch templates that haven't been sent yet for this onboarding.
    
    Args:
        onboarding_name: Name of the Employee Onboardings document
    
    Returns:
        list: List of available templates excluding already sent ones
    """
    try:
        # Get all templates
        all_templates = get_templates()
        
        # Get the onboarding document
        onboarding = frappe.get_doc("Employee Onboardings", onboarding_name)
        
        # Get list of template IDs already sent (stored in sign_documents child table)
        sent_template_ids = []
        
        # Safely access sign_documents table
        if hasattr(onboarding, 'sign_documents') and onboarding.sign_documents:
            for row in onboarding.sign_documents:
                # Handle both dict-like and object-like row access
                template_id = row.get("opensign_template_id") if isinstance(row, dict) else getattr(row, "opensign_template_id", None)
                if template_id:
                    sent_template_ids.append(template_id)
        
        # Filter out already sent templates
        available_templates = [t for t in all_templates if t["id"] not in sent_template_ids]
        
        return available_templates
    
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Get Available Templates Error")
        frappe.throw(f"Error fetching available templates: {str(e)}")

@frappe.whitelist()
def send_selected_documents(name, docs=None, template_id=None):
    """
    Send document from Employee Onboardings to OpenSign for signature using template.
    
    Args:
        name: Name of the Employee Onboardings document
        docs: List of filenames to send for signature (optional, not used with templates)
        template_id: OpenSign template ID(s) to use for document creation (can be single ID or list)
    """
    try:
        # Validate template_id is provided
        if not template_id:
            frappe.throw("Template ID is required for creating documents from template")
        
        # Convert to list if single template ID provided
        if isinstance(template_id, str):
            template_ids = json.loads(template_id) if template_id.startswith('[') else [template_id]
        else:
            template_ids = template_id
        
        # Get the onboarding document
        onboarding = frappe.get_doc("Employee Onboardings", name)
        
        # Get employee details
        if not hasattr(onboarding, 'employee') or not onboarding.employee:
            frappe.throw("Employee field is missing from Employee Onboardings document")
        
        employee = frappe.get_doc("Employee", onboarding.employee)
        
        # Check if employee has email address
        employee_email = employee.personal_email or employee.company_email
        if not employee_email:
            error_msg = f"No email address set for employee {employee.employee_name}. Please set Personal Email or Company Email in Employee → Address & Contacts section."
            frappe.throw(error_msg)
        
        # Fetch all templates to get their details
        templates = get_templates()
        template_dict = {t["id"]: t for t in templates}
        
        success_count = 0
        failed_count = 0
        sent_template_ids = []
        
        # API headers
        headers = {
            "X-API-Token": OPENSIGN_API_KEY,
            "Content-Type": "application/json"
        }
        
        # Get full template data
        response = requests.get(OPENSIGN_TEMPLATE_API_URL, headers=headers, timeout=10)
        if response.status_code != 200:
            frappe.throw(f"Failed to fetch template details: {response.text}")
        
        template_data = response.json().get("result", [])
        template_full_dict = {t["objectId"]: t for t in template_data if isinstance(t, dict)}
        
        # Process each template
        for tid in template_ids:
            try:
                # Get the full template information
                template_info = template_full_dict.get(tid)
                if not template_info:
                    frappe.log_error(f"Template {tid} not found", "OpenSign Template Error")
                    failed_count += 1
                    continue
                
                # Prepare signers from template
                signers = []
                template_signers = template_info.get("signers", [])
                
                # Ensure signers is a list
                if not isinstance(template_signers, list):
                    frappe.log_error(f"Expected signers to be a list but got {type(template_signers).__name__}", "OpenSign Signers Format Error")
                    template_signers = []
                
                for signer in template_signers:
                    # Ensure signer is a dictionary
                    if not isinstance(signer, dict):
                        frappe.log_error(f"Signer is not a dict: {type(signer).__name__} - {signer}", "OpenSign Signer Format Error")
                        continue
                    
                    # Create a copy of the signer
                    new_signer = {
                        "role": signer.get("role", ""),
                        "widgets": signer.get("widgets", [])
                    }
                    
                    # If this is the Employee role, fill in employee data
                    if signer.get("role", "").lower() == "employee":
                        new_signer["email"] = employee_email
                        new_signer["name"] = employee.employee_name or "Employee"
                        new_signer["phone"] = employee.cell_number or ""
                    elif "company" in signer.get("role", "").lower() or "representative" in signer.get("role", "").lower():
                        # For company representative, use default company email or HR support email
                        new_signer["email"] = "Hrsupport@solnrus.com"
                        new_signer["name"] = "SOLNRUS HR Department"
                        new_signer["phone"] = ""
                    else:
                        # For other roles, use a default or skip
                        new_signer["email"] = signer.get("email", "") or "Hrsupport@solnrus.com"
                        new_signer["name"] = signer.get("name", "") or "SOLNRUS Team"
                        new_signer["phone"] = signer.get("phone", "")
                    
                    signers.append(new_signer)
                
                # Prepare OpenSign API payload for template-based document creation
                payload = {
                    "signers": signers,
                    "folderId": template_info.get("folder", {}).get("objectId", ""),
                    "send_email": True,
                    "email_subject": "{{sender_name}} has requested you to sign {{document_title}}",
                    "email_body": "<p>Hi {{receiver_name}},</p><p>We hope this email finds you well. <strong>{{sender_name}}</strong> has requested you to review and sign <strong>{{document_title}}</strong>.</p><p>Your signature is crucial to proceed with the next steps as it signifies your agreement and authorization.</p><p><a href='{{signing_url}}'>Sign here</a></p><p>If you have any questions or need further clarification, please contact the sender.</p><p>Thanks,<br>SOLNRUS HR Support</p>",
                    "sendInOrder": template_info.get("sendInOrder", False),
                    "timeToCompleteDays": 15,
                    "enableOTP": template_info.get("enableOTP", False),
                    "enableTour": template_info.get("enableTour", False),
                    "sender_name": "SOLNRUS HR Support",
                    "sender_email": "Hrsupport@solnrus.com",
                    "allow_modifications": template_info.get("allow_modifications", False),
                    "auto_reminder": template_info.get("auto_reminder", False),
                    "remind_once_in_every": template_info.get("remind_once_in_every", 0),
                    "merge_certificate": False,
                    "notify_on_signatures": False,
                    "pen_colors": ["blue", "red", "black"]
                }
                
                # Use template-based endpoint
                template_api_url = f"https://app.opensignlabs.com/api/v1.1/createdocument/{tid}"
                
                response = requests.post(template_api_url, json=payload, headers=headers)
                
                if response.status_code == 200:
                    res_data = response.json()
                    opensign_doc_id = res_data.get("objectId")
                    sent_template_ids.append(opensign_doc_id)
                    
                    # Add entry to sign_documents child table
                    onboarding.append("sign_documents", {
                        "document_type": template_info.get("title", "Unknown Template"),
                        "status": "Sent for Signature",
                        "opensign_id": opensign_doc_id,
                        "opensign_template_id": tid,
                    })
                    
                    success_count += 1
                else:
                    error_msg = f"OpenSign API Error for template {tid}: Status {response.status_code} - {response.text}"
                    frappe.log_error(error_msg, "OpenSign Document Send Error")
                    failed_count += 1
                    
            except Exception as e:
                error_msg = f"Error sending template {tid}: {str(e)}"
                frappe.log_error(frappe.get_traceback(), "OpenSign Document Send Error")
                failed_count += 1
        
        # Update parent document status
        if success_count > 0:
            onboarding.status = "Awaiting Signatures"
            # Note: opensign_document_ids field doesn't exist in Employee Onboardings doctype
            # IDs are stored in the sign_documents child table instead
            onboarding.save()
            frappe.db.commit()
        
        return {
            "success": success_count,
            "failed": failed_count,
            "sent_template_ids": sent_template_ids,
            "message": f"Sent {success_count} document(s) successfully"
        }
    
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "Send Selected Documents Error")
        frappe.throw(f"Error sending documents to OpenSign: {str(e)}")
