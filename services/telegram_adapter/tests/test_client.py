import json
import unittest

from telegram_adapter.client import TelegramBotClient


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


class TestTelegramBotClient(unittest.TestCase):
    def test_set_webhook_request_construction(self):
        opener = FakeOpener()
        client = TelegramBotClient("token-123", opener=opener)

        client.set_webhook(
            url="https://example.test/telegram/webhook",
            secret_token="secret-123",
            allowed_updates=["message", "edited_message"],
            drop_pending_updates=True,
        )

        request, timeout = opener.requests[0]
        self.assertEqual(timeout, 10)
        self.assertEqual(request.full_url, "https://api.telegram.org/bottoken-123/setWebhook")
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(
            json.loads(request.data.decode()),
            {
                "url": "https://example.test/telegram/webhook",
                "drop_pending_updates": True,
                "secret_token": "secret-123",
                "allowed_updates": ["message", "edited_message"],
            },
        )

    def test_outbound_moderation_methods_build_expected_payloads(self):
        opener = FakeOpener()
        client = TelegramBotClient("token-123", opener=opener)

        client.send_message(chat_id=-1001, text="Moderation warning")
        client.delete_message(chat_id=-1001, message_id=55)
        client.ban_chat_member(chat_id=-1001, user_id=77, revoke_messages=True)
        client.restrict_chat_member(
            chat_id=-1001,
            user_id=77,
            permissions={"can_send_messages": False},
            until_date=1700000000,
        )
        client.unban_chat_member(chat_id=-1001, user_id=77, only_if_banned=True)

        methods = [request.full_url.rsplit("/", 1)[-1] for request, _ in opener.requests]
        self.assertEqual(
            methods,
            [
                "sendMessage",
                "deleteMessage",
                "banChatMember",
                "restrictChatMember",
                "unbanChatMember",
            ],
        )

        payloads = [json.loads(request.data.decode()) for request, _ in opener.requests]
        self.assertEqual(payloads[0], {"chat_id": -1001, "text": "Moderation warning"})
        self.assertEqual(payloads[1], {"chat_id": -1001, "message_id": 55})
        self.assertEqual(payloads[2], {"chat_id": -1001, "user_id": 77, "revoke_messages": True})
        self.assertEqual(
            payloads[3],
            {
                "chat_id": -1001,
                "user_id": 77,
                "permissions": {"can_send_messages": False},
                "until_date": 1700000000,
            },
        )
        self.assertEqual(payloads[4], {"chat_id": -1001, "user_id": 77, "only_if_banned": True})

