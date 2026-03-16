from odoo import fields, models


class ModSaaSViolation(models.Model):
    _name = "modsaas.violation"
    _description = "Moderation Violation"
    _order = "score desc, id desc"

    name = fields.Char(required=True)
    workspace_id = fields.Many2one(
        "modsaas.workspace",
        required=True,
        index=True,
    )
    case_id = fields.Many2one(
        "modsaas.case",
        ondelete="cascade",
    )
    message_id = fields.Many2one(
        "modsaas.message",
        required=True,
        ondelete="cascade",
    )
    rule_code = fields.Char(required=True)
    score = fields.Float(help="Detection confidence or policy score.")
    status = fields.Selection(
        selection=[
            ("open", "Open"),
            ("confirmed", "Confirmed"),
            ("dismissed", "Dismissed"),
        ],
        default="open",
        required=True,
    )
    details = fields.Text()
