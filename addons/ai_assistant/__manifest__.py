# -*- coding: utf-8 -*-
{
    "name": "AI Assistant",
    "version": "1.0.0",
    "category": "Productivity",
    "summary": "AI-powered assistant for Odoo with scheduled tasks and skills",
    "description": """
        AI Assistant for Odoo
        =====================
        
        This module provides an AI-powered assistant that can:
        - Execute scheduled tasks (morning updates, end-of-day, heartbeat, weekly/monthly planning)
        - Use configurable skills to perform specific actions
        - Maintain a journal of decisions and actions
        - Integrate with OpenRouter for AI capabilities
        
        Features:
        - 5 configurable cron jobs for different time-based tasks
        - Skill management system with guardrails
        - Journal system for memory and context
        - Configuration for AI credentials and host
    """,
    "author": "Your Company",
    "website": "https://www.yourcompany.com",
    "license": "LGPL-3",
    "depends": ["base", "mail"],
    "data": [
        "security/ir.model.access.csv",
        "security/security.xml",
        "data/ir_cron.xml",
        "data/ai_bot_data.xml",
        "views/ai_config_settings_views.xml",
        "views/ai_skill_views.xml",
        "views/ai_cron_config_views.xml",
        "views/ai_journal_views.xml",
        "views/ai_assistant_dashboard_views.xml",
        "views/ai_assistant_menus.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "ai_assistant/static/src/xml/dashboard.xml",
            "ai_assistant/static/src/js/dashboard.js",
        ],
    },
    "demo": [
        "demo/ai_skill_demo.xml",
    ],
    "installable": True,
    "application": True,
    "auto_install": False,
}
