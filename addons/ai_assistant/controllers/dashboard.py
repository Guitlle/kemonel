# -*- coding: utf-8 -*-
from odoo import http
from odoo.http import request

class AIDashboardController(http.Controller):
    @http.route("/ai_assistant/dashboard_data", type="json", auth="user")
    def dashboard_data(self):
        """Fetch data for the AI Assistant OWL Dashboard."""
        env = request.env

        # 1. KPIs
        active_skills_count = env["ai.skill"].search_count([("active", "=", True)])
        
        import datetime
        today = datetime.datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        executions_today = env["ai.journal"].search_count([("create_date", ">=", today)])
        
        total_executions = env["ai.journal"].search_count([])
        successful_executions = env["ai.journal"].search_count([("status", "=", "completed")])
        success_rate = round((successful_executions / total_executions * 100) if total_executions else 0, 1)

        # 2. Cron Jobs State
        crons = env["ai.cron.config"].search([], limit=5)
        cron_data = []
        for cron in crons:
            cron_data.append({
                "id": cron.id,
                "name": cron.name,
                "code": cron.code,
                "active": cron.active,
                "last_status": cron.last_status or "None",
                "last_execution": cron.last_execution.strftime('%Y-%m-%d %H:%M:%S') if cron.last_execution else "Never",
                "execution_count": cron.execution_count,
            })

        # 3. Recent Journal Entries
        journals = env["ai.journal"].search([], order="create_date desc", limit=10)
        journal_data = []
        for j in journals:
            # Safely get selection value
            selection = dict(env['ai.journal']._fields['cron_code'].selection)
            cron_label = selection.get(j.cron_code, j.cron_code)
            
            journal_data.append({
                "id": j.id,
                "name": j.name,
                "cron_code": cron_label,
                "status": j.status,
                "summary": j.summary or "No summary",
                "create_date": j.create_date.strftime('%Y-%m-%d %H:%M'),
            })

        return {
            "kpis": {
                "active_skills": active_skills_count,
                "executions_today": executions_today,
                "success_rate": success_rate,
            },
            "crons": cron_data,
            "journals": journal_data,
        }

    @http.route("/ai_assistant/execute_cron", type="json", auth="user")
    def execute_cron(self, cron_id):
        cron = request.env["ai.cron.config"].browse(cron_id)
        if cron.exists():
            try:
                success = request.env["ai.agent"].execute_cron(cron.code)
                return {"success": success}
            except Exception as e:
                return {"success": False, "error": str(e)}
        return {"success": False, "error": "Cron not found"}
