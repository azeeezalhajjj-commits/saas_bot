from odoo import fields, models


class ModSaaSRule(models.Model):
    _name = "modsaas.rule"
    _description = "Moderation Rule"
    _order = "workspace_id, sequence, id"

    name = fields.Char(required=True)
    active = fields.Boolean(default=True)
    workspace_id = fields.Many2one("modsaas.workspace", required=True, index=True)
    sequence = fields.Integer(default=10)
    platform = fields.Selection(
        selection=[
            ("telegram", "Telegram"),
            ("discord", "Discord"),
        ],
        required=True,
        default="telegram",
        index=True,
    )
    match_type = fields.Selection(
        selection=[
            ("always", "Always"),
            ("content_contains", "Content Contains"),
            ("platform_is", "Platform Is"),
        ],
        required=True,
        default="always",
        index=True,
    )
    match_value = fields.Text()
    action_type = fields.Selection(
        selection=[
            ("create_violation", "Create Violation"),
            ("create_case", "Create Case"),
            ("create_both", "Create Both"),
            ("auto_delete_message", "Auto Delete Message"),
            ("auto_warn_user", "Auto Warn User"),
        ],
        required=True,
        default="create_violation",
        index=True,
    )
    severity = fields.Selection(
        selection=[
            ("low", "Low"),
            ("medium", "Medium"),
            ("high", "High"),
            ("critical", "Critical"),
        ],
        required=True,
        default="medium",
        index=True,
    )
    note = fields.Text()

    def _matches_message(self, message):
        self.ensure_one()
        if not self.active or not message:
            return False
        if self.platform != message.platform:
            return False

        if self.match_type == "always":
            return True
        if self.match_type == "content_contains":
            content = (message.content or "").lower()
            match_value = (self.match_value or "").lower()
            return bool(match_value and match_value in content)
        if self.match_type == "platform_is":
            return message.platform == self.platform
        return False

    def _apply_to_message(self, message):
        self.ensure_one()
        if not self._matches_message(message):
            return False

        should_create_case = self.action_type in (
            "create_case",
            "create_both",
            "auto_delete_message",
            "auto_warn_user",
        )
        should_create_violation = self.action_type in (
            "create_violation",
            "create_both",
            "auto_delete_message",
            "auto_warn_user",
        )

        case = False
        if should_create_case:
            case = self.env["modsaas.case"].search(
                [
                    ("message_id", "=", message.id),
                    ("rule_id", "=", self.id),
                ],
                limit=1,
            )
            if not case:
                case = self.env["modsaas.case"].create(
                    {
                        "name": self.name,
                        "workspace_id": message.workspace_id.id,
                        "message_id": message.id,
                        "rule_id": self.id,
                        "state": "new",
                        "severity": self.severity,
                        "summary": self.note or self.name,
                        "description": self.note or False,
                        "action_taken": "none",
                    }
                )
            if not message.case_id:
                message.case_id = case.id

        if should_create_violation:
            violation = self.env["modsaas.violation"].search(
                [
                    ("message_id", "=", message.id),
                    ("rule_id", "=", self.id),
                ],
                limit=1,
            )
            if not violation:
                violation_vals = {
                    "name": self.name,
                    "workspace_id": message.workspace_id.id,
                    "case_id": case.id if case else False,
                    "message_id": message.id,
                    "rule_id": self.id,
                    "type": self.action_type,
                    "severity": self.severity,
                    "note": self.name,
                    "rule_code": self.name,
                    "score": 1.0,
                    "details": self.note or False,
                }
                self.env["modsaas.violation"].create(violation_vals)

        if self.action_type == "create_violation":
            message.status = "flagged"
        else:
            message.status = "review"

        if self.action_type == "auto_delete_message" and case and message.platform == "telegram":
            case._apply_automatic_telegram_delete(raise_on_error=False)
        elif self.action_type == "auto_warn_user" and case and message.platform == "telegram":
            case._apply_automatic_telegram_warning(raise_on_error=False)

        return True
