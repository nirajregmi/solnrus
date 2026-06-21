# How to Check and Test OpenSign Webhook

## 1. Check Webhook Logs

Go to **Error Log** in Frappe and search for "OpenSign Webhook" to see all webhook activity.

Or run in console:
```python
frappe.call('solnrus.solnrus.opensignapi.opensign_webhook.check_webhook_logs')
```

## 2. Configure Webhook URL in OpenSign

Make sure you've configured the webhook URL in OpenSign dashboard:

**Webhook URL:**
```
https://your-site.com/api/method/solnrus.solnrus.opensignapi.opensign_webhook.opensign_webhook
```

Go to OpenSign Settings → Webhooks → Add this URL

## 3. Test Webhook with Sample Data

Run this in bench console to test the webhook:

```bash
bench console
```

Then:
```python
# Test with a specific OpenSign ID
frappe.call('solnrus.solnrus.opensignapi.opensign_webhook.test_webhook', 
    opensign_id='your-opensign-document-id',
    status='completed')
```

## 4. Manually Update Already Signed Documents

For documents that were signed BEFORE webhook setup, manually update them:

```bash
bench console
```

Then:
```python
# Update a single document
frappe.call('solnrus.solnrus.opensignapi.opensign_webhook.manually_update_signed_document',
    opensign_id='your-opensign-id')

# Or update multiple documents
opensign_ids = ['id1', 'id2', 'id3']
for oid in opensign_ids:
    frappe.call('solnrus.solnrus.opensignapi.opensign_webhook.manually_update_signed_document', opensign_id=oid)
```

## 5. Find OpenSign IDs

To find all documents with OpenSign IDs:

```bash
bench console
```

```python
docs = frappe.db.sql("""
    SELECT 
        sd.name,
        sd.parent,
        sd.opensign_id,
        sd.status,
        sd.document_type,
        eo.employee
    FROM `tabSign Documents` sd
    INNER JOIN `tabEmployee Onboardings` eo ON sd.parent = eo.name
    WHERE sd.opensign_id IS NOT NULL
    ORDER BY sd.creation DESC
""", as_dict=True)

for doc in docs:
    print(f"OpenSign ID: {doc.opensign_id} | Status: {doc.status} | Employee: {doc.employee}")
```

## 6. Test Webhook with curl

Test the webhook endpoint directly:

```bash
curl -X POST https://your-site.com/api/method/solnrus.solnrus.opensignapi.opensign_webhook.opensign_webhook \
  -H "Content-Type: application/json" \
  -d '{
    "documentId": "your-opensign-id",
    "status": "completed",
    "event": "document_completed"
  }'
```

## Important Notes

- OpenSign only sends webhooks for NEW events (after webhook is configured)
- Documents signed BEFORE webhook setup won't trigger notifications
- Use the manual update function for already-signed documents
- Check Error Logs regularly to see if webhooks are being received
