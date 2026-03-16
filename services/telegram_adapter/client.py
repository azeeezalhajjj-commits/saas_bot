import json
import urllib.request


class TelegramBotAPIError(Exception):
    def __init__(self, method_name, description, error_code=None):
        self.method_name = method_name
        self.description = description
        self.error_code = error_code
        message = f"Telegram Bot API error calling {method_name}: {description}"
        super().__init__(message)


class TelegramBotClient:
    def __init__(self, token, base_url="https://api.telegram.org", timeout=10, opener=None):
        self._token = token
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._opener = opener or urllib.request.build_opener()

    def get_me(self):
        return self._request("getMe")

    def set_webhook(self, url, secret_token=None, allowed_updates=None, drop_pending_updates=False):
        payload = {
            "url": url,
            "drop_pending_updates": drop_pending_updates,
        }
        if secret_token:
            payload["secret_token"] = secret_token
        if allowed_updates is not None:
            payload["allowed_updates"] = allowed_updates
        return self._request("setWebhook", payload)

    def delete_webhook(self, drop_pending_updates=False):
        return self._request(
            "deleteWebhook",
            {"drop_pending_updates": drop_pending_updates},
        )

    def send_message(self, chat_id, text, reply_to_message_id=None):
        payload = {
            "chat_id": chat_id,
            "text": text,
        }
        if reply_to_message_id is not None:
            payload["reply_to_message_id"] = reply_to_message_id
        return self._request("sendMessage", payload)

    def delete_message(self, chat_id, message_id):
        return self._request(
            "deleteMessage",
            {
                "chat_id": chat_id,
                "message_id": message_id,
            },
        )

    def ban_chat_member(self, chat_id, user_id, until_date=None, revoke_messages=None):
        payload = {
            "chat_id": chat_id,
            "user_id": user_id,
        }
        if until_date is not None:
            payload["until_date"] = until_date
        if revoke_messages is not None:
            payload["revoke_messages"] = revoke_messages
        return self._request("banChatMember", payload)

    def restrict_chat_member(self, chat_id, user_id, permissions, until_date=None):
        payload = {
            "chat_id": chat_id,
            "user_id": user_id,
            "permissions": permissions,
        }
        if until_date is not None:
            payload["until_date"] = until_date
        return self._request("restrictChatMember", payload)

    def unban_chat_member(self, chat_id, user_id, only_if_banned=None):
        payload = {
            "chat_id": chat_id,
            "user_id": user_id,
        }
        if only_if_banned is not None:
            payload["only_if_banned"] = only_if_banned
        return self._request("unbanChatMember", payload)

    def _request(self, method_name, payload=None):
        request = urllib.request.Request(
            url=f"{self._base_url}/bot{self._token}/{method_name}",
            data=json.dumps(payload or {}).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        response = self._opener.open(request, timeout=self._timeout)
        response_data = json.loads(response.read().decode())
        if not response_data.get("ok"):
            raise TelegramBotAPIError(
                method_name=method_name,
                description=response_data.get("description", "Unknown Telegram API error."),
                error_code=response_data.get("error_code"),
            )
        return response_data.get("result")

