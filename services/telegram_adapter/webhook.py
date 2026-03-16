import hmac
import json

from .normalizer import TelegramUpdateNormalizationError, normalize_update
from .schemas import SECRET_TOKEN_HEADER


class TelegramWebhookError(Exception):
    def __init__(self, code, message):
        self.code = code
        self.message = message
        super().__init__(message)


def verify_webhook_request(headers, secret_token=None):
    if not secret_token:
        return True

    received_token = _get_header(headers, SECRET_TOKEN_HEADER)
    if not received_token or not hmac.compare_digest(received_token, secret_token):
        raise TelegramWebhookError("auth_failed", "Invalid Telegram webhook secret token.")
    return True


def parse_and_normalize_webhook(body, headers, secret_token=None):
    verify_webhook_request(headers, secret_token=secret_token)
    update = _parse_json_body(body)
    try:
        return normalize_update(update)
    except TelegramUpdateNormalizationError as exc:
        raise TelegramWebhookError("validation_failed", str(exc)) from exc


def _parse_json_body(body):
    try:
        payload = json.loads(body.decode() if isinstance(body, bytes) else body)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise TelegramWebhookError("validation_failed", "Telegram webhook body must contain valid JSON.") from exc

    if not isinstance(payload, dict):
        raise TelegramWebhookError("validation_failed", "Telegram webhook body must be a JSON object.")
    return payload


def _get_header(headers, key):
    if hasattr(headers, "get"):
        return headers.get(key)
    return None

