frappe.ui.form.on('Onboarding Required Document', {
    before_documents_remove: function (frm, cdt, cdn) {
        let row = locals[cdt][cdn];

        // Only show one confirmation for all selected rows
        if (!frm._confirming_delete) {
            frm._confirming_delete = true;

            return new Promise((resolve, reject) => {
                frappe.confirm(
                    'Are you sure you want to delete the selected row(s)?',
                    function () {
                        frm._confirming_delete = false;
                        resolve();  // user clicked Yes → allow deletion
                    },
                    function () {
                        frm._confirming_delete = false;
                        reject();   // user clicked No → cancel deletion
                    }
                );
            });
        } else {
            // If already confirming, auto-allow this row (it will be handled by main popup)
            return true;
        }
    }
});

frappe.ui.form.on("Employee Onboardings", {
    refresh(frm) {
        if (!frm.is_new()) {

            frm.add_custom_button("Send for Signature", function() {

                // Validate mandatory fields before proceeding
                if (!validate_mandatory_fields(frm)) return;

                // Fetch available templates from OpenSign (excluding already sent ones)
                frappe.call({
                    method: "solnrus.solnrus.opensignapi.opensign_api.get_available_templates",
                    args: {
                        onboarding_name: frm.doc.name
                    },
                    callback: function(r) {
                        if (r.message && r.message.length > 0) {
                            show_send_dialog(frm, r.message);
                        } else {
                            frappe.msgprint("No templates available. All templates have been sent or no templates exist in OpenSign.");
                        }
                    },
                    error: function(r) {
                        frappe.msgprint("Failed to fetch templates from OpenSign. Please try again.");
                    }
                });
            });
        }
    }
});

function validate_mandatory_fields(frm) {
    let missing = [];

    // Check top-level mandatory fields
    frm.meta.fields.forEach(function(df) {
        if (df.reqd && (frm.doc[df.fieldname] === null || frm.doc[df.fieldname] === undefined || frm.doc[df.fieldname] === '')) {
            missing.push(__(df.label || df.fieldname));
        }
    });

    if (missing.length > 0) {
        frappe.msgprint({
            title: __('Missing Mandatory Fields'),
            message: __('Please fill in the following mandatory fields before sending for signature:') +
                '<br><ul><li>' + missing.join('</li><li>') + '</li></ul>',
            indicator: 'red'
        });
        return false;
    }
    return true;
}

function show_send_dialog(frm, templates) {
    // Prepare template options for multicheck
    let template_options = templates.map(t => {
        return {
            label: t.title,
            value: t.id
        };
    });

    let dialog = new frappe.ui.Dialog({
        title: "Send Document for Signature",
        fields: [
            {
                label: "Select Templates",
                fieldname: "template_ids",
                fieldtype: "MultiCheck",
                options: template_options,
                reqd: 1,
                description: "Select one or more OpenSign templates to send for signature"
            }
        ],
        primary_action_label: "Send",
        primary_action(values) {

            if (!values.template_ids || !values.template_ids.length) {
                frappe.msgprint("Please select at least one template.");
                return;
            }

            frappe.call({
                method: "solnrus.solnrus.opensignapi.opensign_api.send_selected_documents",
                args: {
                    name: frm.doc.name,
                    docs: [],  // Empty array as we're using templates directly
                    template_id: values.template_ids
                },
                freeze: true,
                freeze_message: __('Sending document to Signer, please wait...'),
                callback: function(r) {
                    dialog.hide();
                    frm.reload_doc();
                    if (r.message) {
                        frappe.msgprint({
                            title: "Document Sent",
                            message: `Successfully sent ${r.message.success} document(s). Failed: ${r.message.failed}`,
                            indicator: r.message.success > 0 ? 'green' : 'red'
                        });
                    }
                },
                error: function(r) {
                    frappe.msgprint("An error occurred while sending document. Please try again.");
                }
            });
        }
    });

    dialog.show();
}
