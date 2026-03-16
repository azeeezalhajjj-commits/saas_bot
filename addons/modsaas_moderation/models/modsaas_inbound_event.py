import logging

from odoo import api, fields, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class ModSaaSInboundEvent(models.Model):
    _name = "modsaas.inbound.event"
    _description = "Normalized Inbound Moderation Event"
    _order = "occurred_at desc, id desc"

    _PLATFORM_BY_SOURCE = {
        "telegram": "telegram",
        "discord": "discord",
    }

    name = fields.Char(
        compute="_compute_name",
        store=True,
    )
    workspace_id = fields.Many2one(
        "modsaas.workspace",
        required=True,
        index=True,
    )
    source = fields.Char(index=True)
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
        index=True,
    )
    external_event_id = fields.Char(required=True, index=True)
    external_message_id = fields.Char(index=True)
    event_type = fields.Char(required=True, index=True)
    external_group_id = fields.Char()
    external_group_name = fields.Char()
    author_external_id = fields.Char()
    author_name = fields.Char(required=True)
    normalized_content = fields.Text()
    raw_payload = fields.Text(required=True)
    occurred_at = fields.Datetime(required=True, default=fields.Datetime.now, index=True)
    processing_state = fields.Selection(
        selection=[
            ("pending", "Pending"),
            ("processed", "Processed"),
            ("error", "Error"),
        ],
        required=True,
        default="pending",
        index=True,
    )
    processed_at = fields.Datetime(readonly=True)
    processing_error = fields.Text(readonly=True)
    message_id = fields.Many2one(
        "modsaas.message",
        string="Generated Message",
        readonly=True,
    )

    _event_ext_unique = models.Constraint(
        "unique(source, external_event_id)",
        "The external event identifier must be unique within a source.",
    )

    @api.depends("source", "external_event_id")
    def _compute_name(self):
        for record in self:
            event_source = record.source or record.platform or "unknown"
            record.name = f"{event_source}:{record.external_event_id}"

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            source = (vals.get("source") or "").strip().lower()
            if source:
                vals["source"] = source
                vals.setdefault("platform", self._PLATFORM_BY_SOURCE.get(source, "other"))
        return super().create(vals_list)

    def write(self, vals):
        if "source" in vals and vals["source"]:
            vals["source"] = vals["source"].strip().lower()
            vals.setdefault("platform", self._PLATFORM_BY_SOURCE.get(vals["source"], "other"))
        if vals.get("processing_state") == "processed" and not vals.get("processed_at"):
            vals["processed_at"] = fields.Datetime.now()
            vals.setdefault("processing_error", False)
        elif vals.get("processing_state") == "error":
            vals["processed_at"] = False
        elif vals.get("processing_state") == "pending":
            vals["processed_at"] = False
            vals.setdefault("processing_error", False)
        return super().write(vals)

    def action_create_message(self):
        self.ensure_one()

        if self.message_id:
            return self.message_id

        if self.processing_state != "processed":
            raise UserError("Only processed inbound events can generate moderated messages.")

        message = self.env["modsaas.message"].search(
            [
                ("workspace_id", "=", self.workspace_id.id),
                ("external_message_id", "=", self.external_message_id or self.external_event_id),
            ],
            limit=1,
        )
        if not message:
            message = self.env["modsaas.message"].create(
                {
                    "workspace_id": self.workspace_id.id,
                    "platform": self.platform,
                    "external_message_id": self.external_message_id or self.external_event_id,
                    "external_group_id": self.external_group_id,
                    "external_group_name": self.external_group_name,
                    "author_external_id": self.author_external_id,
                    "author_name": self.author_name,
                    "content": self.normalized_content,
                    "received_at": self.occurred_at,
                    "raw_payload": self.raw_payload,
                }
            )

        self.message_id = message.id
        message.action_evaluate_rules()
        return message

    def action_process_message_sync(self):
        messages = self.env["modsaas.message"]

        for event in self:
            try:
                message = event.action_create_message()
            except Exception as exc:
                _logger.exception(
                    "Failed to create moderated message from inbound event %s",
                    event.id,
                )
                event.write(
                    {
                        "processing_state": "error",
                        "processing_error": str(exc),
                    }
                )
            else:
                event.write(
                    {
                        "processing_state": "processed",
                        "processing_error": False,
                        "message_id": message.id,
                    }
                )
                messages |= message

        return messages

    def action_retry_message_sync(self):
        self.ensure_one()
        self.write(
            {
                "processing_state": "processed",
                "processing_error": False,
            }
        )
        return self.action_process_message_sync()
