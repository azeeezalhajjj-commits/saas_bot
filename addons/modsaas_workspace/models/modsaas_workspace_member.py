from odoo import fields, models


class ModSaaSWorkspaceMember(models.Model):
    _name = "modsaas.workspace.member"
    _description = "Workspace Member"
    _order = "workspace_id, user_id"
    _workspace_user_unique = models.Constraint(
        "unique(workspace_id, user_id)",
        "A user can only be linked once to a workspace.",
    )

    workspace_id = fields.Many2one(
        "modsaas.workspace",
        required=True,
        ondelete="cascade",
    )
    user_id = fields.Many2one(
        "res.users",
        required=True,
    )
    partner_id = fields.Many2one(
        related="user_id.partner_id",
        store=True,
        readonly=True,
    )
    role = fields.Selection(
        selection=[
            ("owner", "Owner"),
            ("manager", "Manager"),
            ("analyst", "Analyst"),
            ("viewer", "Viewer"),
        ],
        default="viewer",
        required=True,
    )
    state = fields.Selection(
        selection=[
            ("invited", "Invited"),
            ("active", "Active"),
            ("disabled", "Disabled"),
        ],
        default="active",
        required=True,
    )
