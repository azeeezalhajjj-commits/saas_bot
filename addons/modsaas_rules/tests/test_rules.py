import sys
from pathlib import Path
from unittest.mock import patch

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


class TestModSaaSRules(TransactionCase):
    def setUp(self):
        super().setUp()
        partner = self.env["res.partner"].create({"name": "Rule Customer"})
        self.workspace = self.env["modsaas.workspace"].create(
            {
                "name": "Rules Workspace",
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
                "author_external_id": "777001",
                "author_name": "Telegram User",
                "content": "spam link detected",
            }
        )
        self.discord_message = self.env["modsaas.message"].create(
            {
                "workspace_id": self.workspace.id,
                "platform": "discord",
                "external_message_id": "rule-msg-2",
                "author_name": "Discord User",
                "content": "normal discussion",
            }
        )

    def test_rule_creation(self):
        rule = self.env["modsaas.rule"].create(
            {
                "name": "Always Review",
                "workspace_id": self.workspace.id,
                "platform": "telegram",
                "match_type": "always",
                "severity": "high",
                "action_type": "create_case",
            }
        )

        self.assertTrue(rule.active)
        self.assertEqual(rule.sequence, 10)
        self.assertEqual(rule.match_type, "always")
        self.assertEqual(rule.action_type, "create_case")

    def test_always_rule_matches_message(self):
        rule = self.env["modsaas.rule"].create(
            {
                "name": "Always Match",
                "workspace_id": self.workspace.id,
                "platform": "telegram",
                "match_type": "always",
                "action_type": "create_violation",
                "severity": "medium",
            }
        )

        self.assertTrue(rule._matches_message(self.telegram_message))

    def test_content_contains_matches_message(self):
        rule = self.env["modsaas.rule"].create(
            {
                "name": "Contains Spam",
                "workspace_id": self.workspace.id,
                "platform": "telegram",
                "match_type": "content_contains",
                "match_value": "spam",
                "action_type": "create_violation",
                "severity": "high",
            }
        )

        self.assertTrue(rule._matches_message(self.telegram_message))
        self.assertFalse(rule._matches_message(self.discord_message))

    def test_platform_is_matches_message(self):
        rule = self.env["modsaas.rule"].create(
            {
                "name": "Discord Rule",
                "workspace_id": self.workspace.id,
                "platform": "discord",
                "match_type": "platform_is",
                "action_type": "create_case",
                "severity": "low",
            }
        )

        self.assertTrue(rule._matches_message(self.discord_message))
        self.assertFalse(rule._matches_message(self.telegram_message))

    def test_inactive_rule_is_ignored(self):
        rule = self.env["modsaas.rule"].create(
            {
                "name": "Inactive Spam Rule",
                "active": False,
                "workspace_id": self.workspace.id,
                "platform": "telegram",
                "match_type": "always",
                "action_type": "create_violation",
                "severity": "medium",
            }
        )

        self.assertFalse(rule._matches_message(self.telegram_message))
        self.assertFalse(rule._apply_to_message(self.telegram_message))

    def test_action_types_return_expected_results(self):
        actions = {
            "create_violation": "low",
            "create_case": "high",
            "create_both": "critical",
        }

        for action_type, severity in actions.items():
            rule = self.env["modsaas.rule"].create(
                {
                    "name": f"Rule {action_type}",
                    "workspace_id": self.workspace.id,
                    "platform": "telegram",
                    "match_type": "always",
                    "action_type": action_type,
                    "severity": severity,
                    "note": f"Note for {action_type}",
                }
            )

            self.assertTrue(rule._apply_to_message(self.telegram_message))

            violation = self.env["modsaas.violation"].search(
                [("message_id", "=", self.telegram_message.id), ("rule_id", "=", rule.id)],
                limit=1,
            )
            case = self.env["modsaas.case"].search(
                [("message_id", "=", self.telegram_message.id), ("rule_id", "=", rule.id)],
                limit=1,
            )

            if action_type in ("create_violation", "create_both"):
                self.assertTrue(violation)
                self.assertEqual(violation.severity, severity)
                self.assertEqual(violation.note, rule.name)
            else:
                self.assertFalse(violation)

            if action_type in ("create_case", "create_both"):
                self.assertTrue(case)
                self.assertEqual(case.state, "new")
                self.assertEqual(case.action_taken, "none")
            else:
                self.assertFalse(case)

    def test_apply_to_message_is_idempotent(self):
        rule = self.env["modsaas.rule"].create(
            {
                "name": "Idempotent Rule",
                "workspace_id": self.workspace.id,
                "platform": "telegram",
                "match_type": "always",
                "action_type": "create_both",
                "severity": "critical",
            }
        )

        rule._apply_to_message(self.telegram_message)
        rule._apply_to_message(self.telegram_message)

        self.assertEqual(
            self.env["modsaas.violation"].search_count(
                [("message_id", "=", self.telegram_message.id), ("rule_id", "=", rule.id)]
            ),
            1,
        )
        self.assertEqual(
            self.env["modsaas.case"].search_count(
                [("message_id", "=", self.telegram_message.id), ("rule_id", "=", rule.id)]
            ),
            1,
        )

    def test_auto_delete_issues_correct_adapter_call(self):
        client = FakeTelegramClient()
        rule = self.env["modsaas.rule"].create(
            {
                "name": "Auto Delete Telegram Rule",
                "workspace_id": self.workspace.id,
                "platform": "telegram",
                "match_type": "always",
                "action_type": "auto_delete_message",
                "severity": "high",
            }
        )

        with patch.object(type(self.env["modsaas.case"]), "_get_telegram_client", return_value=client):
            applied = rule._apply_to_message(self.telegram_message)

        self.assertTrue(applied)
        self.assertEqual(
            client.calls,
            [("delete_message", {"chat_id": -1001234567890, "message_id": 501})],
        )
        case = self.env["modsaas.case"].search(
            [("message_id", "=", self.telegram_message.id), ("rule_id", "=", rule.id)],
            limit=1,
        )
        violation = self.env["modsaas.violation"].search(
            [("message_id", "=", self.telegram_message.id), ("rule_id", "=", rule.id)],
            limit=1,
        )
        self.assertTrue(case)
        self.assertTrue(violation)
        self.assertEqual(case.state, "actioned")
        self.assertEqual(case.action_taken, "removed")
        self.assertEqual(case.resolution_note, "Telegram message deleted.")

    def test_auto_warn_issues_correct_adapter_call(self):
        client = FakeTelegramClient()
        rule = self.env["modsaas.rule"].create(
            {
                "name": "Auto Warn Telegram Rule",
                "workspace_id": self.workspace.id,
                "platform": "telegram",
                "match_type": "always",
                "action_type": "auto_warn_user",
                "severity": "medium",
                "note": "Automated warning",
            }
        )

        with patch.object(type(self.env["modsaas.case"]), "_get_telegram_client", return_value=client):
            applied = rule._apply_to_message(self.telegram_message)

        self.assertTrue(applied)
        self.assertEqual(
            client.calls,
            [
                (
                    "send_message",
                    {
                        "chat_id": -1001234567890,
                        "text": "Your message violated moderation policy.",
                        "reply_to_message_id": 501,
                    },
                )
            ],
        )
        case = self.env["modsaas.case"].search(
            [("message_id", "=", self.telegram_message.id), ("rule_id", "=", rule.id)],
            limit=1,
        )
        violation = self.env["modsaas.violation"].search(
            [("message_id", "=", self.telegram_message.id), ("rule_id", "=", rule.id)],
            limit=1,
        )
        self.assertTrue(case)
        self.assertTrue(violation)
        self.assertEqual(case.state, "actioned")
        self.assertEqual(case.action_taken, "warned")
        self.assertEqual(case.resolution_note, "Your message violated moderation policy.")

    def test_auto_enforcement_failure_does_not_mark_success(self):
        rule = self.env["modsaas.rule"].create(
            {
                "name": "Failing Auto Delete Rule",
                "workspace_id": self.workspace.id,
                "platform": "telegram",
                "match_type": "always",
                "action_type": "auto_delete_message",
                "severity": "critical",
            }
        )

        with patch.object(type(self.env["modsaas.case"]), "_get_telegram_client") as get_client, self.assertLogs(
            "odoo.addons.modsaas_moderation.models.modsaas_case", level="WARNING"
        ) as logs:
            get_client.return_value.delete_message.side_effect = TelegramBotAPIError(
                "deleteMessage", "Bad Request: message can't be deleted"
            )
            applied = rule._apply_to_message(self.telegram_message)

        self.assertTrue(applied)
        case = self.env["modsaas.case"].search(
            [("message_id", "=", self.telegram_message.id), ("rule_id", "=", rule.id)],
            limit=1,
        )
        self.assertTrue(case)
        self.assertEqual(case.state, "new")
        self.assertEqual(case.action_taken, "none")
        self.assertFalse(case.resolution_note)
        self.assertTrue(any("deleteMessage" in message for message in logs.output))

    def test_auto_enforcement_skips_non_telegram_messages(self):
        rule = self.env["modsaas.rule"].create(
            {
                "name": "Auto Warn Discord Rule",
                "workspace_id": self.workspace.id,
                "platform": "discord",
                "match_type": "always",
                "action_type": "auto_warn_user",
                "severity": "medium",
            }
        )

        with patch.object(type(self.env["modsaas.case"]), "_get_telegram_client") as get_client:
            applied = rule._apply_to_message(self.discord_message)

        self.assertTrue(applied)
        get_client.assert_not_called()
        case = self.env["modsaas.case"].search(
            [("message_id", "=", self.discord_message.id), ("rule_id", "=", rule.id)],
            limit=1,
        )
        violation = self.env["modsaas.violation"].search(
            [("message_id", "=", self.discord_message.id), ("rule_id", "=", rule.id)],
            limit=1,
        )
        self.assertTrue(case)
        self.assertTrue(violation)
        self.assertEqual(case.state, "new")
        self.assertEqual(case.action_taken, "none")
