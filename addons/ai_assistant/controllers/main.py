# -*- coding: utf-8 -*-

from odoo import http
from odoo.http import request


class AIAssistantController(http.Controller):
    @http.route("/ai_assistant/chat", type="json", auth="user")
    def chat(self, message, **kwargs):
        """Handle chat messages from the UI."""
        # TODO: Implement chat functionality
        return {
            "success": True,
            "response": "Chat functionality coming soon!",
        }

    @http.route("/ai_assistant/status", type="json", auth="user")
    def status(self, **kwargs):
        """Get AI assistant status."""
        config = request.env["ai.config.settings"].get_config()
        return {
            "configured": bool(config and config.openrouter_api_key),
            "active_crons": request.env["ai.cron.config"].search_count(
                [("active", "=", True)]
            ),
        }
