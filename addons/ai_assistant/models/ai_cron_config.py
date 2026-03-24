# -*- coding: utf-8 -*-

from odoo import models, fields, api


class AICronConfig(models.Model):
    _name = "ai.cron.config"
    _description = "AI Cron Job Configuration"
    _inherit = ["mail.thread"]
    _order = "sequence"

    name = fields.Char(string="Name", required=True)
    code = fields.Selection(
        [
            ("morning_updates", "Morning Updates"),
            ("end_of_day", "End of Day Tasks"),
            ("heartbeat", "Heartbeat & Reactive"),
            ("weekly_planning", "Weekly Planning"),
            ("monthly_planning", "Monthly Planning"),
        ],
        string="Cron Type",
        required=True,
    )
    active = fields.Boolean(string="Active", default=True)
    sequence = fields.Integer(string="Sequence", default=10)

    # Schedule Configuration
    cron_id = fields.Many2one("ir.cron", string="Related Cron Job", readonly=True)

    # Prompt Configuration
    system_prompt = fields.Text(
        string="System Prompt",
        required=True,
        help="Main prompt defining what this cron job should do",
    )
    task_prompt = fields.Text(
        string="Task Prompt",
        required=True,
        help="Specific tasks or checklist for this execution",
    )
    context_prompt = fields.Text(
        string="Context Prompt", help="Additional context specific to this cron job"
    )

    # Skills
    skill_ids = fields.Many2many(
        "ai.skill",
        string="Skills to Load",
        help="Skills that will be available for this cron job",
    )

    # Execution Settings
    max_execution_time = fields.Integer(
        string="Max Execution Time (minutes)", default=30
    )
    max_iterations = fields.Integer(
        string="Max Iterations",
        default=10,
        help="Maximum number of AI calls per execution",
    )
    retry_attempts = fields.Integer(string="Retry Attempts", default=3)

    # Notification
    notify_on_completion = fields.Boolean(string="Notify on Completion", default=True)
    notify_on_error = fields.Boolean(string="Notify on Error", default=True)
    notification_user_ids = fields.Many2many("res.users", string="Notify Users")

    # Journal Settings
    journal_retention_days = fields.Integer(
        string="Journal Retention (days)",
        default=90,
        help="How many days to keep journal entries",
    )
    context_entries_count = fields.Integer(
        string="Context Entries",
        default=10,
        help="Number of recent journal entries to include as context",
    )

    # Stats
    last_execution = fields.Datetime(string="Last Execution", readonly=True)
    last_status = fields.Selection(
        [
            ("success", "Success"),
            ("partial", "Partial"),
            ("failed", "Failed"),
            ("error", "Error"),
        ],
        string="Last Status",
        readonly=True,
    )
    execution_count = fields.Integer(string="Execution Count", default=0, readonly=True)

    _sql_constraints = [
        ("code_unique", "UNIQUE(code)", "Cron code must be unique!"),
    ]

    @api.model_create_multi
    def create(self, vals_list):
        records = super(AICronConfig, self).create(vals_list)
        for record in records:
            record._setup_cron_job()
        return records

    def write(self, vals):
        result = super(AICronConfig, self).write(vals)
        if "active" in vals or "code" in vals:
            for record in self:
                record._setup_cron_job()
        return result

    def _setup_cron_job(self):
        """Create or update the related ir.cron job."""
        self.ensure_one()

        cron_mapping = {
            "morning_updates": {
                "interval_number": 1,
                "interval_type": "days",
                "nextcall_time": "06:00:00",
            },
            "end_of_day": {
                "interval_number": 1,
                "interval_type": "days",
                "nextcall_time": "18:00:00",
            },
            "heartbeat": {
                "interval_number": 15,
                "interval_type": "minutes",
                "nextcall_time": None,
            },
            "weekly_planning": {
                "interval_number": 1,
                "interval_type": "weeks",
                "nextcall_time": "Friday 17:00:00",
            },
            "monthly_planning": {
                "interval_number": 1,
                "interval_type": "months",
                "nextcall_time": "Last Friday 17:00:00",
            },
        }

        cron_data = cron_mapping.get(self.code, {})

        if not self.cron_id:
            # Create new cron job
            cron_vals = {
                "name": f"AI Assistant: {self.name}",
                "model_id": self.env.ref("ai_assistant.model_ai_agent").id,
                "state": "code",
                "code": f'model.execute_cron("{self.code}")',
                "interval_number": cron_data.get("interval_number", 1),
                "interval_type": cron_data.get("interval_type", "days"),
                "active": self.active,
            }
            cron = self.env["ir.cron"].create(cron_vals)
            self.cron_id = cron.id
        else:
            # Update existing cron
            self.cron_id.write(
                {
                    "active": self.active,
                    "name": f"AI Assistant: {self.name}",
                }
            )

    def get_full_prompt(self):
        """Compile the complete prompt for this cron job."""
        self.ensure_one()
        parts = []

        if self.system_prompt:
            parts.append(f"SYSTEM:\n{self.system_prompt}")

        if self.context_prompt:
            parts.append(f"\nCONTEXT:\n{self.context_prompt}")

        if self.task_prompt:
            parts.append(f"\nTASKS:\n{self.task_prompt}")

        return "\n\n".join(parts)

    def action_execute_now(self):
        """Manually execute this cron job immediately."""
        self.ensure_one()

        # Execute the AI agent
        agent = self.env["ai.agent"]
        success = agent.execute_cron(self.code)

        # Show notification
        if success:
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": "✅ Execution Started",
                    "message": f"Cron job '{self.name}' is now executing. Check the journal for results.",
                    "type": "info",
                    "sticky": False,
                },
            }
        else:
            return {
                "type": "ir.actions.client",
                "tag": "display_notification",
                "params": {
                    "title": "❌ Execution Failed",
                    "message": f"Failed to execute cron job '{self.name}'. Check logs for details.",
                    "type": "danger",
                    "sticky": True,
                },
            }
