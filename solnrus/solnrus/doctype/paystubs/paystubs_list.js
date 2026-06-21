// List View customization for Paystubs
frappe.listview_settings['Paystubs'] = {
	onload: function(listview) {
		// Add custom button to download template
		listview.page.add_inner_button(__('Download Template'), function() {
			// Create a dialog for branch selection
			let dialog = new frappe.ui.Dialog({
				title: __('Select Branch for Template'),
				fields: [
					{
						fieldname: 'branch',
						label: __('Branch'),
						fieldtype: 'Link',
						options: 'Branch',
						reqd: 1,
						description: __('Select branch to populate employee data in template')
					}
				],
				primary_action_label: __('Download'),
				primary_action: function(values) {
					if (!values.branch) {
						frappe.msgprint(__('Please select a branch'));
						return;
					}
					
					// Show progress indicator
					frappe.show_alert({
						message: __('Generating Excel template...'),
						indicator: 'blue'
					}, 3);
					
					// Trigger file download using POST request
					open_url_post('/api/method/solnrus.solnrus.custom_api.export_sheet.download_paystub_template', {
						branch: values.branch
					});
					
					// Close dialog and show success message
					setTimeout(function() {
						dialog.hide();
						frappe.show_alert({
							message: __('Template download initiated'),
							indicator: 'green'
						}, 3);
					}, 500);
				}
			});
			
			dialog.show();
		});
	}
};
