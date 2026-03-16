from odoo import api, fields, models


class ModSaaSGroupConnection(models.Model):
    _name = "modsaas.group.connection"
    _description = "Connected Moderation Group"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "workspace_id, platform, name"

    name = fields.Char(compute="_compute_name", store=True)
    workspace_id = fields.Many2one(
        "modsaas.workspace",
        required=True,
        index=True,
        tracking=True,
    )
    company_id = fields.Many2one(
        related="workspace_id.company_id",
        store=True,
        readonly=True,
    )
    platform = fields.Selection(
        selection=[
            ("telegram", "Telegram"),
            ("discord", "Discord"),
            ("other", "Other"),
        ],
        required=True,
        default="other",
        tracking=True,
    )
    external_group_id = fields.Char(required=True, index=True)
    external_group_name = fields.Char(required=True, tracking=True)
    webhook_reference = fields.Char()
    state = fields.Selection(
        selection=[
            ("draft", "Draft"),
            ("connected", "Connected"),
            ("paused", "Paused"),
            ("error", "Error"),
        ],
        required=True,
        default="draft",
        tracking=True,
        index=True,
    )
    last_event_at = fields.Datetime()
    last_sync_error = fields.Text()

    _platform_group_unique = models.Constraint(
        "unique(platform, external_group_id)",
        "The external group identifier must be unique per platform.",
    )

    @api.depends("workspace_id", "platform", "external_group_name")
    def _compute_name(self):
        for record in self:
            workspace = record.workspace_id.name or "Workspace"
            group_name = record.external_group_name or "Group"
            platform = record.platform or "other"
            record.name = f"{workspace} / {platform} / {group_name}"
