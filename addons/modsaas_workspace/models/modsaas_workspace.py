from odoo import fields, models


class ModSaaSWorkspace(models.Model):
    _name = "modsaas.workspace"
    _description = "Moderation Workspace"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "name"

    name = fields.Char(required=True, tracking=True)
    active = fields.Boolean(default=True)
    state = fields.Selection(
        selection=[
            ("draft", "Draft"),
            ("active", "Active"),
            ("suspended", "Suspended"),
            ("closed", "Closed"),
        ],
        default="draft",
        tracking=True,
        required=True,
    )
    partner_id = fields.Many2one(
        "res.partner",
        string="Customer",
        required=True,
        tracking=True,
    )
    owner_id = fields.Many2one(
        "res.users",
        string="Owner",
        tracking=True,
    )
    company_id = fields.Many2one(
        "res.company",
        string="Company",
        required=True,
        default=lambda self: self.env.company,
    )
    member_ids = fields.One2many(
        "modsaas.workspace.member",
        "workspace_id",
        string="Members",
    )
    notes = fields.Html()
    moderated_message_count = fields.Integer(
        string="Moderated Messages",
        compute="_compute_stats",
    )
    case_count = fields.Integer(
        string="Cases",
        compute="_compute_stats",
    )

    def _compute_stats(self):
        for workspace in self:
            if "modsaas.message" in self.env:
                workspace.moderated_message_count = self.env["modsaas.message"].search_count(
                    [("workspace_id", "=", workspace.id)]
                )
            else:
                workspace.moderated_message_count = 0

            if "modsaas.case" in self.env:
                workspace.case_count = self.env["modsaas.case"].search_count(
                    [("workspace_id", "=", workspace.id)]
                )
            else:
                workspace.case_count = 0
