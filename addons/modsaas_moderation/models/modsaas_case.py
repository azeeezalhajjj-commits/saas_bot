import logging
import sys
from pathlib import Path

from odoo import fields, models
from odoo.exceptions import UserError

SERVICES_PATH = Path("/mnt/services")
if not SERVICES_PATH.exists():
    SERVICES_PATH = Path(__file__).resolve().parents[3] / "services"
if str(SERVICES_PATH) not in sys.path:
    sys.path.append(str(SERVICES_PATH))

from telegram_adapter.client import TelegramBotAPIError, TelegramBotClient

_logger = logging.getLogger(__name__)


class ModSaaSCase(models.Model):
    _name = "modsaas.case"
    _description = "Moderation Case"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "create_date desc, id desc"

    name = fields.Char(required=True, tracking=True)
    workspace_id = fields.Many2one(
        "modsaas.workspace",
        required=True,
        tracking=True,
        index=True,
    )
    company_id = fields.Many2one(
        related="workspace_id.company_id",
        store=True,
        readonly=True,
    )
    message_id = fields.Many2one(
        "modsaas.message",
        string="Source Message",
    )
    assignee_id = fields.Many2one(
        "res.users",
        string="Assigned To",
        tracking=True,
    )
    state = fields.Selection(
        selection=[
            ("new", "New"),
            ("triage", "Triage"),
            ("actioned", "Actioned"),
            ("closed", "Closed"),
        ],
        required=True,
        default="new",
        tracking=True,
        index=True,
    )
    action_taken = fields.Selection(
        selection=[
            ("none", "None"),
            ("warned", "Warned"),
            ("removed", "Removed"),
            ("muted", "Muted"),
            ("banned", "Banned"),
        ],
        default="none",
        required=True,
        tracking=True,
    )
    severity = fields.Selection(
        selection=[
            ("low", "Low"),
            ("medium", "Medium"),
            ("high", "High"),
            ("critical", "Critical"),
        ],
        default="medium",
        required=True,
        tracking=True,
    )
    summary = fields.Char()
    description = fields.Html()
    decision_notes = fields.Html()
    resolution_note = fields.Text(tracking=True)
    violation_ids = fields.One2many("modsaas.violation", "case_id")
    tag_ids = fields.Many2many("modsaas.case.tag", string="Tags")

    def action_delete_telegram_message(self):
        for case in self:
            case._apply_automatic_telegram_delete(raise_on_error=True)
        return True

    def action_warn_telegram_user(self):
        for case in self:
            case._apply_automatic_telegram_warning(raise_on_error=True)
        return True

    def action_mute_telegram_user(self):
        for case in self:
            message = case._get_telegram_message()
            case._run_telegram_action(
                "restrictChatMember",
                lambda client: client.restrict_chat_member(
                    chat_id=case._telegram_chat_id(message),
                    user_id=case._telegram_user_id(message),
                    permissions=case._telegram_mute_permissions(),
                ),
                action_taken="muted",
                resolution_note="Telegram user muted.",
                raise_on_error=True,
            )
        return True

    def action_ban_telegram_user(self):
        for case in self:
            message = case._get_telegram_message()
            case._run_telegram_action(
                "banChatMember",
                lambda client: client.ban_chat_member(
                    chat_id=case._telegram_chat_id(message),
                    user_id=case._telegram_user_id(message),
                    revoke_messages=True,
                ),
                action_taken="banned",
                resolution_note="Telegram user banned.",
                raise_on_error=True,
            )
        return True

    def _apply_automatic_telegram_delete(self, raise_on_error=False):
        self.ensure_one()
        try:
            message = self._get_telegram_message()
        except UserError as exc:
            if raise_on_error:
                raise
            _logger.warning(
                "Telegram moderation action %s failed for case %s: %s",
                "deleteMessage",
                self.id,
                exc,
            )
            return False
        return self._run_telegram_action(
                "deleteMessage",
                lambda client: client.delete_message(
                    chat_id=self._telegram_chat_id(message),
                    message_id=self._telegram_message_id(message),
                ),
                action_taken="removed",
                resolution_note="Telegram message deleted.",
                raise_on_error=raise_on_error,
        )

    def _apply_automatic_telegram_warning(self, raise_on_error=False):
        self.ensure_one()
        try:
            message = self._get_telegram_message()
        except UserError as exc:
            if raise_on_error:
                raise
            _logger.warning(
                "Telegram moderation action %s failed for case %s: %s",
                "sendMessage",
                self.id,
                exc,
            )
            return False
        warning_text = self._telegram_warning_text()
        return self._run_telegram_action(
                "sendMessage",
                lambda client: client.send_message(
                    chat_id=self._telegram_chat_id(message),
                    text=warning_text,
                    reply_to_message_id=self._telegram_message_id(message),
                ),
                action_taken="warned",
                resolution_note=warning_text,
                raise_on_error=raise_on_error,
        )

    def _execute_telegram_action(self, method_name, callback, action_taken, resolution_note):
        return self._run_telegram_action(
            method_name,
            callback,
            action_taken,
            resolution_note,
            raise_on_error=True,
        )

    def _run_telegram_action(
        self, method_name, callback, action_taken, resolution_note, raise_on_error
    ):
        self.ensure_one()
        client = self._get_telegram_client()
        try:
            callback(client)
        except TelegramBotAPIError as exc:
            _logger.warning(
                "Telegram moderation action %s failed for case %s: %s",
                method_name,
                self.id,
                exc.description,
            )
            if raise_on_error:
                raise UserError("Telegram moderation action failed.") from exc
            return False
        except Exception as exc:
            _logger.exception(
                "Unexpected Telegram moderation action failure for case %s during %s",
                self.id,
                method_name,
            )
            if raise_on_error:
                raise UserError("Unexpected Telegram moderation action failure.") from exc
            return False

        self.write(
            {
                "state": "actioned",
                "action_taken": action_taken,
                "resolution_note": resolution_note,
            }
        )
        return True

    def _get_telegram_message(self):
        self.ensure_one()
        message = self.message_id
        if not message:
            raise UserError("This case has no source message.")
        if message.platform != "telegram":
            raise UserError("Telegram actions are only available for Telegram-backed records.")
        if not message.external_group_id:
            raise UserError("Telegram chat id is missing on the source message.")
        return message

    def _get_telegram_client(self):
        self.ensure_one()
        token = self.env["ir.config_parameter"].sudo().get_param("modsaas.telegram.bot_token")
        if not token:
            raise UserError("Telegram bot token is not configured.")
        return TelegramBotClient(token)

    def _telegram_chat_id(self, message):
        try:
            return int(message.external_group_id)
        except (TypeError, ValueError) as exc:
            raise UserError("Telegram chat id is invalid.") from exc

    def _telegram_user_id(self, message):
        if not message.author_external_id:
            raise UserError("Telegram user id is missing on the source message.")
        try:
            return int(message.author_external_id)
        except (TypeError, ValueError) as exc:
            raise UserError("Telegram user id is invalid.") from exc

    def _telegram_message_id(self, message):
        try:
            return int(message.external_message_id)
        except (TypeError, ValueError) as exc:
            raise UserError("Telegram message id is invalid.") from exc

    def _telegram_warning_text(self):
        self.ensure_one()
        return self.resolution_note or "Your message violated moderation policy."

    def _telegram_mute_permissions(self):
        return {
            "can_send_messages": False,
            "can_send_audios": False,
            "can_send_documents": False,
            "can_send_photos": False,
            "can_send_videos": False,
            "can_send_video_notes": False,
            "can_send_voice_notes": False,
            "can_send_polls": False,
            "can_send_other_messages": False,
            "can_add_web_page_previews": False,
            "can_change_info": False,
            "can_invite_users": False,
            "can_pin_messages": False,
            "can_manage_topics": False,
        }
