import logging
import secrets
import sys
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from odoo import api, fields, models
from odoo.exceptions import UserError

SERVICES_PATH = Path("/mnt/services")
if not SERVICES_PATH.exists():
    SERVICES_PATH = Path(__file__).resolve().parents[3] / "services"
if str(SERVICES_PATH) not in sys.path:
    sys.path.append(str(SERVICES_PATH))

from telegram_adapter.client import TelegramBotAPIError, TelegramBotClient

_logger = logging.getLogger(__name__)


class ModSaaSTelegramWebhookService(models.AbstractModel):
    _name = "modsaas.telegram.webhook.service"
    _description = "Telegram Webhook Configuration Service"

    _BOT_TOKEN_PARAM = "modsaas.telegram.bot_token"
    _WEBHOOK_BASE_URL_PARAM = "modsaas.telegram.webhook_base_url"
    _SECRET_TOKEN_PARAM = "modsaas.telegram.secret_token"
    _ROTATED_AT_PARAM = "modsaas.telegram.last_rotation"
    _WEBHOOK_PATH = "/modsaas/webhook/telegram"
    _ALLOWED_UPDATES = ["message", "edited_message"]

    @api.model
    def get_configuration(self):
        params = self.env["ir.config_parameter"].sudo()
        base_url = params.get_param(self._WEBHOOK_BASE_URL_PARAM) or ""
        secret_token = params.get_param(self._SECRET_TOKEN_PARAM) or ""
        bot_token = params.get_param(self._BOT_TOKEN_PARAM) or ""
        return {
            "bot_token": bot_token,
            "bot_token_masked": self._mask_value(bot_token),
            "webhook_base_url": base_url,
            "webhook_url": self._build_webhook_url(base_url) if base_url else "",
            "secret_token": secret_token,
            "secret_token_masked": self._mask_value(secret_token),
            "last_rotation_at": params.get_param(self._ROTATED_AT_PARAM) or False,
        }

    @api.model
    def register_webhook(self, bot_token=None, webhook_base_url=None):
        configuration = self.get_configuration()
        bot_token = bot_token if bot_token is not None else configuration["bot_token"]
        webhook_base_url = (
            webhook_base_url if webhook_base_url is not None else configuration["webhook_base_url"]
        )

        bot_token = (bot_token or "").strip()
        webhook_base_url = (webhook_base_url or "").strip()

        if not bot_token:
            raise UserError("Telegram bot token is required.")
        if not webhook_base_url:
            raise UserError("Telegram webhook base URL is required.")

        webhook_url = self._build_webhook_url(webhook_base_url)
        active_secret = self._generate_secret_token()

        try:
            client = self._get_client(bot_token)
            client.set_webhook(
                url=webhook_url,
                secret_token=active_secret,
                allowed_updates=list(self._ALLOWED_UPDATES),
            )
        except TelegramBotAPIError as exc:
            _logger.warning(
                "Telegram webhook registration failed for url %s: %s",
                webhook_url,
                exc.description,
            )
            raise UserError("Telegram webhook registration failed.") from exc
        except Exception as exc:
            _logger.exception(
                "Unexpected Telegram webhook registration failure for url %s",
                webhook_url,
            )
            raise UserError("Unexpected Telegram webhook registration failure.") from exc

        rotated_at = fields.Datetime.now()
        self._set_configuration(
            bot_token=bot_token,
            webhook_base_url=webhook_base_url,
            secret_token=active_secret,
            rotated_at=rotated_at,
        )
        _logger.info(
            "Telegram webhook registered for %s with secret %s",
            webhook_url,
            self._mask_value(active_secret),
        )
        return {
            "webhook_url": webhook_url,
            "secret_token": active_secret,
            "rotated_at": rotated_at,
        }

    @api.model
    def rotate_secret_and_register(self, bot_token=None, webhook_base_url=None):
        return self.register_webhook(
            bot_token=bot_token,
            webhook_base_url=webhook_base_url,
        )

    @api.model
    def _get_client(self, bot_token):
        return TelegramBotClient(bot_token)

    @api.model
    def _set_configuration(self, bot_token, webhook_base_url, secret_token, rotated_at):
        params = self.env["ir.config_parameter"].sudo()
        params.set_param(self._BOT_TOKEN_PARAM, bot_token)
        params.set_param(self._WEBHOOK_BASE_URL_PARAM, webhook_base_url)
        params.set_param(self._SECRET_TOKEN_PARAM, secret_token)
        params.set_param(self._ROTATED_AT_PARAM, fields.Datetime.to_string(rotated_at))

    @api.model
    def _build_webhook_url(self, webhook_base_url):
        base_url = (webhook_base_url or "").strip().rstrip("/")
        if not base_url:
            return ""
        if base_url.endswith(self._WEBHOOK_PATH):
            return base_url

        parts = urlsplit(base_url)
        path = parts.path.rstrip("/") + self._WEBHOOK_PATH
        return urlunsplit((parts.scheme, parts.netloc, path, "", ""))

    @api.model
    def _generate_secret_token(self):
        return secrets.token_urlsafe(32)

    @api.model
    def _mask_value(self, value):
        value = value or ""
        if len(value) <= 6:
            return "*" * len(value) if value else ""
        return f"{value[:6]}***"
