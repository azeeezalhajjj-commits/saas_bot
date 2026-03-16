from odoo import api, fields, models


class ModSaaSAIResult(models.Model):
    _name = "modsaas.ai.result"
    _description = "AI Moderation Result"
    _order = "scored_at desc, id desc"

    name = fields.Char(compute="_compute_name", store=True)
    workspace_id = fields.Many2one("modsaas.workspace", required=True, index=True)
    message_id = fields.Many2one("modsaas.message", required=True, ondelete="cascade")
    provider_id = fields.Many2one("modsaas.ai.provider", required=True)
    company_id = fields.Many2one(related="workspace_id.company_id", store=True, readonly=True)
    score = fields.Float(required=True)
    outcome = fields.Selection(
        selection=[
            ("clear", "Clear"),
            ("review", "Review"),
            ("flag", "Flag"),
        ],
        default="review",
        required=True,
    )
    labels = fields.Char()
    explanation = fields.Text()
    scored_at = fields.Datetime(required=True, default=fields.Datetime.now)

    @api.depends("provider_id", "message_id")
    def _compute_name(self):
        for record in self:
            provider = record.provider_id.name or "Provider"
            message = record.message_id.name or "Message"
            record.name = f"{provider} / {message}"
