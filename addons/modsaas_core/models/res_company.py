from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    modsaas_enabled = fields.Boolean(
        string="Moderation SaaS Enabled",
        help="Enables moderation SaaS features for this company.",
    )
    modsaas_message_retention_days = fields.Integer(
        string="Message Retention Days",
        default=30,
        help="Default retention window for stored moderated messages.",
    )
