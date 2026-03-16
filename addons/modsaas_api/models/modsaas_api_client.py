from odoo import fields, models


class ModSaaSAPIClient(models.Model):
    _name = "modsaas.api.client"
    _description = "External API Client"
    _order = "name"

    name = fields.Char(required=True)
    code = fields.Char(required=True, index=True)
    workspace_id = fields.Many2one("modsaas.workspace")
    active = fields.Boolean(default=True)
    auth_mode = fields.Selection(
        selection=[
            ("token", "Token"),
            ("webhook", "Webhook"),
        ],
        default="token",
        required=True,
    )
    secret_hint = fields.Char()

    _api_client_code_unique = models.Constraint(
        "unique(code)",
        "The API client code must be unique.",
    )
