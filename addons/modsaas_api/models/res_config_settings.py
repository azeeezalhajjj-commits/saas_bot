from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    modsaas_telegram_bot_token = fields.Char(string="Telegram Bot Token")
    modsaas_telegram_webhook_base_url = fields.Char(string="Telegram Webhook Base URL")
    modsaas_telegram_webhook_secret_rotated_at = fields.Datetime(
        string="Telegram Secret Rotated At",
        readonly=True,
    )
    modsaas_telegram_webhook_url = fields.Char(
        string="Telegram Webhook URL",
        compute="_compute_modsaas_telegram_webhook_url",
        readonly=True,
    )
    modsaas_telegram_bot_token_masked = fields.Char(
        string="Stored Bot Token",
        compute="_compute_modsaas_telegram_masks",
        readonly=True,
    )
    modsaas_telegram_webhook_secret_masked = fields.Char(
        string="Stored Secret Token",
        compute="_compute_modsaas_telegram_masks",
        readonly=True,
    )

    def get_values(self):
        values = super().get_values()
        configuration = self.env["modsaas.telegram.webhook.service"].get_configuration()
        values.update(
            {
                "modsaas_telegram_bot_token": configuration["bot_token"],
                "modsaas_telegram_webhook_base_url": configuration["webhook_base_url"],
                "modsaas_telegram_webhook_secret_rotated_at": configuration["last_rotation_at"],
            }
        )
        return values

    def set_values(self):
        super().set_values()
        self.ensure_one()
        self.env["ir.config_parameter"].sudo().set_param(
            "modsaas.telegram.bot_token",
            (self.modsaas_telegram_bot_token or "").strip(),
        )
        self.env["ir.config_parameter"].sudo().set_param(
            "modsaas.telegram.webhook_base_url",
            (self.modsaas_telegram_webhook_base_url or "").strip(),
        )
        return True

    def _compute_modsaas_telegram_webhook_url(self):
        for record in self:
            record.modsaas_telegram_webhook_url = self.env[
                "modsaas.telegram.webhook.service"
            ]._build_webhook_url(record.modsaas_telegram_webhook_base_url)

    def _compute_modsaas_telegram_masks(self):
        service = self.env["modsaas.telegram.webhook.service"]
        configuration = service.get_configuration()
        for record in self:
            record.modsaas_telegram_bot_token_masked = configuration["bot_token_masked"]
            record.modsaas_telegram_webhook_secret_masked = configuration["secret_token_masked"]

    def action_register_telegram_webhook(self):
        self.ensure_one()
        result = self.env["modsaas.telegram.webhook.service"].register_webhook(
            bot_token=self.modsaas_telegram_bot_token,
            webhook_base_url=self.modsaas_telegram_webhook_base_url,
        )
        self.modsaas_telegram_webhook_secret_rotated_at = result["rotated_at"]
        return self._notification_action("Telegram webhook registered.")

    def action_rotate_telegram_webhook_secret(self):
        self.ensure_one()
        result = self.env["modsaas.telegram.webhook.service"].rotate_secret_and_register(
            bot_token=self.modsaas_telegram_bot_token,
            webhook_base_url=self.modsaas_telegram_webhook_base_url,
        )
        self.modsaas_telegram_webhook_secret_rotated_at = result["rotated_at"]
        return self._notification_action("Telegram webhook secret rotated and registered.")

    def _notification_action(self, message):
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": "Telegram Webhook",
                "message": message,
                "type": "success",
                "sticky": False,
            },
        }
