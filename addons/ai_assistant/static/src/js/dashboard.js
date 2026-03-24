/** @odoo-module **/

import { Component, useState, onWillStart } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { rpc } from "@web/core/network/rpc";

export class AIAssistantDashboard extends Component {
    setup() {
        this.action = useService("action");
        this.notification = useService("notification");

        this.state = useState({
            loading: true,
            executing: null,
            data: {
                kpis: {},
                crons: [],
                journals: []
            }
        });

        onWillStart(async () => {
            await this.loadData();
        });
    }

    async loadData() {
        this.state.loading = true;
        try {
            const result = await rpc("/ai_assistant/dashboard_data", {});
            this.state.data = result;
        } catch (error) {
            this.notification.add("Failed to load dashboard data.", { type: "danger" });
        } finally {
            this.state.loading = false;
        }
    }

    async executeCron(cronId) {
        this.state.executing = cronId;
        try {
            const res = await rpc("/ai_assistant/execute_cron", { cron_id: cronId });
            if (res.success) {
                this.notification.add("Execution completed successfully.", { type: "success" });
                await this.loadData();
            } else {
                this.notification.add("Execution failed: " + res.error, { type: "danger" });
            }
        } catch (error) {
            this.notification.add("Execution failed.", { type: "danger" });
        } finally {
            this.state.executing = null;
        }
    }

    openJournals() {
        this.action.doAction('ai_assistant.action_ai_journal');
    }

    openJournalRecord(journalId) {
        this.action.doAction({
            type: 'ir.actions.act_window',
            res_model: 'ai.journal',
            res_id: journalId,
            views: [[false, 'form']],
            target: 'current',
        });
    }
}

AIAssistantDashboard.template = "ai_assistant.Dashboard";

registry.category("actions").add("ai_assistant.dashboard", AIAssistantDashboard);
