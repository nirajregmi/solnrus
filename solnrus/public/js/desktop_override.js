console.log("Solnrus Desktop Override Loaded");
// Desktop Page Customizations - Role-based visibility
// Override desktop.js functions to restrict editing to Layout Manager role

let __solnrus_incomplete_biodata_checked = false;

function openEmployeeOnboardingBiodata(docname) {
	if (!docname) {
		return;
	}

	const targetTab = "biodata_verification_tab";

	frappe.set_route("Form", "Employee Onboardings", docname);

	const activateTab = () => {
		if (
			cur_frm &&
			cur_frm.doctype === "Employee Onboardings" &&
			cur_frm.doc &&
			cur_frm.doc.name === docname &&
			cur_frm.layout
		) {
			cur_frm.layout.select_tab(targetTab);
			return true;
		}
		return false;
	};

	if (activateTab()) {
		return;
	}

	let attempts = 0;
	const intervalId = setInterval(() => {
		attempts += 1;
		if (activateTab() || attempts > 30) {
			clearInterval(intervalId);
		}
	}, 100);
}

function openCurrentUserOnboardingBiodata() {
	frappe.call({
		method: "solnrus.solnrus.custom_api.onboarding.check_employee_onboarding",
		callback: function (r) {
			const result = r && r.message;
			if (result && result.docname) {
				openEmployeeOnboardingBiodata(result.docname);
				return;
			}

			frappe.msgprint(__("Employee Onboardings document was not found for your account."));
		},
	});
}

function checkIncompleteBiodataPrompt() {
	if (__solnrus_incomplete_biodata_checked) {
		return;
	}
	__solnrus_incomplete_biodata_checked = true;

	if (!frappe.session || !frappe.session.user || frappe.session.user === "Guest") {
		return;
	}

	frappe.call({
		method: "solnrus.solnrus.custom_api.onboarding.check_employee_onboarding",
		callback: function (r) {
			const result = r && r.message;
			if (!result || !result.missing || !result.docname) {
				return;
			}

			const onboardingUrl = `/app/employee-onboardings/${encodeURIComponent(result.docname)}#biodata_verification_tab`;

			const missingText = (result.missing_fields || []).length
				? `<br><br><strong>Missing fields:</strong> ${frappe.utils.escape_html(result.missing_fields.join(", "))}`
				: "";

			frappe.msgprint({
				title: __("Incomplete Biography Information"),
				indicator: "orange",
				message: __(
					`Please complete your incomplete Biography Information.{0}<br><br><a href="${onboardingUrl}">Open your Employee Onboardings document</a>`,
					[missingText],
				),
				primary_action: {
					label: __("Open Document"),
					action: function () {
						openEmployeeOnboardingBiodata(result.docname);
					},
				},
			});
		},
	});
}

$(document).on('desktop_screen', function(event, data) {
	const desktop_page = data.desktop;
	checkIncompleteBiodataPrompt();
	
	// Store original methods
	const original_setup_edit_button = desktop_page.setup_edit_button.bind(desktop_page);
	const original_setup_context_menu = desktop_page.setup_context_menu.bind(desktop_page);
	const original_setup_avatar = desktop_page.setup_avatar.bind(desktop_page);
	
	// Override setup_edit_button to check for Layout Manager role
	desktop_page.setup_edit_button = function () {
		if (
			this.edit_mode ||
			frappe.is_mobile() ||
			!frappe.user.has_role("Layout Manager")
		) {
			$(".desktop-edit").remove();
			return;
		}
		original_setup_edit_button();
	};
	
	// Override setup_context_menu to hide Edit Layout and Reset Layout for non-Layout Managers
	desktop_page.setup_context_menu = function () {
		const me = this;		
		// Remove any existing right-click menu
		this.wrapper.off('contextmenu');
				let menu_items = [];
		
		// Only show Edit Layout and Reset Layout if user has Layout Manager role
		if (frappe.user.has_role("Layout Manager")) {
			menu_items = [
				{
					label: "Edit Layout",
					icon: "edit",
					onClick: function () {
						me.$desktop_edit_button && me.$desktop_edit_button.hide();
						frappe.new_desktop_icons = JSON.parse(
							JSON.stringify(frappe.desktop_icons),
						);
						me.start_editing_layout();
					},
				},
				{
					label: "Reset Layout",
					icon: "rotate-ccw",
					onClick: function () {
						frappe.confirm(
							__(
								"Are you sure you want to reset the desktop layout to default?",
							),
							function () {
								frappe.db
									.delete_doc("Desktop Layout", frappe.session.user)
									.then(() => {
										frappe.ui.toolbar.clear_cache();
									});
							},
						);
					},
				},
			];
			
			frappe.ui.create_menu({
				parent: this.wrapper,
				menu_items: menu_items,
			right_click: true,
		});
	}
	};
	
	// Override setup_avatar to hide Frappe Support button
	desktop_page.setup_avatar = function () {
		$(".desktop-avatar").html(frappe.avatar(frappe.session.user, "avatar-medium"));
		let is_dark = document.documentElement.getAttribute("data-theme") === "dark";
		let menu_items = [
			{
				icon: "edit",
				label: "Edit Profile",
				onClick: function () {
					openCurrentUserOnboardingBiodata();
				},
			},
			{
				icon: is_dark ? "sun" : "moon",
				label: "Toggle Theme",
				onClick: function () {
					new frappe.ui.ThemeSwitcher().show();
				},
			},
			{
				icon: "info",
				label: "About",
				onClick: function () {
					return frappe.ui.toolbar.show_about();
				},
			},
			// Frappe Support button removed - not included in menu_items
		];
		
		// Only add Reset to Default for Layout Managers
		if (frappe.user.has_role("Layout Manager")) {
			menu_items.push({
				icon: "rotate-ccw",
				label: "Reset to Default",
				onClick: function () {
					frappe.confirm(
						__(
						"Are you sure you want to reset the desktop layout to default?",
					),
					function () {
						frappe.db
							.delete_doc("Desktop Layout", frappe.session.user)
							.then(() => {
								frappe.ui.toolbar.clear_cache();
							});
					},
				);
			},
		});
		}
		
		menu_items.push({
			icon: "log-out",
			label: "Logout",
			onClick: function () {
				frappe.app.logout();
			},
		});
		
		// Add any custom menu items that were added
		if (this.desktop_menu_items && this.desktop_menu_items.length) {
			menu_items = [...menu_items, ...this.desktop_menu_items];
		}
		
		frappe.ui.create_menu({
			parent: $(".desktop-avatar"),
			menu_items: menu_items,
			open_on_left: !frappe.utils.is_rtl(),
		});
	};
	
	// Re-run the overridden setup methods
	console.log("User has Workspace Manager role:", frappe.user.has_role('Workspace Manager'));
	desktop_page.setup_edit_button();
	desktop_page.setup_context_menu();
	desktop_page.setup_avatar();
});
