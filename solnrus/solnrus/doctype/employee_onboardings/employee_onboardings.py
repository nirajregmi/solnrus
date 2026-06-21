import frappe
from frappe.model.document import Document

class EmployeeOnboardings(Document):

    def _get_onboarding_docs(self):
        # Support both legacy and current child-table fieldnames.
        return self.get("documents") or self.get("table_iqph") or []

    def validate(self):
        """Validate the document before saving"""
        #self.check_documents_status()
        #self.validate_status_change()

    def check_documents_status(self):
        """Check and update status based on documents"""
        onboarding_docs = self._get_onboarding_docs()
        
        # Check if there are no documents in either table
        has_onboarding_docs = len(onboarding_docs) > 0
        has_sign_docs = self.sign_documents and len(self.sign_documents) > 0
        
        # If no documents at all, set to Documents Pending
        if not has_onboarding_docs and not has_sign_docs:
            if self.status != "Documents Pending":
                self.status = "Documents Pending"
            return
        
        # Check sign_documents status if exists
        if has_sign_docs:
            sign_statuses = [d.status for d in self.sign_documents if d.status]
            
            # Count document statuses
            total_sign_docs = len(self.sign_documents)
            completed_count = len([s for s in sign_statuses if s in ["Signed", "Completed"]])
            declined_count = len([s for s in sign_statuses if s == "Declined"])
            pending_count = len([s for s in sign_statuses if s == "Pending"])
            sent_count = len([s for s in sign_statuses if s == "Sent for Signature"])
            viewed_count = len([s for s in sign_statuses if s == "Viewed"])
            
            # If any document is declined, set status to Documents Pending
            if declined_count > 0:
                if self.status not in ["Documents Pending", "Rejected"]:
                    self.status = "Documents Pending"
                return
            
            # If all documents are completed/signed
            if completed_count == total_sign_docs and total_sign_docs > 0:
                # Don't auto-change to Completed, let validation handle it
                pass
            # If some are signed but not all
            elif completed_count > 0 and completed_count < total_sign_docs:
                if self.status != "Awaiting Signatures":
                    self.status = "Awaiting Signatures"
                return
            # If documents are sent or viewed but not signed
            elif sent_count > 0 or viewed_count > 0:
                if self.status != "Awaiting Signatures":
                    self.status = "Awaiting Signatures"
                return
            # If all are still pending
            elif pending_count == total_sign_docs:
                if self.status != "Documents Pending":
                    self.status = "Documents Pending"
                return

    def validate_status_change(self):
        """Validate if status can be changed to Completed"""
        onboarding_docs = self._get_onboarding_docs()
        
        # Only validate when trying to change status to Completed
        if self.status == "Completed":
            # Check if there are any documents at all
            has_onboarding_docs = len(onboarding_docs) > 0
            has_sign_docs = self.sign_documents and len(self.sign_documents) > 0
            
            if not has_onboarding_docs and not has_sign_docs:
                frappe.msgprint(
                    "No documents have been added yet. Please add required documents first.",
                    title="Documents Missing",
                    indicator="red"
                )
            
            # Check if all sign documents are signed/completed
            if has_sign_docs:
                unsigned_docs = []
                for doc in self.sign_documents:
                    if doc.status not in ["Signed", "Completed"]:
                        doc_name = doc.document_type or doc.document or "Unknown Document"
                        unsigned_docs.append(f"{doc_name} (Status: {doc.status})")
                
                if unsigned_docs:
                    error_msg = "The following documents are not yet signed:\n\n"
                    error_msg += "\n".join([f"• {doc}" for doc in unsigned_docs])
                    error_msg += "\n\nPlease ensure all documents are signed before marking as Completed."
                    frappe.msgprint(error_msg, title="Unsigned Documents", indicator="red")
            
            # Check onboarding documents if they exist
            if has_onboarding_docs:
                incomplete_docs = []
                for doc in onboarding_docs:
                    if doc.status and doc.status not in ["Completed", "Approved"]:
                        doc_name = doc.get("document_name") or "Unknown Document"
                        incomplete_docs.append(f"{doc_name} (Status: {doc.status})")
                
                if incomplete_docs:
                    error_msg = "The following onboarding documents are not completed:\n\n"
                    error_msg += "\n".join([f"• {doc}" for doc in incomplete_docs])
                    error_msg += "\n\nPlease ensure all documents are completed."
                    frappe.msgprint(error_msg, title="Incomplete Documents", indicator="red")

    def before_save(self):
        """Execute before saving the document"""
        pass

    def on_update(self):
        """Execute after saving the document"""
        pass