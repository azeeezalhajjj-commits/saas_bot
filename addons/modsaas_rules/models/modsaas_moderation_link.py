from odoo import fields, models


class ModSaaSCase(models.Model):
    _inherit = "modsaas.case"

    rule_id = fields.Many2one("modsaas.rule", index=True)

    _rule_case_unique = models.Constraint(
        "unique(message_id, rule_id)",
        "A rule can only create one case per message.",
    )


class ModSaaSViolation(models.Model):
    _inherit = "modsaas.violation"

    rule_id = fields.Many2one("modsaas.rule", index=True)
    type = fields.Char()
    severity = fields.Selection(
        selection=[
            ("low", "Low"),
            ("medium", "Medium"),
            ("high", "High"),
            ("critical", "Critical"),
        ],
        default="medium",
        required=True,
        index=True,
    )
    note = fields.Text()

    _rule_violation_unique = models.Constraint(
        "unique(message_id, rule_id)",
        "A rule can only create one violation per message.",
    )
