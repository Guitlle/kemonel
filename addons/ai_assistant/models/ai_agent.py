# -*- coding: utf-8 -*-

import logging
import json
import requests
from datetime import datetime

from odoo import models, fields, api, _, exceptions

_logger = logging.getLogger(__name__)


class AIAgent(models.Model):
    _name = "ai.agent"
    _description = "AI Agent Executor"

    name = fields.Char(string="Name", default="AI Assistant")

    @api.model
    def execute_cron(self, cron_code):
        """Main entry point for cron job execution."""
        _logger.info(f"Starting AI cron execution: {cron_code}")

        # Get configuration
        config = self.env["ai.config.settings"].get_config()
        if not config:
            _logger.error("No AI configuration found!")
            return False

        # Check if this cron type is enabled
        feature_map = {
            "morning_updates": "enable_morning_updates",
            "end_of_day": "enable_end_of_day",
            "heartbeat": "enable_heartbeat",
            "weekly_planning": "enable_weekly_planning",
            "monthly_planning": "enable_monthly_planning",
        }

        feature_flag = feature_map.get(cron_code)
        if feature_flag and not getattr(config, feature_flag, True):
            _logger.info(f"Cron {cron_code} is disabled in configuration.")
            return True

        # Get cron configuration
        cron_config = self.env["ai.cron.config"].search(
            [("code", "=", cron_code)], limit=1
        )
        if not cron_config:
            _logger.error(f"No cron configuration found for {cron_code}")
            return False

        if not cron_config.active:
            _logger.info(f"Cron {cron_code} is inactive.")
            return True

        # Create journal entry
        journal = self.env["ai.journal"].create(
            {
                "name": f"{cron_config.name} - {fields.Datetime.now()}",
                "cron_code": cron_code,
                "execution_date": fields.Datetime.now(),
                "status": "running",
                "skills_used": [(6, 0, cron_config.skill_ids.ids)],
            }
        )

        start_time = datetime.now()

        try:
            # Build the complete prompt
            context = self._build_context(cron_config, cron_code)
            prompt = cron_config.get_full_prompt()
            skills_prompt = self._build_skills_prompt(cron_config.skill_ids)

            full_prompt = f"""{context}

{prompt}

{skills_prompt}

Remember to log your decisions, actions, and next steps clearly."""

            journal.write({"prompt_used": full_prompt})

            # Execute the AI call
            response = self._call_ai(full_prompt, config, cron_config)

            # Parse and process the response
            result = self._process_response(response, journal)

            # Update journal
            execution_duration = (datetime.now() - start_time).total_seconds()
            journal.write(
                {
                    "status": result.get("status", "completed"),
                    "summary": result.get("summary", ""),
                    "decisions": result.get("decisions", ""),
                    "actions_taken": result.get("actions", ""),
                    "next_steps": result.get("next_steps", ""),
                    "response_received": response,
                    "execution_duration": execution_duration,
                }
            )

            # Update cron stats
            cron_config.write(
                {
                    "last_execution": fields.Datetime.now(),
                    "last_status": result.get("status", "completed"),
                    "execution_count": cron_config.execution_count + 1,
                }
            )

            # Send notifications if needed
            if (
                result.get("status") == "completed" and cron_config.notify_on_completion
            ) or (
                result.get("status") in ["failed", "error"]
                and cron_config.notify_on_error
            ):
                self._send_notification(cron_config, journal, result)

            _logger.info(
                f"AI cron {cron_code} completed with status: {result.get('status')}"
            )
            return True

        except Exception as e:
            execution_duration = (datetime.now() - start_time).total_seconds()
            error_msg = str(e)
            _logger.error(f"Error executing AI cron {cron_code}: {error_msg}")

            journal.write(
                {
                    "status": "error",
                    "full_log": error_msg,
                    "execution_duration": execution_duration,
                }
            )

            cron_config.write(
                {
                    "last_execution": fields.Datetime.now(),
                    "last_status": "error",
                }
            )

            if cron_config.notify_on_error:
                self._send_notification(
                    cron_config, journal, {"status": "error", "error": error_msg}
                )

            return False

    def _build_context(self, cron_config, cron_code):
        """Build context information for the AI."""
        # Get recent journal entries for context
        recent_context = self.env["ai.journal"].get_recent_context(
            cron_code, limit=cron_config.context_entries_count
        )

        context_parts = [
            f"Current Date/Time: {fields.Datetime.now()}",
            f"Company: {self.env.company.name}",
            f"User: {self.env.user.name}",
        ]

        if recent_context:
            context_parts.append(f"\nRecent History:\n{recent_context}")

        return "\n".join(context_parts)

    def _build_skills_prompt(self, skills):
        """Build prompt section for available skills."""
        if not skills:
            return ""

        parts = ["Available Skills:"]
        for skill in skills:
            parts.append(f"\n## {skill.name} ({skill.code})")
            parts.append(skill.get_full_prompt())

        return "\n".join(parts)

    def _call_ai(self, prompt, config, cron_config):
        """Call the OpenRouter API."""
        # This is a placeholder implementation
        # In production, you would:
        # 1. Set up proper API headers with authentication
        # 2. Handle rate limiting
        # 3. Implement retry logic
        # 4. Parse the response properly

        headers = {
            "Authorization": f"Bearer {config.openrouter_api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://odoo.local",
            "X-Title": "Odoo AI Assistant",
        }

        data = {
            "model": config.default_model,
            "messages": [
                {
                    "role": "system",
                    "content": "You are an AI assistant helping with Odoo operations.",
                },
                {"role": "user", "content": prompt},
            ],
            "max_tokens": config.max_tokens,
            "temperature": config.temperature,
        }

        try:
            # For now, return a mock response
            # In production, uncomment the following:
            # response = requests.post(
            #     f"{config.openrouter_host}/api/v1/chat/completions",
            #     headers=headers,
            #     json=data,
            #     timeout=config.timeout,
            # )
            # response.raise_for_status()
            # return response.json()['choices'][0]['message']['content']

            # Mock response for development
            return json.dumps(
                {
                    "status": "completed",
                    "summary": "Mock execution completed successfully.",
                    "decisions": "Mock decisions made during execution.",
                    "actions": "Mock actions taken during execution.",
                    "next_steps": "Mock next steps for future execution.",
                }
            )

        except requests.exceptions.RequestException as e:
            raise exceptions.UserError(f"AI API call failed: {str(e)}")

    def _process_response(self, response, journal):
        """Process the AI response and extract structured data."""
        try:
            # Try to parse as JSON
            data = json.loads(response)
            return data
        except json.JSONDecodeError:
            # If not JSON, try to extract information from text
            return {
                "status": "completed",
                "summary": response[:500] if response else "No response",
                "decisions": "",
                "actions": "",
                "next_steps": "",
            }

    def _send_notification(self, cron_config, journal, result):
        """Send notification to configured users."""
        if not cron_config.notification_user_ids:
            return

        subject = f"AI Assistant: {cron_config.name} - {result.get('status', 'completed').upper()}"
        body = f"""
        <h3>{cron_config.name}</h3>
        <p><strong>Status:</strong> {result.get("status", "completed")}</p>
        <p><strong>Execution Time:</strong> {journal.execution_date}</p>
        <p><strong>Duration:</strong> {journal.execution_duration:.2f} seconds</p>
        <p><strong>Summary:</strong><br/>{result.get("summary", "N/A")}</p>
        
        <p><a href="/web#id={journal.id}&model=ai.journal&view_type=form">View Journal Entry</a></p>
        """

        for user in cron_config.notification_user_ids:
            self.env["mail.message"].create(
                {
                    "subject": subject,
                    "body": body,
                    "partner_ids": [(4, user.partner_id.id)],
                    "message_type": "notification",
                    "model": "ai.journal",
                    "res_id": journal.id,
                }
            )
