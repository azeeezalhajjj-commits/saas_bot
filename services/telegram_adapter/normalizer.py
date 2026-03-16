from datetime import datetime, timezone

from .schemas import SUPPORTED_UPDATE_FIELDS


class TelegramUpdateNormalizationError(Exception):
    pass


def normalize_update(update):
    if not isinstance(update, dict):
        raise TelegramUpdateNormalizationError("Telegram update payload must be an object.")

    update_id = update.get("update_id")
    if isinstance(update_id, bool) or not isinstance(update_id, int):
        raise TelegramUpdateNormalizationError("Telegram update_id is required and must be an integer.")

    update_field = _get_supported_update_field(update)
    message = update.get(update_field)
    if not isinstance(message, dict):
        raise TelegramUpdateNormalizationError("Telegram update message payload must be an object.")

    chat = message.get("chat") or {}
    sender = message.get("from") or {}
    message_id = message.get("message_id")
    chat_id = chat.get("id")
    message_date = message.get("date")

    if isinstance(message_id, bool) or not isinstance(message_id, int):
        raise TelegramUpdateNormalizationError("Telegram message_id is required and must be an integer.")
    if isinstance(chat_id, bool) or not isinstance(chat_id, int):
        raise TelegramUpdateNormalizationError("Telegram chat.id is required and must be an integer.")
    if isinstance(message_date, bool) or not isinstance(message_date, int):
        raise TelegramUpdateNormalizationError("Telegram message.date is required and must be an integer.")
    if isinstance(sender.get("id"), bool) or not isinstance(sender.get("id"), int):
        raise TelegramUpdateNormalizationError("Telegram message.from.id is required and must be an integer.")

    return {
        "source": "telegram",
        "event_type": "message_created" if update_field == "message" else "message_edited",
        "external_event_id": str(update_id),
        "group_external_id": str(chat_id),
        "message": {
            "external_message_id": str(message_id),
            "external_user_id": _string_or_false(sender.get("id")),
            "author_name": _display_name(sender),
            "channel_name": _channel_name(chat),
            "content": message.get("text") or message.get("caption") or "",
            "message_date": _iso_timestamp(message_date),
        },
    }


def _get_supported_update_field(update):
    present_fields = [field_name for field_name in SUPPORTED_UPDATE_FIELDS if field_name in update]
    if not present_fields:
        raise TelegramUpdateNormalizationError("Telegram update type is not supported.")
    return present_fields[0]


def _display_name(sender):
    first_name = sender.get("first_name")
    last_name = sender.get("last_name")
    if first_name and last_name:
        return f"{first_name} {last_name}"
    if first_name:
        return first_name
    if sender.get("username"):
        return sender["username"]
    return "Unknown Telegram User"


def _channel_name(chat):
    return chat.get("title") or chat.get("username") or str(chat.get("id"))


def _iso_timestamp(timestamp):
    return datetime.fromtimestamp(timestamp, tz=timezone.utc).isoformat().replace("+00:00", "Z")


def _string_or_false(value):
    if value is None:
        return False
    return str(value)
