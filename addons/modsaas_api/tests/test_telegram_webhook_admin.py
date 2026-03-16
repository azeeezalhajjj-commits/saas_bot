import json
import sys
from pathlib import Path
from unittest.mock import patch

from odoo.exceptions import UserError
from odoo.tests.common import TransactionCase

SERVICES_PATH = Path("/mnt/services")
if not SERVICES_PATH.exists():
    SERVICES_PATH = Path(__file__).resolve().parents[3] / "services"
if str(SERVICES_PATH) not in sys.path:
    sys.path.append(str(SERVICES_PATH))

from telegram_adapter.client import TelegramBotAPIError

from odoo.addons.modsaas_api.models import modsaas_telegram_webhook


class FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def read(self):
        return json.dumps(self._payload).encode()


class FakeOpener:
    def __init__(self, payload=None):
        self.payload = payload or {"ok": True, "result": True}
        self.requests = []

    def open(self, request, timeout=None):
        self.requests.append((request, timeout))
        return FakeResponse(self.payload)


class TestTelegramWebhookAdmin(TransactionCase):
    def setUp(self):
        super().setUp()
        self.service = self.env["modsaas.telegram.webhook.service"]
        self.params = self.env["ir.config_parameter"].sudo()

    def _settings(self):
        settings = self.env["res.config.settings"].create({})
        settings.modsaas_telegram_bot_token = "123456:test-token"
        settings.modsaas_telegram_webhook_base_url = "https://modsaas.example"
        return settings

    def test_set_webhook_request_payload_construction(self):
        opener = FakeOpener()
        client = self.service._get_client("123456:test-token")
        client._opener = opener

        client.set_webhook(
            url="https://modsaas.example/modsaas/webhook/telegram",
            secret_token="secret-123",
            allowed_updates=["message", "edited_message"],
            drop_pending_updates=False,
        )

        request, _timeout = opener.requests[0]
        self.assertEqual(
            json.loads(request.data.decode()),
            {
                "url": "https://modsaas.example/modsaas/webhook/telegram",
                "drop_pending_updates": False,
                "secret_token": "secret-123",
                "allowed_updates": ["message", "edited_message"],
            },
        )

    def test_delete_webhook_helper_request_payload_construction(self):
        opener = FakeOpener()
        client = self.service._get_client("123456:test-token")
        client._opener = opener

        client.delete_webhook(drop_pending_updates=True)

        request, _timeout = opener.requests[0]
        self.assertIn("/deleteWebhook", request.full_url)
        self.assertEqual(json.loads(request.data.decode()), {"drop_pending_updates": True})

    def test_registration_action_success_path_persists_configuration(self):
        settings = self._settings()
        fixed_secret = "fixed-secret-token"

        with patch.object(type(self.service), "_generate_secret_token", return_value=fixed_secret), patch.object(
            type(self.service), "_get_client"
        ) as get_client:
            get_client.return_value.set_webhook.return_value = True
            settings.action_register_telegram_webhook()

        self.assertEqual(self.params.get_param("modsaas.telegram.bot_token"), "123456:test-token")
        self.assertEqual(self.params.get_param("modsaas.telegram.webhook_base_url"), "https://modsaas.example")
        self.assertEqual(self.params.get_param("modsaas.telegram.secret_token"), fixed_secret)
        self.assertTrue(self.params.get_param("modsaas.telegram.last_rotation"))
        get_client.return_value.set_webhook.assert_called_once_with(
            url="https://modsaas.example/modsaas/webhook/telegram",
            secret_token=fixed_secret,
            allowed_updates=["message", "edited_message"],
        )

    def test_failed_registration_does_not_persist_rotated_secret(self):
        self.params.set_param("modsaas.telegram.secret_token", "old-secret-token")
        settings = self._settings()

        with patch.object(type(self.service), "_generate_secret_token", return_value="new-secret-token"), patch.object(
            type(self.service), "_get_client"
        ) as get_client, self.assertLogs(
            "odoo.addons.modsaas_api.models.modsaas_telegram_webhook", level="WARNING"
        ) as logs:
            get_client.return_value.set_webhook.side_effect = TelegramBotAPIError(
                "setWebhook", "Bad Request: invalid webhook"
            )
            with self.assertRaises(UserError):
                settings.action_rotate_telegram_webhook_secret()

        self.assertEqual(self.params.get_param("modsaas.telegram.secret_token"), "old-secret-token")
        self.assertTrue(all("new-secret-token" not in message for message in logs.output))

    def test_rotation_generates_new_secret_and_reregisters(self):
        settings = self._settings()

        with patch.object(type(self.service), "_generate_secret_token", return_value="rotated-secret"), patch.object(
            type(self.service), "_get_client"
        ) as get_client:
            get_client.return_value.set_webhook.return_value = True
            settings.action_rotate_telegram_webhook_secret()

        self.assertEqual(self.params.get_param("modsaas.telegram.secret_token"), "rotated-secret")
        get_client.return_value.set_webhook.assert_called_once_with(
            url="https://modsaas.example/modsaas/webhook/telegram",
            secret_token="rotated-secret",
            allowed_updates=["message", "edited_message"],
        )

    def test_configuration_values_are_read_from_config_parameters(self):
        self.params.set_param("modsaas.telegram.bot_token", "bot-token")
        self.params.set_param("modsaas.telegram.webhook_base_url", "https://modsaas.example/root")
        self.params.set_param("modsaas.telegram.secret_token", "super-secret")
        self.params.set_param("modsaas.telegram.last_rotation", "2026-03-16 03:00:00")

        configuration = self.service.get_configuration()

        self.assertEqual(configuration["bot_token"], "bot-token")
        self.assertEqual(configuration["webhook_url"], "https://modsaas.example/root/modsaas/webhook/telegram")
        self.assertEqual(configuration["secret_token"], "super-secret")
        self.assertEqual(configuration["last_rotation_at"], "2026-03-16 03:00:00")

    def test_secrets_are_masked_in_user_facing_data(self):
        self.assertEqual(self.service._mask_value(""), "")
        self.assertEqual(self.service._mask_value("123456"), "******")
        self.assertEqual(self.service._mask_value("1234567890abcdef"), "123456***")

    def test_register_action_does_not_log_full_secret(self):
        settings = self._settings()

        with patch.object(type(self.service), "_generate_secret_token", return_value="secret-token-value"), patch.object(
            type(self.service), "_get_client"
        ) as get_client, patch.object(modsaas_telegram_webhook._logger, "info") as logger_info:
            get_client.return_value.set_webhook.return_value = True
            settings.action_register_telegram_webhook()

        logger_info.assert_called_once()
        log_args = logger_info.call_args.args
        self.assertNotIn("secret-token-value", " ".join(str(arg) for arg in log_args))
        self.assertIn("secret***", " ".join(str(arg) for arg in log_args))
