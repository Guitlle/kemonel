# -*- coding: utf-8 -*-

from odoo import models, fields, api


class AIJournal(models.Model):
    _name = "ai.journal"
    _description = "AI Journal Entry"
    _inherit = ["mail.thread"]
    _order = "create_date desc"

    name = fields.Char(string="Title", required=True)
    cron_code = fields.Selection(
        [
            ("morning_updates", "Morning Updates"),
            ("end_of_day", "End of Day Tasks"),
            ("heartbeat", "Heartbeat & Reactive"),
            ("weekly_planning", "Weekly Planning"),
            ("monthly_planning", "Monthly Planning"),
            ("manual", "Manual Execution"),
        ],
        string="Cron Job",
        required=True,
    )

    # Execution Info
    execution_date = fields.Datetime(
        string="Execution Date",
        default=lambda self: fields.Datetime.now(),
        required=True,
    )
    execution_duration = fields.Float(string="Duration (seconds)")
    status = fields.Selection(
        [
            ("running", "Running"),
            ("completed", "Completed"),
            ("partial", "Partial"),
            ("failed", "Failed"),
            ("error", "Error"),
        ],
        string="Status",
        default="running",
    )

    # Content
    summary = fields.Text(string="Summary", help="Brief summary of what was done")
    decisions = fields.Text(
        string="Decisions", help="Key decisions made during this execution"
    )
    actions_taken = fields.Text(
        string="Actions Taken", help="List of actions performed"
    )
    next_steps = fields.Text(
        string="Next Steps", help="Planned actions for next execution"
    )
    full_log = fields.Text(string="Full Log", help="Complete execution log")

    # AI Context
    prompt_used = fields.Text(
        string="Prompt Used", help="The complete prompt sent to the AI"
    )
    response_received = fields.Text(
        string="AI Response", help="The raw response from the AI"
    )
    skills_used = fields.Many2many("ai.skill", string="Skills Used")
    tokens_used = fields.Integer(string="Tokens Used")

    # Context for next runs
    is_important = fields.Boolean(
        string="Important", help="Mark as important for future context"
    )
    context_tags = fields.Char(
        string="Context Tags", help="Comma-separated tags for categorizing this entry"
    )

    @api.model
    def get_recent_context(self, cron_code, limit=10, days=30):
        """Get recent journal entries for a specific cron job to use as context."""
        date_limit = fields.Datetime.subtract(fields.Datetime.now(), days=days)

        entries = self.search(
            [
                ("cron_code", "=", cron_code),
                ("create_date", ">=", date_limit),
                ("status", "in", ["completed", "partial"]),
            ],
            order="create_date desc",
            limit=limit,
        )

        context_parts = []
        for entry in entries:
            parts = [f"### Entry: {entry.name} ({entry.execution_date})"]
            if entry.decisions:
                parts.append(f"Decisions:\n{entry.decisions}")
            if entry.next_steps:
                parts.append(f"Next Steps:\n{entry.next_steps}")
            if entry.is_important and entry.summary:
                parts.append(f"Important Notes:\n{entry.summary}")
            context_parts.append("\n".join(parts))

        return "\n\n".join(reversed(context_parts)) if context_parts else ""

    def mark_important(self):
        """Mark this entry as important."""
        self.write({"is_important": True})

    def archive_old_entries(self):
        """Archive entries older than retention period."""
        # This can be called by a cron job to clean up old entries
        configs = self.env["ai.cron.config"].search([])
        for config in configs:
            if config.journal_retention_days > 0:
                cutoff_date = fields.Datetime.subtract(
                    fields.Datetime.now(), days=config.journal_retention_days
                )
                old_entries = self.search(
                    [
                        ("cron_code", "=", config.code),
                        ("create_date", "<", cutoff_date),
                        ("is_important", "=", False),
                    ]
                )
                if old_entries:
                    old_entries.unlink()
