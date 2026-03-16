import inspect

from odoo.tests.common import HttpCase, TransactionCase, tagged

from odoo.addons.modsaas_api.controllers.webhook import ModSaaSWebhookController


class TestModSaaSAPI(TransactionCase):
    def setUp(self):
        super().setUp()
        partner = self.env["res.partner"].create({"name": "API Customer"})
        self.workspace = self.env["modsaas.workspace"].create(
            {
                "name": "API Workspace",
                "partner_id": partner.id,
                "owner_id": self.env.ref("base.user_admin").id,
                "company_id": self.env.company.id,
                "state": "active",
            }
        )

    def test_sync_job_name_is_computed(self):
        client = self.env["modsaas.api.client"].create(
            {"name": "Webhook Client", "code": "webhook.main", "workspace_id": self.workspace.id}
        )
        job = self.env["modsaas.sync.job"].create(
            {"workspace_id": self.workspace.id, "client_id": client.id}
        )

        self.assertEqual(job.name, "API Workspace / Webhook Client")

    def test_controller_defers_telegram_parsing_to_adapter(self):
        controller_source = inspect.getsource(ModSaaSWebhookController)

        self.assertFalse(hasattr(ModSaaSWebhookController, "_normalize_telegram_update"))
        self.assertIn("parse_and_normalize_webhook", controller_source)
        self.assertNotIn("edited_message", controller_source)
        self.assertNotIn("update_id =", controller_source)


@tagged("post_install", "-at_install")
class TestModSaaSAPIWebhook(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        partner = cls.env["res.partner"].create({"name": "Webhook Customer"})
        cls.workspace = cls.env["modsaas.workspace"].create(
            {
                "name": "Webhook Workspace",
                "partner_id": partner.id,
                "owner_id": cls.env.ref("base.user_admin").id,
                "company_id": cls.env.company.id,
                "state": "active",
            }
        )
        cls.env["ir.config_parameter"].sudo().set_param(
            "modsaas_api.webhook_bearer_token",
            "test-webhook-token",
        )
        cls.env["ir.config_parameter"].sudo().set_param(
            "modsaas.telegram.secret_token",
            "telegram-secret-token",
        )
        cls.env["modsaas.group.connection"].create(
            {
                "workspace_id": cls.workspace.id,
                "platform": "telegram",
                "external_group_id": "-1001234567890",
                "external_group_name": "Webhook Group",
                "state": "connected",
            }
        )

    def _headers(self, token="test-webhook-token"):
        return {"Authorization": f"Bearer {token}"}

    def _payload(self, external_event_id="evt-http-1"):
        return {
            "workspace_id": self.workspace.id,
            "source": "telegram",
            "external_event_id": external_event_id,
            "event_type": "message.created",
            "author_name": "Webhook User",
            "normalized_content": "Inbound webhook content",
        }

    def _telegram_headers(self, token="telegram-secret-token"):
        return {"X-Telegram-Bot-Api-Secret-Token": token}

    def _telegram_payload(self, update_id=1001, text="Inbound webhook content", message_id=501):
        return {
            "update_id": update_id,
            "message": {
                "message_id": message_id,
                "date": 1735689600,
                "text": text,
                "chat": {
                    "id": -1001234567890,
                    "title": "Webhook Group",
                    "type": "supergroup",
                },
                "from": {
                    "id": 987654321,
                    "is_bot": False,
                    "first_name": "Webhook",
                    "last_name": "User",
                    "username": "webhook_user",
                },
            },
        }

    def _create_rule(self, **overrides):
        vals = {
            "name": "Webhook Rule",
            "workspace_id": self.workspace.id,
            "platform": "telegram",
            "match_type": "content_contains",
            "match_value": "Inbound",
            "action_type": "create_violation",
            "severity": "high",
            "note": "Matched by webhook rule",
        }
        vals.update(overrides)
        return self.env["modsaas.rule"].create(vals)

    def test_webhook_rejects_invalid_bearer_token(self):
        response = self.url_open(
            "/modsaas/webhook/inbound",
            json=self._payload(),
            headers=self._headers("wrong-token"),
        )

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["code"], "auth_failed")

    def test_webhook_creates_event_and_message(self):
        response = self.url_open(
            "/modsaas/webhook/inbound",
            json=self._payload("evt-http-create"),
            headers=self._headers(),
        )

        body = response.json()
        self.assertEqual(response.status_code, 201)
        self.assertEqual(body["status"], "success")

        event = self.env["modsaas.inbound.event"].browse(body["event_id"])
        self.assertTrue(event.exists())
        self.assertEqual(event.source, "telegram")
        self.assertEqual(event.processing_state, "processed")
        self.assertTrue(event.message_id)
        self.assertEqual(event.message_id.external_message_id, "evt-http-create")

    def test_webhook_rejects_telegram_group_workspace_mismatch(self):
        other_partner = self.env["res.partner"].create({"name": "Other Webhook Customer"})
        other_workspace = self.env["modsaas.workspace"].create(
            {
                "name": "Other Webhook Workspace",
                "partner_id": other_partner.id,
                "owner_id": self.env.ref("base.user_admin").id,
                "company_id": self.env.company.id,
                "state": "active",
            }
        )

        payload = self._payload("evt-http-mismatch")
        payload["workspace_id"] = other_workspace.id
        payload["external_group_id"] = "-1001234567890"

        response = self.url_open(
            "/modsaas/webhook/inbound",
            json=payload,
            headers=self._headers(),
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "validation_failed")
        self.assertIn(
            "workspace_id does not match the mapped Telegram group.",
            response.json()["errors"],
        )

    def test_webhook_returns_duplicate_for_repeat_delivery(self):
        self._create_rule(action_type="create_both", severity="critical")

        first = self.url_open(
            "/modsaas/webhook/inbound",
            json=self._payload("evt-http-duplicate"),
            headers=self._headers(),
        )
        second = self.url_open(
            "/modsaas/webhook/inbound",
            json=self._payload("evt-http-duplicate"),
            headers=self._headers(),
        )

        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 200)
        body = second.json()
        self.assertEqual(body["status"], "duplicate")
        self.assertEqual(body["code"], "duplicate_delivery")
        message = self.env["modsaas.message"].search(
            [("external_message_id", "=", "evt-http-duplicate")],
            limit=1,
        )
        self.assertEqual(
            self.env["modsaas.violation"].search_count([("message_id", "=", message.id)]),
            1,
        )
        self.assertEqual(
            self.env["modsaas.case"].search_count([("message_id", "=", message.id)]),
            1,
        )
        self.assertEqual(
            self.env["modsaas.inbound.event"].search_count(
                [("source", "=", "telegram"), ("external_event_id", "=", "evt-http-duplicate")]
            ),
            1,
        )

    def test_webhook_matching_rule_creates_violation(self):
        rule = self._create_rule(
            name="Violation Rule",
            action_type="create_violation",
            severity="high",
        )

        response = self.url_open(
            "/modsaas/webhook/inbound",
            json=self._payload("evt-http-violation"),
            headers=self._headers(),
        )

        self.assertEqual(response.status_code, 201)
        message = self.env["modsaas.message"].search(
            [("external_message_id", "=", "evt-http-violation")],
            limit=1,
        )
        violation = self.env["modsaas.violation"].search(
            [("message_id", "=", message.id), ("rule_id", "=", rule.id)],
            limit=1,
        )
        self.assertTrue(violation)
        self.assertEqual(violation.type, "create_violation")
        self.assertEqual(violation.severity, "high")
        self.assertEqual(violation.note, rule.name)
        self.assertFalse(
            self.env["modsaas.case"].search_count([("message_id", "=", message.id), ("rule_id", "=", rule.id)])
        )

    def test_webhook_matching_rule_creates_case(self):
        rule = self._create_rule(
            name="Case Rule",
            action_type="create_case",
            severity="medium",
        )

        response = self.url_open(
            "/modsaas/webhook/inbound",
            json=self._payload("evt-http-case"),
            headers=self._headers(),
        )

        self.assertEqual(response.status_code, 201)
        message = self.env["modsaas.message"].search(
            [("external_message_id", "=", "evt-http-case")],
            limit=1,
        )
        case = self.env["modsaas.case"].search(
            [("message_id", "=", message.id), ("rule_id", "=", rule.id)],
            limit=1,
        )
        self.assertTrue(case)
        self.assertEqual(case.state, "new")
        self.assertEqual(case.action_taken, "none")
        self.assertFalse(
            self.env["modsaas.violation"].search_count(
                [("message_id", "=", message.id), ("rule_id", "=", rule.id)]
            )
        )

    def test_webhook_matching_rule_creates_both(self):
        rule = self._create_rule(
            name="Both Rule",
            action_type="create_both",
            severity="critical",
        )

        response = self.url_open(
            "/modsaas/webhook/inbound",
            json=self._payload("evt-http-both"),
            headers=self._headers(),
        )

        self.assertEqual(response.status_code, 201)
        message = self.env["modsaas.message"].search(
            [("external_message_id", "=", "evt-http-both")],
            limit=1,
        )
        case = self.env["modsaas.case"].search(
            [("message_id", "=", message.id), ("rule_id", "=", rule.id)],
            limit=1,
        )
        violation = self.env["modsaas.violation"].search(
            [("message_id", "=", message.id), ("rule_id", "=", rule.id)],
            limit=1,
        )
        self.assertTrue(case)
        self.assertTrue(violation)
        self.assertEqual(violation.case_id, case)

    def test_webhook_non_matching_rule_does_nothing(self):
        self._create_rule(
            name="No Match Rule",
            match_type="content_contains",
            match_value="does-not-match",
            action_type="create_both",
        )

        response = self.url_open(
            "/modsaas/webhook/inbound",
            json=self._payload("evt-http-no-match"),
            headers=self._headers(),
        )

        self.assertEqual(response.status_code, 201)
        message = self.env["modsaas.message"].search(
            [("external_message_id", "=", "evt-http-no-match")],
            limit=1,
        )
        self.assertEqual(
            self.env["modsaas.violation"].search_count([("message_id", "=", message.id)]),
            0,
        )
        self.assertEqual(
            self.env["modsaas.case"].search_count([("message_id", "=", message.id)]),
            0,
        )

    def test_webhook_inactive_rule_is_ignored(self):
        self._create_rule(
            name="Inactive Rule",
            active=False,
            match_type="always",
            action_type="create_both",
        )

        response = self.url_open(
            "/modsaas/webhook/inbound",
            json=self._payload("evt-http-inactive"),
            headers=self._headers(),
        )

        self.assertEqual(response.status_code, 201)
        message = self.env["modsaas.message"].search(
            [("external_message_id", "=", "evt-http-inactive")],
            limit=1,
        )
        self.assertEqual(
            self.env["modsaas.violation"].search_count([("message_id", "=", message.id)]),
            0,
        )
        self.assertEqual(
            self.env["modsaas.case"].search_count([("message_id", "=", message.id)]),
            0,
        )

    def test_telegram_webhook_creates_event_and_message(self):
        response = self.url_open(
            "/modsaas/webhook/telegram",
            json=self._telegram_payload(update_id=2001, message_id=601),
            headers=self._telegram_headers(),
        )

        self.assertEqual(response.status_code, 201)
        body = response.json()
        event = self.env["modsaas.inbound.event"].browse(body["event_id"])
        self.assertTrue(event.exists())
        self.assertEqual(event.source, "telegram")
        self.assertEqual(event.external_event_id, "2001")
        self.assertEqual(event.external_message_id, "601")
        self.assertEqual(event.external_group_id, "-1001234567890")
        self.assertEqual(event.author_external_id, "987654321")
        self.assertTrue(event.message_id)
        self.assertEqual(event.message_id.external_message_id, "601")
        self.assertEqual(event.message_id.content, "Inbound webhook content")

    def test_telegram_webhook_duplicate_update_is_idempotent(self):
        first = self.url_open(
            "/modsaas/webhook/telegram",
            json=self._telegram_payload(update_id=2002, message_id=602),
            headers=self._telegram_headers(),
        )
        second = self.url_open(
            "/modsaas/webhook/telegram",
            json=self._telegram_payload(update_id=2002, message_id=602),
            headers=self._telegram_headers(),
        )

        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(
            self.env["modsaas.inbound.event"].search_count(
                [("source", "=", "telegram"), ("external_event_id", "=", "2002")]
            ),
            1,
        )
        self.assertEqual(
            self.env["modsaas.message"].search_count(
                [("workspace_id", "=", self.workspace.id), ("external_message_id", "=", "602")]
            ),
            1,
        )

    def test_telegram_webhook_rejects_invalid_secret_token(self):
        response = self.url_open(
            "/modsaas/webhook/telegram",
            json=self._telegram_payload(update_id=2003),
            headers=self._telegram_headers("wrong-secret"),
        )

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["code"], "auth_failed")

    def test_telegram_webhook_rejects_malformed_payload(self):
        response = self.url_open(
            "/modsaas/webhook/telegram",
            json={"update_id": 2004},
            headers=self._telegram_headers(),
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "validation_failed")

    def test_telegram_webhook_rejects_unmapped_group(self):
        self.env["modsaas.group.connection"].search(
            [("workspace_id", "=", self.workspace.id), ("platform", "=", "telegram")]
        ).unlink()

        response = self.url_open(
            "/modsaas/webhook/telegram",
            json=self._telegram_payload(update_id=2006, message_id=606),
            headers=self._telegram_headers(),
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "validation_failed")
        self.assertIn("Telegram chat.id is not mapped to a workspace.", response.json()["errors"])

    def test_telegram_webhook_runs_rule_pipeline(self):
        rule = self._create_rule(
            name="Telegram Rule",
            match_type="content_contains",
            match_value="urgent",
            action_type="create_both",
            severity="critical",
        )

        response = self.url_open(
            "/modsaas/webhook/telegram",
            json=self._telegram_payload(update_id=2005, message_id=605, text="urgent moderation text"),
            headers=self._telegram_headers(),
        )

        self.assertEqual(response.status_code, 201)
        message = self.env["modsaas.message"].search(
            [("workspace_id", "=", self.workspace.id), ("external_message_id", "=", "605")],
            limit=1,
        )
        self.assertEqual(message.status, "review")
        self.assertTrue(
            self.env["modsaas.violation"].search(
                [("message_id", "=", message.id), ("rule_id", "=", rule.id)],
                limit=1,
            )
        )
        self.assertTrue(
            self.env["modsaas.case"].search(
                [("message_id", "=", message.id), ("rule_id", "=", rule.id)],
                limit=1,
            )
        )
