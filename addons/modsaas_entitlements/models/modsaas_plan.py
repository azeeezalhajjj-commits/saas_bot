from odoo import fields, models


class ModSaaSPlan(models.Model):
    _name = "modsaas.plan"
    _description = "ModSaaS Plan"
    _order = "name"

    name = fields.Char(required=True)
    code = fields.Char(required=True, index=True)
    product_id = fields.Many2one("product.product")
    active = fields.Boolean(default=True)
    max_groups = fields.Integer(default=1)
    max_monthly_messages = fields.Integer(default=1000)
    max_monthly_ai_calls = fields.Integer(default=100)

    _plan_code_unique = models.Constraint(
        "unique(code)",
        "The plan code must be unique.",
    )
