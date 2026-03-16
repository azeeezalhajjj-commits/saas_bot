import unittest

from telegram_adapter.webhook import TelegramWebhookError, parse_and_normalize_webhook, verify_webhook_request


class TestTelegramWebhook(unittest.TestCase):
    def test_secret_token_verification(self):
        self.assertTrue(
            verify_webhook_request(
                headers={"X-Telegram-Bot-Api-Secret-Token": "expected-secret"},
                secret_token="expected-secret",
            )
        )

        with self.assertRaises(TelegramWebhookError):
            verify_webhook_request(
                headers={"X-Telegram-Bot-Api-Secret-Token": "wrong-secret"},
                secret_token="expected-secret",
            )

    def test_malformed_webhook_payload_is_rejected(self):
        with self.assertRaises(TelegramWebhookError) as exc:
            parse_and_normalize_webhook(
                body=b"{invalid-json",
                headers={"X-Telegram-Bot-Api-Secret-Token": "secret"},
                secret_token="secret",
            )

        self.assertEqual(exc.exception.code, "validation_failed")

    def test_valid_webhook_payload_is_normalized(self):
        normalized = parse_and_normalize_webhook(
            body=(
                b'{"update_id":10004,"message":{"message_id":44,"date":1700001200,'
                b'"text":"remove this","chat":{"id":-100444,"title":"Mods"},'
                b'"from":{"id":888,"first_name":"Mod"}}}'
            ),
            headers={"X-Telegram-Bot-Api-Secret-Token": "secret"},
            secret_token="secret",
        )

        self.assertEqual(normalized["external_event_id"], "10004")
        self.assertEqual(normalized["message"]["external_message_id"], "44")
        self.assertEqual(normalized["message"]["author_name"], "Mod")
