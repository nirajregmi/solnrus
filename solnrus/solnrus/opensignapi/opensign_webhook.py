# frappe_hrms/opensign_webhook.py
import frappe
from frappe import _
import hmac
import hashlib
import json

# Webhook security key from OpenSign dashboard
OPENSIGN_WEBHOOK_SECRET = "dbc954c60b9de644520e97d6e14a7e80628be05463eb613d6a64cc690c1fc799"  # Replace with your actual security key

def verify_webhook_signature(payload_str, received_signature, secret):
    """
    Verify the webhook signature using HMAC-SHA256
    """
    expected_signature = hmac.new(
        secret.encode('utf-8'),
        payload_str.encode('utf-8'),
        hashlib.sha256
    ).hexdigest()
    
    return hmac.compare_digest(received_signature, expected_signature)


@frappe.whitelist(allow_guest=True)
def opensign_webhook():
    """
    Webhook URL that OpenSign will call on document events.
    This endpoint receives notifications when documents are created, viewed, signed, completed, or declined.
    
    Events:
    - created: Document is created
    - viewed: A signer viewed the document
    - signed: A signer signed the document
    - completed: All required signatures are completed
    - declined: Document was declined
    """
    try:
        # Get raw request data
        request = frappe.local.request
        payload = request.get_data(as_text=True)
        data = json.loads(payload) if payload else {}
        
        # Get signature from header
        received_signature = request.headers.get("x-webhook-signature", "")
        
        # Log the incoming webhook data
        frappe.log_error(
            f"Payload: {frappe.as_json(data, indent=2)}\nSignature: {received_signature}", 
            "OpenSign Webhook Received"
        )
        
        # Verify signature
        if OPENSIGN_WEBHOOK_SECRET and OPENSIGN_WEBHOOK_SECRET != "dbc954c60b9de644520e97d6e14a7e80628be05463eb613d6a64cc690c1fc799":
            if not received_signature:
                error_msg = "Missing x-webhook-signature header"
                frappe.log_error(error_msg, "OpenSign Webhook - Security Error")
                return {"status": "error", "message": error_msg}
            
            is_valid = verify_webhook_signature(payload, received_signature, OPENSIGN_WEBHOOK_SECRET)
            
            if not is_valid:
                error_msg = "Invalid webhook signature"
                frappe.log_error(error_msg, "OpenSign Webhook - Security Error")
                return {"status": "error", "message": error_msg}
            
            frappe.logger().info("Webhook signature verified successfully")
        
        # Extract document information
        opensign_id = data.get("objectId")
        event = data.get("event", "").lower()
        event_type = data.get("type")
        
        frappe.logger().info(f"Webhook received - OpenSign ID: {opensign_id}, Event: {event}, Type: {event_type}")
        
        if not opensign_id:
            error_msg = "No objectId found in webhook data"
            frappe.log_error(f"{error_msg}. Data: {frappe.as_json(data)}", "OpenSign Webhook Error")
            return {"status": "error", "message": error_msg}
        
        # Find the document in sign_documents child table
        sign_docs = frappe.db.sql("""
            SELECT 
                sd.name, 
                sd.parent, 
                sd.document_type,
                sd.document,
                sd.status as current_status,
                sd.opensign_id,
                eo.employee
            FROM `tabSign Documents` sd
            INNER JOIN `tabEmployee Onboardings` eo ON sd.parent = eo.name
            WHERE sd.opensign_id = %s
        """, opensign_id, as_dict=True)
        
        if not sign_docs:
            error_msg = f"Document with OpenSign ID '{opensign_id}' not found in system"
            frappe.log_error(error_msg, "OpenSign Webhook - Document Not Found")
            return {"status": "not_found", "message": error_msg}
        
        sign_doc_row = sign_docs[0]
        parent_onboarding = sign_doc_row.parent
        employee = sign_doc_row.employee
        
        frappe.logger().info(f"Found document: {sign_doc_row.name} in onboarding: {parent_onboarding}")
        
        # Update the document status based on OpenSign event
        new_status = None
        remarks = None
        
        if event == "created":
            # Document created - already marked as "Sent for Signature"
            remarks = f"Document sent for signature at {data.get('createdAt', frappe.utils.now())}"
            frappe.logger().info(f"Document created event received for {opensign_id}")
            
        elif event == "viewed":
            # Document was viewed by signer
            viewed_by = data.get("viewedBy", "")
            new_status = "Viewed"
            viewed_at = data.get("viewedAt", frappe.utils.now())
            remarks = f"Viewed by {viewed_by} at {viewed_at}"
            frappe.logger().info(f"Document viewed by {viewed_by}")
            
        elif event == "signed":
            # Document was signed by a signer
            signer = data.get("signer", {})
            signer_email = signer.get("email", "")
            signed_at = data.get("signedAt", frappe.utils.now())
            new_status = "Signed"
            remarks = f"Signed by {signer_email} at {signed_at}"
            frappe.logger().info(f"Document signed by {signer_email}")
            
        elif event == "completed":
            # All signatures completed
            completed_at = data.get("completedAt", frappe.utils.now())
            new_status = "Completed"
            remarks = f"All signatures completed at {completed_at}"
            
            # Download signed document URL if available
            signed_file_url = data.get("file", "")
            certificate_url = data.get("certificate", "")
            if signed_file_url:
                remarks += f"\nSigned document: {signed_file_url}"
            if certificate_url:
                remarks += f"\nCertificate: {certificate_url}"
            
            frappe.logger().info(f"Document completed at {completed_at}")
            
        elif event == "declined":
            # Document was declined
            declined_by = data.get("declinedBy", "")
            declined_reason = data.get("declinedReason", "No reason provided")
            declined_at = data.get("declinedAt", frappe.utils.now())
            new_status = "Declined"
            remarks = f"Declined by {declined_by} at {declined_at}. Reason: {declined_reason}"
            frappe.logger().info(f"Document declined by {declined_by}: {declined_reason}")
        
        # Update document if status changed or remarks added
        if new_status or remarks:
            update_data = {}
            if new_status:
                update_data["status"] = new_status
            if remarks:
                update_data["remarks"] = remarks
            
            frappe.db.set_value("Sign Documents", sign_doc_row.name, update_data)
            
            if new_status:
                frappe.logger().info(f"Updated document {sign_doc_row.name} status to: {new_status}")
        
        # Update parent onboarding status for all events
        all_sign_docs = frappe.db.sql("""
            SELECT name, status, document_type
            FROM `tabSign Documents`
            WHERE parent = %s
        """, parent_onboarding, as_dict=True)
        
        total_docs = len(all_sign_docs)
        signed_docs = len([d for d in all_sign_docs if d.status in ["Signed", "Completed"]])
        viewed_docs = len([d for d in all_sign_docs if d.status == "Viewed"])
        declined_docs = len([d for d in all_sign_docs if d.status == "Declined"])
        sent_docs = len([d for d in all_sign_docs if d.status == "Sent for Signature"])
        
        frappe.logger().info(f"Progress: {signed_docs}/{total_docs} signed, {viewed_docs} viewed, {declined_docs} declined for {parent_onboarding}")
        
        # Update parent onboarding status
        onboarding = frappe.get_doc("Employee Onboardings", parent_onboarding)
        
        if signed_docs == total_docs and total_docs > 0:
            # All documents are signed/completed
            onboarding.status = "Under Review"
            frappe.logger().info(f"All documents signed! Onboarding completed for {employee}")
        elif declined_docs > 0:
            # At least one document was declined
            onboarding.status = "Documents Pending"
            frappe.logger().info(f"{declined_docs} document(s) declined for {employee}")
        elif signed_docs > 0 and signed_docs < total_docs:
            # Some documents are signed but not all
            onboarding.status = "Awaiting Signatures"
            frappe.logger().info(f"Partially signed: {signed_docs}/{total_docs} for {employee}")
        elif viewed_docs > 0 or sent_docs > 0:
            # Documents sent or viewed but not signed yet
            onboarding.status = "Awaiting Signatures"
            frappe.logger().info(f"Documents pending signature for {employee}")
        
        onboarding.save(ignore_permissions=True)
        frappe.db.commit()
        
        success_msg = f"Event '{event}' processed. Progress: {signed_docs}/{total_docs} signed"
        frappe.log_error(success_msg, "OpenSign Webhook Success")
        
        return {
            "status": "success",
            "event": event,
            "message": success_msg,
            "progress": {
                "signed": f"{signed_docs}/{total_docs}",
                "viewed": viewed_docs,
                "declined": declined_docs
            },
            "onboarding_status": onboarding.status
        }
            
    except Exception as e:
        frappe.log_error(frappe.get_traceback(), "OpenSign Webhook Error")
        return {
            "status": "error",
            "message": str(e)
        }


@frappe.whitelist()
def test_webhook(opensign_id, event="completed"):
    """
    Test function to manually trigger webhook logic
    Usage: bench execute solnrus.solnrus.opensignapi.opensign_webhook.test_webhook --args "['your-opensign-id', 'completed']"
    
    Available events: created, viewed, signed, completed, declined
    """
    import io
    from werkzeug.datastructures import Headers
    
    # Simulate webhook data based on event type
    test_data = {
        "event": event,
        "type": "request-sign",
        "objectId": opensign_id,
        "file": "https://example.com/sample.pdf",
        "name": "Test Document",
        "note": "Please review and sign this document",
        "description": "",
        "signers": [
            {
                "name": "Test Employee",
                "email": "test@example.com",
                "phone": "1234567890"
            }
        ],
        "createdAt": frappe.utils.now()
    }
    
    # Add event-specific fields
    if event == "viewed":
        test_data["viewedBy"] = "test@example.com"
        test_data["viewedAt"] = frappe.utils.now()
    elif event == "signed":
        test_data["signer"] = {
            "name": "Test Employee",
            "email": "test@example.com",
            "phone": "1234567890"
        }
        test_data["signedAt"] = frappe.utils.now()
    elif event == "completed":
        test_data["completedAt"] = frappe.utils.now()
        test_data["certificate"] = "https://example.com/certificate.pdf"
    elif event == "declined":
        test_data["declinedBy"] = "test@example.com"
        test_data["declinedReason"] = "Test decline reason"
        test_data["declinedAt"] = frappe.utils.now()
    
    # Convert to JSON string
    payload_str = json.dumps(test_data)
    
    # Create mock request
    frappe.local.request = frappe._dict({
        "get_data": lambda as_text=False: payload_str if as_text else payload_str.encode(),
        "headers": Headers([
            ("Content-Type", "application/json"),
            ("x-webhook-signature", "test_signature")  # Skipped in test mode
        ])
    })
    
    result = opensign_webhook()
    frappe.msgprint(f"Test Result: {frappe.as_json(result, indent=2)}")
    return result


@frappe.whitelist()
def check_webhook_logs():
    """
    Check recent webhook logs
    """
    logs = frappe.get_all(
        "Error Log",
        filters={
            "error": ["like", "%OpenSign Webhook%"]
        },
        fields=["name", "creation", "error", "method"],
        order_by="creation desc",
        limit=10
    )
    
    return logs


@frappe.whitelist()
def manually_update_signed_document(opensign_id):
    """
    Manually mark a document as signed if webhook wasn't received
    Usage: Go to Console and run:
    frappe.call('solnrus.solnrus.opensignapi.opensign_webhook.manually_update_signed_document', {opensign_id: 'your-opensign-id'})
    """
    # Find the document
    sign_docs = frappe.db.sql("""
        SELECT 
            sd.name, 
            sd.parent,
            sd.status as current_status
        FROM `tabSign Documents` sd
        WHERE sd.opensign_id = %s
    """, opensign_id, as_dict=True)
    
    if not sign_docs:
        frappe.throw(f"Document with OpenSign ID '{opensign_id}' not found")
    
    doc = sign_docs[0]
    
    # Update status
    frappe.db.set_value("Sign Documents", doc.name, {
        "status": "Signed",
        "remarks": f"Manually updated to Signed at {frappe.utils.now()}"
    })
    
    frappe.db.commit()
    
    frappe.msgprint(f"Document {doc.name} marked as Signed", indicator="green")
    
    return {"status": "success", "document": doc.name}

