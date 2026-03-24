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

You MUST output ONLY valid JSON matching the exact schema requested. Do not output plain text."""

            journal.write({"prompt_used": full_prompt})

            # Execute the AI call
            response, messages_thread = self._call_ai(full_prompt, config, cron_config)
            
            # Format the full log
            full_log = json.dumps(messages_thread, indent=2, ensure_ascii=False)

            # Parse and process the response
            result = self._process_response(response, journal)

            # Sanitize AI status for journal
            raw_status = result.get("status", "completed").lower()
            journal_status = "completed" if raw_status in ["success", "completed", "ok", "done"] else \
                             "partial" if raw_status == "partial" else \
                             "failed" if raw_status in ["failed", "fail"] else \
                             "error" if raw_status == "error" else "completed"

            def _format_val(val):
                if not val: return ""
                if isinstance(val, list): return "\n".join(f"- {v}" for v in val)
                if isinstance(val, dict): return json.dumps(val, indent=2, ensure_ascii=False)
                return str(val)

            # Update journal
            execution_duration = (datetime.now() - start_time).total_seconds()
            journal.write(
                {
                    "status": journal_status,
                    "summary": _format_val(result.get("summary")),
                    "decisions": _format_val(result.get("decisions")),
                    "actions_taken": _format_val(result.get("actions")),
                    "next_steps": _format_val(result.get("next_steps")),
                    "response_received": response,
                    "full_log": full_log,
                    "execution_duration": execution_duration,
                }
            )

            # Update skill statistics
            for skill in cron_config.skill_ids:
                skill.increment_execution(success=result.get("status") == "completed")

            # Map AI status to cron status
            ai_status = result.get("status", "completed")
            cron_status = "success" if ai_status == "completed" else (ai_status if ai_status in ["success", "partial", "failed", "error"] else "success")

            # Update cron stats
            cron_config.write(
                {
                    "last_execution": fields.Datetime.now(),
                    "last_status": cron_status,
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

        # Add data access capabilities
        data_access = self.env["ai.data.access"]
        available_models = data_access.get_available_models()

        if available_models.get("success"):
            context_parts.append(
                f"\nAvailable Data Sources:\nYou can access data from these Odoo models:"
            )
            for model, description in available_models["models"].items():
                context_parts.append(f"  - {model}: {description}")

            context_parts.append(
                "\nTo access data, use the query_odoo_data tool provided."
            )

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
        """Call OpenRouter API."""
        headers = {
            "Authorization": f"Bearer {config.openrouter_api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://odoo.local",
            "X-Title": "Odoo AI Assistant",
        }

        tools = [
            {
                "type": "function",
                "function": {
                    "name": "query_odoo_data",
                    "description": "Fetch data from Odoo. Use this when you need info about models, records, or counts.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "action": {
                                "type": "string",
                                "enum": ["search", "count", "read", "model_info", "query"],
                                "description": "The action to perform."
                            },
                            "model": {
                                "type": "string",
                                "description": "The Odoo model name, e.g., 'sale.order'."
                            },
                            "domain": {
                                "type": "string",
                                "description": "A python-formatted domain string, e.g., \"[('state', '=', 'sale')]\"."
                            },
                            "fields": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "List of specific fields to return (optional)."
                            },
                            "record_id": {
                                "type": "integer",
                                "description": "The ID of the record (required for 'read')."
                            },
                            "query": {
                                "type": "string",
                                "description": "Used only for 'query' action. Format: 'model:field1,field2:domain'."
                            }
                        },
                        "required": ["action", "model"]
                    }
                }
            }
        ]

        messages = [
            {
                "role": "system",
                "content": "You are an AI assistant helping with Odoo operations. IF you need data from Odoo, you MUST use the query_odoo_data tool calling API first. DO NOT output your final JSON response until you have all the data you need. Once you have finished data gathering, ONLY THEN generate a final JSON response with exactly these keys: status, summary, decisions, actions (array of strings), next_steps (string). The 'actions' field must contain human-readable text strings describing what you did, NOT tool commands or json objects.",
            },
            {"role": "user", "content": prompt},
        ]

        max_iterations = cron_config.max_iterations if hasattr(cron_config, "max_iterations") else 5
        iteration = 0

        while iteration < max_iterations:
            iteration += 1
            data = {
                "model": config.default_model,
                "messages": messages,
                "max_tokens": config.max_tokens,
                "temperature": config.temperature,
                "tools": tools,
            }

            try:
                response = requests.post(
                    f"{config.openrouter_host}/api/v1/chat/completions",
                    headers=headers,
                    json=data,
                    timeout=config.timeout,
                )
                response.raise_for_status()
                result = response.json()
                message = result["choices"][0]["message"]
                
                messages.append(message)

                if message.get("tool_calls"):
                    for tool_call in message["tool_calls"]:
                        if tool_call["type"] == "function":
                            function_name = tool_call["function"]["name"]
                            function_args = json.loads(tool_call["function"]["arguments"])
                            
                            if function_name == "query_odoo_data":
                                tool_result = self._execute_tool_query_odoo_data(function_args)
                                messages.append({
                                    "role": "tool",
                                    "tool_call_id": tool_call["id"],
                                    "name": function_name,
                                    "content": tool_result
                                })
                else:
                    return message.get("content", ""), messages

            except requests.exceptions.RequestException as e:
                _logger.error(f"AI API call failed: {str(e)}")
                raise exceptions.UserError(f"AI API call failed: {str(e)}")

        return messages[-1].get("content", '{"status": "error", "summary": "Max iterations reached"}'), messages

    def _execute_tool_query_odoo_data(self, args):
        """Execute the query_odoo_data tool inside the ReAct loop."""
        import ast
        data_access = self.env["ai.data.access"]
        
        action = args.get("action")
        model = args.get("model")
        domain_str = args.get("domain", "[]")
        fields_list = args.get("fields", None)
        record_id = args.get("record_id")
        query_str = args.get("query")
        
        try:
            domain = ast.literal_eval(domain_str) if domain_str else []
            
            if action == "query" and query_str:
                result = data_access.execute_query(query_str)
                return self._format_data_result(result)
            elif action == "search":
                result = data_access.search_records(model, domain, fields=fields_list)
                return self._format_data_result(result)
            elif action == "count":
                result = data_access.count_records(model, domain)
                return self._format_data_result(result)
            elif action == "read" and record_id:
                result = data_access.get_record(model, record_id, fields=fields_list)
                return self._format_data_result(result)
            elif action == "model_info":
                result = data_access.get_model_info(model)
                return self._format_data_result(result)
            else:
                return "[ERROR: Invalid action or missing required arguments]"
        except Exception as e:
            _logger.error(f"Error processing tool query {action}: {str(e)}")
            return f"[ERROR: {str(e)}]"

    @api.model
    def process_chat_message(self, record, message):
        """Process an intercepted chat message."""
        # Get configuration
        config = self.env["ai.config.settings"].sudo().get_config()
        if not config or not config.openrouter_api_key:
            return False

        # Build context from the record
        model_name = record._name
        record_id = record.id if hasattr(record, 'id') and record.id else False
        
        context_str = f"You are assisting a user in Odoo.\nCurrent Model: {model_name}"
        if record_id:
            context_str += f"\nCurrent Record ID: {record_id}"
            
        from odoo.tools import html2plaintext
        clean_msg = html2plaintext(message.body) if message.body else ""

        full_prompt = f"""{context_str}
        
User Message: {clean_msg}

Instructions:
1. Provide a helpful, direct response to the user.
2. If you need details about the current record, use the query_odoo_data tool with action='read', model='{model_name}', and record_id={record_id}.
3. Respond in plain text, do NOT output JSON formatting for this chat unless requested by the user. Let your response be natural."""

        try:
            class MockCronConfig:
                max_iterations = 3
                
            response = self._call_ai_chat(full_prompt, config, MockCronConfig())
            
            ai_partner = self.env.ref('ai_assistant.partner_ai_assistant')
            record.with_context(mail_post_autofollow=False).message_post(
                body=response,
                author_id=ai_partner.id,
                message_type='comment',
                subtype_xmlid='mail.mt_comment'
            )
            return True
        except Exception as e:
            _logger.error(f"AI Chat processing failed: {str(e)}")
            record.with_context(mail_post_autofollow=False).message_post(
                body=f"Sorry, I encountered an error: {str(e)}",
                author_id=self.env.ref('ai_assistant.partner_ai_assistant').id,
            )
            return False

    def _call_ai_chat(self, prompt, config, cron_config):
        """Call OpenRouter API for Chat (modified for plaintext response)."""
        headers = {
            "Authorization": f"Bearer {config.openrouter_api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://odoo.local",
            "X-Title": "Odoo AI Chat",
        }

        tools = [
            {
                "type": "function",
                "function": {
                    "name": "query_odoo_data",
                    "description": "Fetch data from Odoo.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "action": {
                                "type": "string",
                                "enum": ["search", "count", "read", "model_info", "query"]
                            },
                            "model": { "type": "string" },
                            "domain": { "type": "string" },
                            "fields": { "type": "array", "items": {"type": "string"} },
                            "record_id": { "type": "integer" }
                        },
                        "required": ["action", "model"]
                    }
                }
            }
        ]

        messages = [
            {
                "role": "system",
                "content": "You are a helpful Odoo AI assistant in a live chat. Reply conversationally.",
            },
            {"role": "user", "content": prompt},
        ]

        max_iterations = cron_config.max_iterations
        iteration = 0

        while iteration < max_iterations:
            iteration += 1
            data = {
                "model": config.default_model,
                "messages": messages,
                "max_tokens": config.max_tokens,
                "temperature": config.temperature,
                "tools": tools,
            }

            try:
                response = requests.post(f"{config.openrouter_host}/api/v1/chat/completions", headers=headers, json=data, timeout=config.timeout)
                response.raise_for_status()
                message = response.json()["choices"][0]["message"]
                
                messages.append(message)

                if message.get("tool_calls"):
                    for tool_call in message["tool_calls"]:
                        if tool_call["type"] == "function" and tool_call["function"]["name"] == "query_odoo_data":
                            args = json.loads(tool_call["function"]["arguments"])
                            tool_result = self._execute_tool_query_odoo_data(args)
                            messages.append({
                                "role": "tool",
                                "tool_call_id": tool_call["id"],
                                "name": "query_odoo_data",
                                "content": tool_result
                            })
                else:
                    return message.get("content", "")

            except Exception as e:
                raise exceptions.UserError(f"AI API call failed: {str(e)}")

        return messages[-1].get("content", "Error: Max iterations reached")

    def _format_data_result(self, result):
        """Format data access result for AI."""
        if result.get("success"):
            data = result.get("data", [])
            if isinstance(data, list):
                if len(data) == 0:
                    return "[No data found]"
                elif len(data) <= 5:
                    return json.dumps(data, indent=2, default=str)
                else:
                    return (
                        json.dumps(data[:5], indent=2, default=str)
                        + f"\n... and {len(data) - 5} more records"
                    )
            else:
                return json.dumps(data, indent=2, default=str)
        else:
            return f"[ERROR: {result.get('error', 'Unknown error')}]"

    def _process_response(self, response, journal):
        """Process AI response and extract structured data."""
        try:
            # Try to parse as JSON
            # Handle potential markdown code blocks
            if "```json" in response:
                response = response.replace("```json", "").replace("```", "")

            data = json.loads(response)

            # Ensure required fields exist
            if not data.get("summary"):
                data["summary"] = "No summary provided"
            if not data.get("status"):
                data["status"] = "completed"

            return data
        except json.JSONDecodeError:
            # If not JSON, try to extract information from text
            _logger.warning(f"Failed to parse AI response as JSON: {response[:200]}")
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
