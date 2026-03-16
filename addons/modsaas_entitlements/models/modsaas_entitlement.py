from odoo import api, fields, models


class ModSaaSEntitlement(models.Model):
    _name = "modsaas.entitlement"
    _description = "Workspace Entitlement"
    _order = "workspace_id, id desc"

    name = fields.Char(compute="_compute_name", store=True)
    workspace_id = fields.Many2one("modsaas.workspace", required=True, index=True)
    company_id = fields.Many2one(related="workspace_id.company_id", store=True, readonly=True)
    plan_id = fields.Many2one("modsaas.plan", required=True)
    sale_order_id = fields.Many2one("sale.order")
    state = fields.Selection(
        selection=[
            ("draft", "Draft"),
            ("active", "Active"),
            ("expired", "Expired"),
        ],
        default="draft",
        required=True,
    )
    active_from = fields.Date()
    active_to = fields.Date()
    current_group_count = fields.Integer(default=0)
    current_monthly_messages = fields.Integer(default=0)
    current_monthly_ai_calls = fields.Integer(default=0)

    @api.depends("workspace_id", "plan_id")
    def _compute_name(self):
        for record in self:
            workspace = record.workspace_id.name or "Workspace"
            plan = record.plan_id.name or "Plan"
            record.name = f"{workspace} / {plan}"
