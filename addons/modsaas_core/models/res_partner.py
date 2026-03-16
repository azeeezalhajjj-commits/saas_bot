from odoo import fields, models


class ResPartner(models.Model):
    _inherit = "res.partner"

    modsaas_workspace_role = fields.Selection(
        selection=[
            ("owner", "Owner"),
            ("manager", "Manager"),
            ("analyst", "Analyst"),
            ("viewer", "Viewer"),
        ],
        string="Workspace Role",
        help="Default role to apply when this contact is linked to a workspace.",
    )
    modsaas_external_ref = fields.Char(
        string="External Reference",
        help="Optional external identifier used by moderation integrations.",
    )
