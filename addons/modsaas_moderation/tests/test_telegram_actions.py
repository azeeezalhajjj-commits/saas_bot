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


class FakeTelegramClient:
    def __init__(self):
        self.calls = []

    def delete_message(self, **kwargs):
        self.calls.append(("delete_message", kwargs))
        return True

    def send_message(self, **kwargs):
        self.calls.append(("send_message", kwargs))
        return {"message_id": 9001}

    def restrict_chat_member(self, **kwargs):
        self.calls.append(("restrict_chat_member", kwargs))
        return True

    def ban_chat_member(self, **kwargs):
        self.calls.append(("ban_chat_member", kwargs))
        return True


class TestTelegramModerationActions(TransactionCase):
    def setUp(self):
        super().setUp()
        partner = self.env["res.partner"].create({"name": "Telegram Moderation Customer"})
        self.workspace = self.env["modsaas.workspace"].create(
            {
                "name": "Telegram Moderation Workspace",
                "partner_id": partner.id,
                "owner_id": self.env.ref("base.user_admin").id,
                "company_id": self.env.company.id,
                "state": "active",
            }
        )
        self.telegram_message = self.env["modsaas.message"].create(
            {
                "workspace_id": self.workspace.id,
                "platform": "telegram",
                "external_message_id": "501",
                "external_group_id": "-1001234567890",
                "external_group_name": "Telegram Group",
                "author_external_id": "777001",
                "author_name": "Telegram User",
                "content": "Flagged telegram content",
            }
        )
        self.case = self.env["modsaas.case"].create(
            {
                "name": "Telegram Case",
                "workspace_id": self.workspace.id,
                "message_id": self.telegram_message.id,
                "state": "new",
                "severity": "high",
            }
        )
        self.other_message = self.env["modsaas.message"].create(
            {
                "workspace_id": self.workspace.id,
                "platform": "other",
                "external_message_id": "other-1",
                "author_name": "Other User",
                "content": "Other platform content",
            }
        )
        self.other_case = self.env["modsaas.case"].create(
            {
                "name": "Other Case",
                "workspace_id": self.workspace.id,
                "message_id": self.other_message.id,
                "state": "new",
                "severity": "medium",
            }
        )

    def test_delete_action_issues_correct_api_call(self):
        client = FakeTelegramClient()

        with patch.object(type(self.case), "_get_telegram_client", return_value=client):
            self.case.action_delete_telegram_message()

        self.assertEqual(
            client.calls,
            [("delete_message", {"chat_id": -1001234567890, "message_id": 501})],
        )
        self.assertEqual(self.case.state, "actioned")
        self.assertEqual(self.case.action_taken, "removed")
        self.assertEqual(self.case.resolution_note, "Telegram message deleted.")

    def test_warn_action_issues_correct_api_call(self):
        client = FakeTelegramClient()
        self.case.resolution_note = "Please stop posting banned content."

        with patch.object(type(self.case), "_get_telegram_client", return_value=client):
            self.case.action_warn_telegram_user()

        self.assertEqual(
            client.calls,
            [
                (
                    "send_message",
                    {
                        "chat_id": -1001234567890,
                        "text": "Please stop posting banned content.",
                        "reply_to_message_id": 501,
                    },
                )
            ],
        )
        self.assertEqual(self.case.state, "actioned")
        self.assertEqual(self.case.action_taken, "warned")
        self.assertEqual(self.case.resolution_note, "Please stop posting banned content.")

    def test_mute_action_issues_correct_api_call(self):
        client = FakeTelegramClient()

        with patch.object(type(self.case), "_get_telegram_client", return_value=client):
            self.case.action_mute_telegram_user()

        method_name, payload = client.calls[0]
        self.assertEqual(method_name, "restrict_chat_member")
        self.assertEqual(payload["chat_id"], -1001234567890)
        self.assertEqual(payload["user_id"], 777001)
        self.assertFalse(payload["permissions"]["can_send_messages"])
        self.assertEqual(self.case.state, "actioned")
        self.assertEqual(self.case.action_taken, "muted")
        self.assertEqual(self.case.resolution_note, "Telegram user muted.")

    def test_ban_action_issues_correct_api_call(self):
        client = FakeTelegramClient()

        with patch.object(type(self.case), "_get_telegram_client", return_value=client):
            self.case.action_ban_telegram_user()

        self.assertEqual(
            client.calls,
            [
                (
                    "ban_chat_member",
                    {
                        "chat_id": -1001234567890,
                        "user_id": 777001,
                        "revoke_messages": True,
                    },
                )
            ],
        )
        self.assertEqual(self.case.state, "actioned")
        self.assertEqual(self.case.action_taken, "banned")
        self.assertEqual(self.case.resolution_note, "Telegram user banned.")

    def test_failed_telegram_api_call_leaves_case_in_safe_state(self):
        with patch.object(type(self.case), "_get_telegram_client") as get_client, self.assertLogs(
            "odoo.addons.modsaas_moderation.models.modsaas_case", level="WARNING"
        ) as logs:
            get_client.return_value.delete_message.side_effect = TelegramBotAPIError(
                "deleteMessage", "Bad Request: message can't be deleted"
            )
            with self.assertRaises(UserError):
                self.case.action_delete_telegram_message()

        self.assertEqual(self.case.state, "new")
        self.assertEqual(self.case.action_taken, "none")
        self.assertFalse(self.case.resolution_note)
        self.assertTrue(any("deleteMessage" in message for message in logs.output))

    def test_non_telegram_records_reject_telegram_specific_actions(self):
        with self.assertRaises(UserError):
            self.other_case.action_delete_telegram_message()
        with self.assertRaises(UserError):
            self.other_case.action_warn_telegram_user()
        with self.assertRaises(UserError):
            self.other_case.action_mute_telegram_user()
        with self.assertRaises(UserError):
            self.other_case.action_ban_telegram_user()

    def test_get_telegram_client_uses_shared_webhook_token_parameter(self):
        self.env["ir.config_parameter"].sudo().set_param(
            "modsaas.telegram.bot_token",
            "123456:test-token",
        )

        client = self.case._get_telegram_client()

        self.assertEqual(client._token, "123456:test-token")
