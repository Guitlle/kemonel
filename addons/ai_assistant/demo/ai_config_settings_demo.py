# -*- coding: utf-8 -*-

from odoo import models, fields


class AIConfigSettingsDemo(models.Model):
    _inherit = "ai.config.settings"

    def _demo_get_config(self):
        """Get demo configuration."""
        return self.search([("name", "=", "Demo Configuration")], limit=1)
