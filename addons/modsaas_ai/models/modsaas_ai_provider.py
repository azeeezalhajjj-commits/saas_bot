from odoo import fields, models


class ModSaaSAIProvider(models.Model):
    _name = "modsaas.ai.provider"
    _description = "AI Moderation Provider"
    _order = "name"

    name = fields.Char(required=True)
    code = fields.Char(required=True, index=True)
    active = fields.Boolean(default=True)
    provider_type = fields.Selection(
        selection=[
            ("openai", "OpenAI"),
            ("custom", "Custom"),
        ],
        default="custom",
        required=True,
    )
    endpoint_reference = fields.Char()
    default_model = fields.Char()
    notes = fields.Text()

    _provider_code_unique = models.Constraint(
        "unique(code)",
        "The AI provider code must be unique.",
    )
