from odoo import api, fields, models


class ModSaaSSyncJob(models.Model):
    _name = "modsaas.sync.job"
    _description = "External Sync Job"
    _order = "requested_at desc, id desc"

    name = fields.Char(compute="_compute_name", store=True)
    workspace_id = fields.Many2one("modsaas.workspace", required=True, index=True)
    client_id = fields.Many2one("modsaas.api.client", required=True)
    group_connection_id = fields.Many2one("modsaas.group.connection")
    state = fields.Selection(
        selection=[
            ("pending", "Pending"),
            ("done", "Done"),
            ("error", "Error"),
        ],
        default="pending",
        required=True,
        index=True,
    )
    requested_at = fields.Datetime(required=True, default=fields.Datetime.now)
    completed_at = fields.Datetime()
    cursor_reference = fields.Char()
    error_message = fields.Text()

    @api.depends("client_id", "workspace_id", "requested_at")
    def _compute_name(self):
        for record in self:
            client = record.client_id.name or "Client"
            workspace = record.workspace_id.name or "Workspace"
            record.name = f"{workspace} / {client}"
