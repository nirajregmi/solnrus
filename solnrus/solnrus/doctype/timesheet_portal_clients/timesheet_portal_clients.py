# Copyright (c) 2026, Neeraj Regmi and contributors
# For license information, please see license.txt

# import frappe
from frappe.model.document import Document


class TimesheetPortalClients(Document):
	def before_save(self):
		self.full_name = " ".join(filter(None, [self.first_name, self.last_name])).strip()
