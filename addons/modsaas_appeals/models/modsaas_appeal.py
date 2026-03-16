from odoo import fields, models


class ModSaaSAppeal(models.Model):
    _name = "modsaas.appeal"
    _description = "Moderation Appeal"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "create_date desc, id desc"

    name = fields.Char(required=True, tracking=True)
    workspace_id = fields.Many2one("modsaas.workspace", required=True, index=True, tracking=True)
    company_id = fields.Many2one(related="workspace_id.company_id", store=True, readonly=True)
    case_id = fields.Many2one("modsaas.case", required=True, ondelete="cascade", tracking=True)
    appellant_partner_id = fields.Many2one("res.partner", required=True, tracking=True)
    state = fields.Selection(
        selection=[
            ("submitted", "Submitted"),
            ("review", "In Review"),
            ("accepted", "Accepted"),
            ("rejected", "Rejected"),
        ],
        default="submitted",
        required=True,
        tracking=True,
    )
    reason = fields.Text(required=True)
    resolution_notes = fields.Text()

