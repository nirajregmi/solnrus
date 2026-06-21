// for communication
cur_frm.email_field = "email_id";

frappe.ui.form.on("Job Applicant", {

	refresh(frm) {

		frm.set_query("job_title", function () {
			return {
				filters: {
					status: "Open",
				},
			};
		});

		frm.events.create_custom_buttons(frm);

		// REMOVE default dashboard
		// frm.events.make_dashboard(frm);

		// ADD custom summary renderer
		frm.events.render_interview_cards(frm);
	},

	//-----------------------------------------
	// Custom Buttons
	//-----------------------------------------
	create_custom_buttons(frm) {

		if (!frm.doc.__islocal && frm.doc.status !== "Rejected" && frm.doc.status !== "Accepted") {

			frm.add_custom_button(
				__("Interview"),
				() => {
					frm.events.create_dialog(frm);
				},
				__("Create")
			);
		}
	},

	//-----------------------------------------
	// Create Interview Dialog
	//-----------------------------------------
	create_dialog(frm) {

		let d = new frappe.ui.Dialog({
			title: __("Enter Interview Round"),
			fields: [

				{
					label: "Interview Round",
					fieldname: "interview_round",
					fieldtype: "Link",
					options: "Interview Round",
				}
			],

			primary_action_label: __("Create Interview"),
			primary_action(values) {
				frm.events.create_interview(frm, values);
				d.hide();
			}
		});

		d.show();
	},

	create_interview(frm, values) {
		frappe.call({
			method: "hrms.hr.doctype.job_applicant.job_applicant.create_interview",
			args: {
				doc: frm.doc,
				interview_round: values.interview_round,
			},
			callback: function (r) {
				var doclist = frappe.model.sync(r.message);
				const created = doclist[0];
				frappe.model.remove_from_locals(created.doctype, created.name);
				frappe.set_route("Form", created.doctype, created.name);
			},
		});
	},

	async submit_feedback(frm, interview_name, interview_round) {
		const has_submitted_feedback = await frappe.db.get_value(
			"Interview Feedback",
			{
				interviewer: frappe.session.user,
				interview: interview_name,
				docstatus: ["!=", 2],
			},
			"name"
		);

		if (has_submitted_feedback?.message?.name) {
			frappe.msgprint(__("You have already submitted feedback for this interview."));
			return;
		}

		const applicable_interviewers = await frappe.call({
			method: "hrms.hr.doctype.interview_feedback.interview_feedback.get_applicable_interviewers",
			args: {
				interview: interview_name,
			},
		});

		const can_submit_feedback = (applicable_interviewers.message || []).includes(
			frappe.session.user
		);

		if (!can_submit_feedback) {
			frappe.msgprint(__("Only interviewers can submit feedback"));
			return;
		}

		frappe.call({
			method: "hrms.hr.doctype.interview.interview.get_expected_skill_set",
			args: {
				interview_round: interview_round,
			},
			callback: (r) => {
				frm.events.show_feedback_dialog(frm, r.message, interview_name);
				frm.refresh();
			},
		});
	},

	async show_feedback_dialog(frm, data, interview_name) {
		const fields = await frm.events.get_fields_for_feedback();

		const d = new frappe.ui.Dialog({
			title: __("Submit Feedback"),
			fields: [
				{
					fieldname: "skill_set",
					fieldtype: "Table",
					label: __("Skill Assessment"),
					cannot_add_rows: false,
					in_editable_grid: true,
					reqd: 1,
					fields: fields,
					data: data,
				},
				{
					fieldname: "result",
					fieldtype: "Select",
					options: ["", "Cleared", "Rejected"],
					label: __("Result"),
					reqd: 1,
				},
				{
					fieldname: "feedback",
					fieldtype: "Small Text",
					label: __("Feedback"),
				},
			],
			size: "large",
			minimizable: true,
			static: true,
			primary_action: (values) => {
				frappe
					.call({
						method: "hrms.hr.doctype.interview.interview.create_interview_feedback",
						args: {
							data: values,
							interview_name: interview_name,
							interviewer: frappe.session.user,
							job_applicant: frm.doc.name,
						},
					})
					.then(() => {
						frm.refresh();
					});
				d.hide();
			},
		});

		d.show();
		d.get_close_btn().show();
	},

	get_fields_for_feedback() {
		return new Promise((resolve) => {
			frappe.model.with_doctype("Skill Assessment", () => {
				const meta = frappe.get_meta("Skill Assessment");
				const fields = meta.fields.map((field) => {
					return {
						fieldtype: field.fieldtype,
						fieldname: field.fieldname,
						label: field.label,
						in_list_view: field.in_list_view,
						reqd: field.reqd,
						options: field.options,
					};
				});
				resolve(fields);
			});
		});
	},

	update_interview_status(frm, interview_name, action) {
		const action_map = {
			select: {
				confirm_text: __("Are you sure you want to continue. This will submit the interview."),
			},
			reject: {
				confirm_text: __("Are you sure you want to continue. This will submit the interview."),
			},
			hold: {
				confirm_text: __("Are you sure you want to continue."),
			},
		};

		const config = action_map[action];
		if (!config) return;

		frappe.confirm(config.confirm_text, () => {
			frappe.call({
				method: "solnrus.solnrus.custom_api.interview.update_interview_status",
				args: {
					interview_name,
					action,
				},
				callback: () => {
					frm.reload_doc();
				},
			});
		});
	},

	//-----------------------------------------
	// Custom Interview Card UI
	//-----------------------------------------
	render_interview_cards(frm) {

	if (!frm.doc.name) return;

	frappe.call({
		method: "frappe.client.get_list",
		args: {
			doctype: "Interview",
			filters: {
				job_applicant: frm.doc.name,
				status: ["=", "Pending"],
			},
			fields: [
				"name",
				"interview_round",
				"scheduled_on",
				"status",
				"average_rating",
				"custom_zoom_meeting_link",
                "from_time",
                "to_time"
			],
			order_by: "scheduled_on desc"
		},
		callback(r) {

			if (!r.message) return;

			let html = "";

			r.message.forEach(row => {
				const parsed_rating = Number(row.average_rating || 0);
				const rating_out_of_five = parsed_rating <= 1 ? parsed_rating * 5 : parsed_rating;
				const score = rating_out_of_five > 0
					? `${Math.min(5, Math.ceil(rating_out_of_five))}/5`
					: "-";
				const raw_meeting_link = (row.custom_zoom_meeting_link || "").trim();
				const normalized_meeting_link = raw_meeting_link
					? (/^https?:\/\//i.test(raw_meeting_link) ? raw_meeting_link : `https://${raw_meeting_link}`)
					: "";

				let date = row.scheduled_on 
					? frappe.datetime.str_to_user(row.scheduled_on)
					: "";


				html += `

<div style="
	background:#111318;
	border-radius:14px;
	padding:18px;
	margin-bottom:16px;
	color:white;
	box-shadow:0 0 0 1px rgba(255,255,255,.05);
">

	<!-- Header -->
	<div style="display:flex;justify-content:space-between;margin-bottom:16px">

		<div style="display:flex;gap:12px;align-items:center">

			<div style="
				width:42px;
				height:42px;
				border-radius:50%;
				background:#2a2f3a;
				display:flex;
				align-items:center;
				justify-content:center;
				font-weight:600;
			">
				${frm.doc.applicant_name ? frm.doc.applicant_name.charAt(0) : "A"}
			</div>

			<div>
				<div style="font-weight:600;font-size:15px">
					${frm.doc.applicant_name || ""}
				</div>

				<div style="
					margin-top:4px;
					font-size:12px;
					color:#22c55e;
					background:rgba(34,197,94,.15);
					padding:3px 8px;
					border-radius:6px;
					display:inline-block;
				">
					${row.status || "Scheduled"}
				</div>
			</div>

		</div>

		<div style="opacity:.6">⋮</div>

	</div>


	<!-- Info Row -->
	<div style="
		display:grid;
		grid-template-columns:repeat(3,1fr);
		gap:20px;
		margin-bottom:16px;
	">

		<div>
			<div style="font-size:12px;opacity:.6">Interview Round</div>
			<div>${row.interview_round || ""}</div>
		</div>

		<div>
			<div style="font-size:12px;opacity:.6">Start Date and Time</div>
			<div>${date} - ${row.from_time}</div>
		</div>

		<div>
			<div style="font-size:12px;opacity:.6">End Date and Time</div>
			<div>${date} - ${row.to_time}</div>
		</div>

	</div>


	<!-- Meeting Link -->
	<div style="
		display:flex;
		justify-content:space-between;
		gap:10px;
		background:#1a1f27;
		padding:10px;
		border-radius:8px;
		margin-bottom:18px;
	">

		<div style="opacity:.9">
			🔗 ${row.custom_zoom_meeting_link || "-"}
		</div>

		<a href="${normalized_meeting_link || '#'}"
		   target="_blank"
		   rel="noopener noreferrer"
		   style="
				background:#3b82f6;
				padding:8px 14px;
				border-radius:8px;
				color:white;
				text-decoration:none;
		   ">
		   Join Interview
		</a>

	</div>


	<!-- Rating Section -->
	<div style="
		border-top:1px solid rgba(255,255,255,.06);
		padding-top:16px;
	">

		<div style="font-weight:600;margin-bottom:14px">
			Interview Rating & Decision
		</div>

		<div style="display:flex;gap:12px;align-items:center">

			<div style="
				background:#1a1f27;
				padding:8px 14px;
				border-radius:8px;
			">
				<div style="font-size:12px;opacity:.7">Score</div>
				<div style="font-size:18px;font-weight:600">${score}</div>
			</div>

			<button class="submit-feedback-btn"
				data-interview-name="${row.name}"
				data-interview-round="${row.interview_round || ""}"
				style="
				background:#166534;
				border:none;
				padding:9px 16px;
				border-radius:8px;
				color:white;
			">✔ Submit Feedback</button>

			<button class="select-interview-btn"
				data-interview-name="${row.name}"
				style="
				background:#166534;
				border:none;
				padding:9px 16px;
				border-radius:8px;
				color:white;
			">✔ Select</button>

			<button class="hold-interview-btn"
				data-interview-name="${row.name}"
				style="
				background:#ca8a04;
				border:none;
				padding:9px 16px;
				border-radius:8px;
				color:white;
			">■ Hold</button>

			<button class="reject-interview-btn"
				data-interview-name="${row.name}"
				style="
				background:#b91c1c;
				border:none;
				padding:9px 16px;
				border-radius:8px;
				color:white;
			">■ Reject</button>

		</div>


	</div>

</div>
`;
			});

			if (frm.fields_dict.custom_interview_summary) {
				const wrapper = frm.fields_dict.custom_interview_summary.$wrapper;
				wrapper.html(html);
				wrapper.off("click", ".submit-feedback-btn");
				wrapper.off("click", ".select-interview-btn");
				wrapper.off("click", ".hold-interview-btn");
				wrapper.off("click", ".reject-interview-btn");
				wrapper.on("click", ".submit-feedback-btn", function () {
					const interview_name = $(this).data("interviewName");
					const interview_round = $(this).data("interviewRound");
					frm.events.submit_feedback(frm, interview_name, interview_round);
				});
				wrapper.on("click", ".select-interview-btn", function () {
					const interview_name = $(this).data("interviewName");
					frm.events.update_interview_status(frm, interview_name, "select");
				});
				wrapper.on("click", ".hold-interview-btn", function () {
					const interview_name = $(this).data("interviewName");
					frm.events.update_interview_status(frm, interview_name, "hold");
				});
				wrapper.on("click", ".reject-interview-btn", function () {
					const interview_name = $(this).data("interviewName");
					frm.events.update_interview_status(frm, interview_name, "reject");
				});
			}
		}
	});
}
});