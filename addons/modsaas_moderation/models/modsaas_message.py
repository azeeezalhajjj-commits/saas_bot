import logging

from odoo import api, fields, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class ModSaaSMessage(models.Model):
    _name = "modsaas.message"
    _description = "Moderated Message"
    _order = "received_at desc, id desc"

    name = fields.Char(
        compute="_compute_name",
        store=True,
    )
    workspace_id = fields.Many2one(
        "modsaas.workspace",
        required=True,
        index=True,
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
    )
    external_message_id = fields.Char(required=True, index=True)
    external_group_id = fields.Char(index=True)
    external_group_name = fields.Char()
    author_external_id = fields.Char(index=True)
    author_name = fields.Char(required=True)
    content = fields.Text()
    received_at = fields.Datetime(required=True, default=fields.Datetime.now)
    status = fields.Selection(
        selection=[
            ("queued", "Queued"),
            ("review", "In Review"),
            ("cleared", "Cleared"),
            ("flagged", "Flagged"),
        ],
        required=True,
        default="queued",
        index=True,
    )
    case_id = fields.Many2one("modsaas.case")
    violation_ids = fields.One2many("modsaas.violation", "message_id")
    violation_count = fields.Integer(compute="_compute_violation_count")
    raw_payload = fields.Text(help="Unstructured provider payload for debugging.")

    _message_ext_unique = models.Constraint(
        "unique(workspace_id, external_message_id)",
        "The external message identifier must be unique within a workspace.",
    )

    @api.depends("platform", "external_message_id")
    def _compute_name(self):
        for record in self:
            record.name = f"{record.platform}:{record.external_message_id}"

    def _compute_violation_count(self):
        for record in self:
            record.violation_count = len(record.violation_ids)

    def action_evaluate_rules(self):
        if "modsaas.rule" not in self.env:
            return False

        for message in self:
            rules = self.env["modsaas.rule"].search(
                [
                    ("active", "=", True),
                    ("workspace_id", "=", message.workspace_id.id),
                ],
                order="sequence, id",
            )
            for rule in rules:
                try:
                    if rule._matches_message(message):
                        rule._apply_to_message(message)
                except UserError as exc:
                    _logger.warning(
                        "Rule %s could not be applied to message %s: %s",
                        rule.id,
                        message.id,
                        exc,
                    )
        return True
