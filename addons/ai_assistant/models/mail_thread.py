# -*- coding: utf-8 -*-

from odoo import models, api

class MailThread(models.AbstractModel):
    _inherit = 'mail.thread'

    @api.returns('mail.message', lambda value: value.id)
    def message_post(self, **kwargs):
        """Override message_post to intercept messages sent to AI Assistant."""
        message = super(MailThread, self).message_post(**kwargs)
        
        # Check if the AI Assistant was mentioned or is in the thread
        ai_partner = self.env.ref('ai_assistant.partner_ai_assistant', raise_if_not_found=False)
        if not ai_partner:
            return message

        is_mentioned = False
        if hasattr(message, 'partner_ids') and ai_partner.id in message.partner_ids.ids:
            is_mentioned = True
        elif hasattr(message, 'notified_partner_ids') and ai_partner.id in message.notified_partner_ids.ids:
            is_mentioned = True
        elif message.body and (f'data-oe-id="{ai_partner.id}"' in message.body or '@AI Assistant' in message.body):
            is_mentioned = True
            
        if is_mentioned and message.author_id.id != ai_partner.id:
                # Trigger the AI agent (run asynchronously if possible, but we'll do sync for simplicity here)
                self.env['ai.agent'].sudo().process_chat_message(self, message)

        return message
