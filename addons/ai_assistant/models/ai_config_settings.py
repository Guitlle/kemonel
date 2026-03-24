# -*- coding: utf-8 -*-

from odoo import models, fields, api


class AIConfigSettings(models.Model):
    _name = "ai.config.settings"
    _description = "AI Assistant Configuration"
    _inherit = ["mail.thread"]

    name = fields.Char(
        string="Configuration Name", default="AI Configuration", required=True
    )
    active = fields.Boolean(string="Active", default=True)
    company_id = fields.Many2one(
        "res.company", string="Company", default=lambda self: self.env.company
    )

    # OpenRouter Configuration
    openrouter_api_key = fields.Char(
        string="OpenRouter API Key", required=True, groups="base.group_system"
    )
    openrouter_host = fields.Char(
        string="OpenRouter Host", default="https://openrouter.ai", required=True
    )
    default_model = fields.Char(
        string="Default Model",
        default="anthropic/claude-3.5-sonnet",
        required=True,
        help="Default AI model to use (e.g., anthropic/claude-3.5-sonnet, openai/gpt-4)",
    )

    # Advanced Settings
    max_tokens = fields.Integer(string="Max Tokens", default=4096)
    temperature = fields.Float(string="Temperature", default=0.7)
    timeout = fields.Integer(string="Request Timeout (seconds)", default=60)

    # Feature Flags
    enable_morning_updates = fields.Boolean(
        string="Enable Morning Updates", default=True
    )
    enable_end_of_day = fields.Boolean(string="Enable End of Day Tasks", default=True)
    enable_heartbeat = fields.Boolean(string="Enable Heartbeat", default=True)
    enable_weekly_planning = fields.Boolean(
        string="Enable Weekly Planning", default=True
    )
    enable_monthly_planning = fields.Boolean(
        string="Enable Monthly Planning", default=True
    )

    # Logging
    log_level = fields.Selection(
        [
            ("debug", "Debug"),
            ("info", "Info"),
            ("warning", "Warning"),
            ("error", "Error"),
        ],
        string="Log Level",
        default="info",
    )

    @api.model
    def get_config(self):
        """Get the active configuration record."""
        config = self.search([("active", "=", True)], limit=1)
        if not config:
            config = self.search([], limit=1, order="id desc")
        return config

    def test_connection(self):
        """Test the OpenRouter connection."""
        self.ensure_one()

        try:
            import requests

            headers = {
                "Authorization": f"Bearer {self.openrouter_api_key}",
                "Content-Type": "application/json",
            }

            response = requests.post(
                f"{self.openrouter_host}/api/v1/chat/completions",
                headers=headers,
                json={
                    "model": self.default_model,
                    "messages": [
                        {
                            "role": "user",
                            "content": "Test connection - respond with 'Connection successful'",
                        }
                    ],
                    "max_tokens": 10,
                },
                timeout=self.timeout,
            )
            response.raise_for_status()
            result = response.json()

            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": "✅ Connection Successful",
                    "message": f"Successfully connected to {result.get('model', 'AI Model')}",
                    "type": "success",
                    "sticky": False,
                },
            }

        except requests.exceptions.RequestException as e:
            _logger.error(f"Connection test failed: {str(e)}")
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": "❌ Connection Failed",
                    "message": f"Error: {str(e)}",
                    "type": "danger",
                    "sticky": True,
                },
            }
        except Exception as e:
            _logger.error(f"Unexpected error during connection test: {str(e)}")
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": "❌ Error",
                    "message": f"Unexpected error: {str(e)}",
                    "type": "danger",
                    "sticky": True,
                },
            }
