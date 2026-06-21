frappe.ui.form.on("Interview", {
	refresh(frm) {
		if (frm.doc.__islocal || frm.doc.docstatus === 2) return;
		if (frm.doc.custom_zoom_meeting_link) return;

		frm.add_custom_button(__("Create Meeting Link"), () => {
			if (!frm.doc.scheduled_on || !frm.doc.from_time || !frm.doc.to_time) {
				frappe.msgprint(__("Please set Scheduled On, From Time and To Time first."));
				return;
			}

			frappe
				.call({
					method: "solnrus.solnrus.custom_api.interview.create_meeting_link",
					args: {
						interview_name: frm.doc.name,
					},
				})
				.then((r) => {
					if (!r.message?.join_url) {
						frappe.msgprint(__("Meeting link was not created."));
						return;
					}
					frm.reload_doc();
				});
		}, __("Actions"));
	},
});
