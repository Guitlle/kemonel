# -*- coding: utf-8 -*-

from odoo import models, fields, api


class AISkill(models.Model):
    _name = "ai.skill"
    _description = "AI Skill"
    _inherit = ["mail.thread"]
    _order = "sequence, name"

    name = fields.Char(string="Skill Name", required=True, translate=True)
    code = fields.Char(
        string="Code", required=True, help="Unique identifier for this skill"
    )
    description = fields.Text(string="Description", translate=True)
    active = fields.Boolean(string="Active", default=True)
    sequence = fields.Integer(string="Sequence", default=10)

    # Prompts
    system_prompt = fields.Text(
        string="System Prompt",
        required=True,
        help="Main prompt that defines what this skill does and how to use it",
    )
    guardrail_prompt = fields.Text(
        string="Guardrail Prompt",
        help="Safety and constraint prompt to prevent unwanted behavior",
    )
    context_prompt = fields.Text(
        string="Context Prompt",
        help="Additional context about the environment, available data, etc.",
    )
    example_prompt = fields.Text(
        string="Examples", help="Few-shot examples of how to use this skill"
    )

    # Skill Configuration
    skill_type = fields.Selection(
        [
            ("analysis", "Analysis"),
            ("action", "Action"),
            ("notification", "Notification"),
            ("planning", "Planning"),
            ("reporting", "Reporting"),
            ("custom", "Custom"),
        ],
        string="Skill Type",
        default="custom",
        required=True,
    )

    # Capabilities
    allowed_models = fields.Char(
        string="Allowed Models",
        help="Comma-separated list of model codes allowed for this skill. Leave empty for all.",
    )
    max_tokens = fields.Integer(
        string="Max Tokens Override",
        help="Override global max tokens for this skill. 0 to use global.",
    )
    temperature = fields.Float(
        string="Temperature Override",
        help="Override global temperature for this skill. -1 to use global.",
    )

    # Execution
    requires_confirmation = fields.Boolean(
        string="Requires Confirmation",
        help="If true, actions from this skill need manual approval",
    )
    auto_execute = fields.Boolean(
        string="Auto Execute",
        default=False,
        help="Automatically execute actions without waiting for cron",
    )
    timeout_seconds = fields.Integer(
        string="Timeout (seconds)",
        default=120,
        help="Maximum time allowed for this skill to execute",
    )

    # Metadata
    version = fields.Char(string="Version", default="1.0")
    author = fields.Char(string="Author")
    dependencies = fields.Text(
        string="Dependencies",
        help="Comma-separated list of skill codes this skill depends on",
    )

    # Stats
    execution_count = fields.Integer(string="Execution Count", default=0, readonly=True)
    last_execution = fields.Datetime(string="Last Execution", readonly=True)
    success_rate = fields.Float(string="Success Rate", default=0.0, readonly=True)

    _sql_constraints = [
        ("code_unique", "UNIQUE(code)", "Skill code must be unique!"),
    ]

    @api.constrains("code")
    def _check_code(self):
        for skill in self:
            if not skill.code or not skill.code.replace("_", "").isalnum():
                raise models.ValidationError(
                    "Skill code must contain only letters, numbers, and underscores!"
                )

    def get_full_prompt(self):
        """Compile the complete prompt for this skill."""
        self.ensure_one()
        parts = []

        if self.system_prompt:
            parts.append(f"SYSTEM:\n{self.system_prompt}")

        if self.context_prompt:
            parts.append(f"\nCONTEXT:\n{self.context_prompt}")

        if self.guardrail_prompt:
            parts.append(f"\nGUARDRAILS:\n{self.guardrail_prompt}")

        if self.example_prompt:
            parts.append(f"\nEXAMPLES:\n{self.example_prompt}")

        return "\n\n".join(parts)

    def increment_execution(self, success=True):
        """Update execution statistics."""
        self.ensure_one()
        self.write(
            {
                "execution_count": self.execution_count + 1,
                "last_execution": fields.Datetime.now(),
                "success_rate": (
                    (self.success_rate * self.execution_count)
                    + (1.0 if success else 0.0)
                )
                / (self.execution_count + 1),
            }
        )
