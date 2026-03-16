import hmac
import json
import sys
from datetime import datetime
from pathlib import Path

from odoo import http
from odoo.http import request

SERVICES_PATH = Path("/mnt/services")
if not SERVICES_PATH.exists():
    SERVICES_PATH = Path(__file__).resolve().parents[3] / "services"
if str(SERVICES_PATH) not in sys.path:
    sys.path.append(str(SERVICES_PATH))

from telegram_adapter.webhook import TelegramWebhookError, parse_and_normalize_webhook


class ModSaaSWebhookController(http.Controller):
    _TOKEN_PARAM = "modsaas_api.webhook_bearer_token"
    _TELEGRAM_SECRET_PARAM = "modsaas.telegram.secret_token"
    _REQUIRED_FIELDS = {
        "workspace_id": int,
        "source": str,
        "external_event_id": str,
        "event_type": str,
        "author_name": str,
    }
    _OPTIONAL_STRING_FIELDS = (
        "external_group_id",
        "external_group_name",
        "external_message_id",
        "author_external_id",
        "normalized_content",
        "occurred_at",
    )

    @http.route(
        "/modsaas/webhook/inbound",
        type="http",
        auth="public",
        methods=["POST"],
        csrf=False,
        save_session=False,
    )
    def webhook_inbound(self):
        if not self._is_authorized():
            return self._json_error("auth_failed", "Invalid bearer token.", status=401)

        try:
            payload = request.get_json_data()
        except json.JSONDecodeError:
            return self._validation_error(["Request body must contain valid JSON."])

        return self._process_inbound_payload(payload)

    @http.route(
        "/modsaas/webhook/telegram",
        type="http",
        auth="public",
        methods=["POST"],
        csrf=False,
        save_session=False,
    )
    def webhook_telegram(self):
        secret_token = request.env["ir.config_parameter"].sudo().get_param(self._TELEGRAM_SECRET_PARAM)
        try:
            normalized_event = parse_and_normalize_webhook(
                body=request.httprequest.get_data(),
                headers=request.httprequest.headers,
                secret_token=secret_token,
            )
        except TelegramWebhookError as exc:
            if exc.code == "auth_failed":
                return self._json_error(exc.code, exc.message, status=401)
            return self._validation_error([exc.message])

        workspace = self._resolve_group_workspace(
            platform="telegram",
            external_group_id=normalized_event["group_external_id"],
        ).workspace_id
        if not workspace:
            return self._validation_error(["Telegram chat.id is not mapped to a workspace."])

        return self._process_inbound_payload(
            self._payload_from_telegram_event(normalized_event, workspace.id)
        )

    def _process_inbound_payload(self, payload):
        errors = self._validate_payload(payload)
        if errors:
            return self._validation_error(errors)

        event_model = request.env["modsaas.inbound.event"].sudo()
        source = payload["source"].strip().lower()
        external_event_id = payload["external_event_id"].strip()
        event = event_model.search(
            [
                ("source", "=", source),
                ("external_event_id", "=", external_event_id),
            ],
            limit=1,
        )
        if event:
            return request.make_json_response(
                {
                    "status": "duplicate",
                    "code": "duplicate_delivery",
                    "event_id": event.id,
                    "message_id": event.message_id.id or False,
                    "processing_state": event.processing_state,
                }
            )

        workspace = request.env["modsaas.workspace"].sudo().browse(payload["workspace_id"])
        if not workspace.exists():
            return self._validation_error(["workspace_id must reference an existing workspace."])

        group_workspace_error = self._validate_group_workspace(payload, workspace)
        if group_workspace_error:
            return self._validation_error([group_workspace_error])

        event_vals = self._prepare_event_vals(payload, workspace.id)
        event = event_model.create(event_vals)
        messages = event.action_process_message_sync()
        return request.make_json_response(
            {
                "status": "success",
                "code": "event_processed",
                "event_id": event.id,
                "message_id": messages[:1].id or False,
                "processing_state": event.processing_state,
            },
            status=201,
        )

    def _is_authorized(self):
        configured_token = request.env["ir.config_parameter"].sudo().get_param(self._TOKEN_PARAM)
        authorization = request.httprequest.headers.get("Authorization", "")
        token = authorization.removeprefix("Bearer ").strip() if authorization.startswith("Bearer ") else ""
        return bool(configured_token and token and hmac.compare_digest(token, configured_token))

    def _validate_payload(self, payload):
        errors = []
        if not isinstance(payload, dict):
            return ["JSON body must be an object."]

        for field_name, expected_type in self._REQUIRED_FIELDS.items():
            value = payload.get(field_name)
            if isinstance(value, bool) or not isinstance(value, expected_type):
                errors.append(f"{field_name} is required and must be a {expected_type.__name__}.")
                continue
            if expected_type is str and not value.strip():
                errors.append(f"{field_name} is required and must not be empty.")

        for field_name in self._OPTIONAL_STRING_FIELDS:
            value = payload.get(field_name)
            if value is not None and not isinstance(value, str):
                errors.append(f"{field_name} must be a string when provided.")

        return errors

    def _prepare_event_vals(self, payload, workspace_id):
        source = payload["source"].strip().lower()
        vals = {
            "workspace_id": workspace_id,
            "source": source,
            "external_event_id": payload["external_event_id"].strip(),
            "external_message_id": (payload.get("external_message_id") or "").strip() or False,
            "event_type": payload["event_type"].strip(),
            "author_name": payload["author_name"].strip(),
            "author_external_id": (payload.get("author_external_id") or "").strip() or False,
            "external_group_id": (payload.get("external_group_id") or "").strip() or False,
            "external_group_name": (payload.get("external_group_name") or "").strip() or False,
            "normalized_content": payload.get("normalized_content"),
            "processing_state": "processed",
            "raw_payload": json.dumps(payload, sort_keys=True),
        }
        if payload.get("occurred_at"):
            vals["occurred_at"] = payload["occurred_at"]
        return vals

    def _resolve_group_workspace(self, platform, external_group_id):
        if not external_group_id:
            return request.env["modsaas.group.connection"]

        group_connections = request.env["modsaas.group.connection"].sudo().search(
            [
                ("platform", "=", platform),
                ("external_group_id", "=", external_group_id),
                ("state", "in", ("connected", "draft", "paused")),
            ],
            limit=2,
        )
        if len(group_connections) > 1:
            return request.env["modsaas.group.connection"]
        return group_connections

    def _validate_group_workspace(self, payload, workspace):
        source = payload["source"].strip().lower()
        external_group_id = (payload.get("external_group_id") or "").strip()
        if source != "telegram" or not external_group_id:
            return False

        group_connection = self._resolve_group_workspace("telegram", external_group_id)
        if not group_connection:
            return "external_group_id must reference a mapped Telegram group."
        if group_connection.workspace_id != workspace:
            return "workspace_id does not match the mapped Telegram group."
        return False

    def _payload_from_telegram_event(self, normalized_event, workspace_id):
        message = normalized_event["message"]
        event_type = {
            "message_created": "message.created",
            "message_edited": "message.edited",
        }.get(normalized_event["event_type"], "message.created")
        occurred_at = False
        if message.get("message_date"):
            occurred_at = datetime.fromisoformat(
                message["message_date"].replace("Z", "+00:00")
            ).strftime("%Y-%m-%d %H:%M:%S")
        return {
            "workspace_id": workspace_id,
            "source": normalized_event["source"],
            "external_event_id": normalized_event["external_event_id"],
            "external_message_id": message["external_message_id"],
            "event_type": event_type,
            "external_group_id": normalized_event["group_external_id"],
            "external_group_name": message["channel_name"],
            "author_external_id": message["external_user_id"] or False,
            "author_name": message["author_name"],
            "normalized_content": message["content"],
            "occurred_at": occurred_at,
        }

    def _json_error(self, code, message, status=400):
        return request.make_json_response(
            {
                "status": "error",
                "code": code,
                "message": message,
            },
            status=status,
        )

    def _validation_error(self, errors):
        return request.make_json_response(
            {
                "status": "error",
                "code": "validation_failed",
                "errors": errors,
            },
            status=400,
        )
