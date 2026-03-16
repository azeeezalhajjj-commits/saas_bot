import unittest

from telegram_adapter.normalizer import TelegramUpdateNormalizationError, normalize_update


class TestTelegramNormalizer(unittest.TestCase):
    def test_message_update_normalizes_to_internal_schema(self):
        normalized = normalize_update(
            {
                "update_id": 10001,
                "message": {
                    "message_id": 42,
                    "date": 1700000000,
                    "text": "spam link",
                    "chat": {"id": -100123, "title": "Main Group", "type": "supergroup"},
                    "from": {"id": 555, "first_name": "Alice", "last_name": "Admin"},
                },
            }
        )

        self.assertEqual(normalized["source"], "telegram")
        self.assertEqual(normalized["event_type"], "message_created")
        self.assertEqual(normalized["external_event_id"], "10001")
        self.assertEqual(normalized["group_external_id"], "-100123")
        self.assertEqual(
            normalized["message"],
            {
                "external_message_id": "42",
                "external_user_id": "555",
                "author_name": "Alice Admin",
                "channel_name": "Main Group",
                "content": "spam link",
                "message_date": "2023-11-14T22:13:20Z",
            },
        )

    def test_edited_message_update_normalizes_when_present(self):
        normalized = normalize_update(
            {
                "update_id": 10002,
                "edited_message": {
                    "message_id": 43,
                    "date": 1700000600,
                    "caption": "edited caption",
                    "chat": {"id": -100321, "title": "Editors", "type": "supergroup"},
                    "from": {"id": 777, "username": "editor_user"},
                },
            }
        )

        self.assertEqual(normalized["event_type"], "message_edited")
        self.assertEqual(normalized["message"]["content"], "edited caption")
        self.assertEqual(normalized["message"]["author_name"], "editor_user")

    def test_unsupported_update_raises_error(self):
        with self.assertRaises(TelegramUpdateNormalizationError):
            normalize_update({"update_id": 10003, "callback_query": {"id": "cbq"}})

    def test_missing_sender_id_raises_error(self):
        with self.assertRaises(TelegramUpdateNormalizationError):
            normalize_update(
                {
                    "update_id": 10004,
                    "message": {
                        "message_id": 44,
                        "date": 1700001200,
                        "text": "missing sender",
                        "chat": {"id": -100444, "title": "Mods"},
                        "from": {"username": "mod_user"},
                    },
                }
            )
