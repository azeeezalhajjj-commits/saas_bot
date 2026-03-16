from psycopg2 import IntegrityError

from odoo.exceptions import UserError
from odoo.tests.common import TransactionCase
from odoo.tools import mute_logger


class TestModSaaSModeration(TransactionCase):
    def setUp(self):
        super().setUp()
        self.company = self.env.company
        self.customer = self.env["res.partner"].create({"name": "Moderation Customer"})
        self.owner = self.env.ref("base.user_admin")
        self.workspace = self.env["modsaas.workspace"].create(
            {
                "name": "Moderation Workspace",
                "partner_id": self.customer.id,
                "owner_id": self.owner.id,
                "company_id": self.company.id,
                "state": "active",
            }
        )

    def test_message_name_is_computed_from_platform_and_external_id(self):
        message = self.env["modsaas.message"].create(
            {
                "workspace_id": self.workspace.id,
                "platform": "discord",
                "external_message_id": "42",
                "author_name": "User A",
                "content": "Hello world",
            }
        )

        self.assertEqual(message.name, "discord:42")
        self.assertEqual(message.status, "queued")

    def test_inbound_event_name_and_processing_fields(self):
        event = self.env["modsaas.inbound.event"].create(
            {
                "workspace_id": self.workspace.id,
                "source": "telegram",
                "platform": "telegram",
                "external_event_id": "evt-1",
                "event_type": "message.created",
                "author_name": "Webhook User",
                "normalized_content": "Normalized body",
                "raw_payload": '{"message_id": "42"}',
            }
        )

        self.assertEqual(event.name, "telegram:evt-1")
        self.assertEqual(event.processing_state, "pending")
        self.assertFalse(event.processed_at)

        event.write({"processing_state": "processed"})
        self.assertTrue(event.processed_at)

    def test_inbound_event_external_id_is_unique_per_source(self):
        vals = {
            "workspace_id": self.workspace.id,
            "source": "discord",
            "platform": "discord",
            "external_event_id": "evt-dup",
            "event_type": "message.created",
            "author_name": "Webhook User",
            "raw_payload": '{"message_id": "99"}',
        }
        self.env["modsaas.inbound.event"].create(vals)

        with mute_logger("odoo.sql_db"), self.assertRaises(IntegrityError):
            self.env["modsaas.inbound.event"].create(vals)

    def test_inbound_event_external_id_can_repeat_across_sources(self):
        self.env["modsaas.inbound.event"].create(
            {
                "workspace_id": self.workspace.id,
                "source": "discord",
                "platform": "discord",
                "external_event_id": "evt-cross-source",
                "event_type": "message.created",
                "author_name": "Webhook User",
                "raw_payload": '{"message_id": "evt-cross-source"}',
            }
        )

        event = self.env["modsaas.inbound.event"].create(
            {
                "workspace_id": self.workspace.id,
                "source": "telegram",
                "platform": "telegram",
                "external_event_id": "evt-cross-source",
                "event_type": "message.created",
                "author_name": "Webhook User",
                "raw_payload": '{"message_id": "evt-cross-source"}',
            }
        )

        self.assertEqual(event.source, "telegram")

    def test_processed_inbound_event_creates_and_links_message_once(self):
        event = self.env["modsaas.inbound.event"].create(
            {
                "workspace_id": self.workspace.id,
                "source": "telegram",
                "platform": "telegram",
                "external_event_id": "evt-msg-1",
                "event_type": "message.created",
                "author_name": "Webhook User",
                "normalized_content": "Inbound text",
                "raw_payload": '{"message_id": "evt-msg-1"}',
                "processing_state": "processed",
            }
        )

        message = event.action_create_message()
        same_message = event.action_create_message()

        self.assertEqual(message, same_message)
        self.assertEqual(event.message_id, message)
        self.assertEqual(message.external_message_id, "evt-msg-1")
        self.assertEqual(message.content, "Inbound text")

    def test_processed_inbound_event_links_existing_message(self):
        message = self.env["modsaas.message"].create(
            {
                "workspace_id": self.workspace.id,
                "platform": "discord",
                "external_message_id": "evt-existing",
                "author_name": "User D",
                "content": "Existing normalized message",
            }
        )
        event = self.env["modsaas.inbound.event"].create(
            {
                "workspace_id": self.workspace.id,
                "source": "discord",
                "platform": "discord",
                "external_event_id": "evt-existing",
                "event_type": "message.created",
                "author_name": "Webhook User",
                "normalized_content": "Should not create duplicate",
                "raw_payload": '{"message_id": "evt-existing"}',
                "processing_state": "processed",
            }
        )

        linked_message = event.action_create_message()

        self.assertEqual(linked_message, message)
        self.assertEqual(event.message_id, message)

    def test_inbound_event_must_be_processed_before_message_creation(self):
        event = self.env["modsaas.inbound.event"].create(
            {
                "workspace_id": self.workspace.id,
                "source": "telegram",
                "platform": "telegram",
                "external_event_id": "evt-pending",
                "event_type": "message.created",
                "author_name": "Webhook User",
                "raw_payload": '{"message_id": "evt-pending"}',
            }
        )

        with self.assertRaises(UserError):
            event.action_create_message()

    def test_process_message_sync_marks_error_when_generation_fails(self):
        event = self.env["modsaas.inbound.event"].create(
            {
                "workspace_id": self.workspace.id,
                "source": "telegram",
                "platform": "telegram",
                "external_event_id": "evt-error",
                "event_type": "message.created",
                "author_name": "Webhook User",
                "raw_payload": '{"message_id": "evt-error"}',
            }
        )

        messages = event.action_process_message_sync()

        self.assertFalse(messages)
        self.assertEqual(event.processing_state, "error")
        self.assertIn("Only processed inbound events", event.processing_error)
        self.assertFalse(event.message_id)

    def test_process_message_sync_clears_error_after_success(self):
        event = self.env["modsaas.inbound.event"].create(
            {
                "workspace_id": self.workspace.id,
                "source": "telegram",
                "platform": "telegram",
                "external_event_id": "evt-recover",
                "event_type": "message.created",
                "author_name": "Webhook User",
                "normalized_content": "Recovered content",
                "raw_payload": '{"message_id": "evt-recover"}',
            }
        )

        event.action_process_message_sync()
        event.write({"processing_state": "processed"})
        messages = event.action_process_message_sync()

        self.assertEqual(event.processing_state, "processed")
        self.assertFalse(event.processing_error)
        self.assertEqual(messages, event.message_id)

    def test_retry_message_sync_reprocesses_failed_event(self):
        event = self.env["modsaas.inbound.event"].create(
            {
                "workspace_id": self.workspace.id,
                "source": "telegram",
                "platform": "telegram",
                "external_event_id": "evt-retry",
                "event_type": "message.created",
                "author_name": "Webhook User",
                "normalized_content": "Retry content",
                "raw_payload": '{"message_id": "evt-retry"}',
            }
        )

        event.action_process_message_sync()
        message = event.action_retry_message_sync()

        self.assertEqual(event.processing_state, "processed")
        self.assertFalse(event.processing_error)
        self.assertEqual(event.message_id, message)
        self.assertEqual(message.external_message_id, "evt-retry")

    def test_message_external_id_is_unique_per_workspace(self):
        vals = {
            "workspace_id": self.workspace.id,
            "platform": "telegram",
            "external_message_id": "dup-1",
            "author_name": "User B",
            "content": "duplicate test",
        }
        self.env["modsaas.message"].create(vals)

        with mute_logger("odoo.sql_db"), self.assertRaises(IntegrityError):
            self.env["modsaas.message"].create(vals)

    def test_case_and_violation_link_back_to_message(self):
        message = self.env["modsaas.message"].create(
            {
                "workspace_id": self.workspace.id,
                "platform": "telegram",
                "external_message_id": "case-1",
                "author_name": "User C",
                "content": "Needs review",
                "status": "review",
            }
        )
        case = self.env["modsaas.case"].create(
            {
                "name": "Case A",
                "workspace_id": self.workspace.id,
                "message_id": message.id,
                "assignee_id": self.owner.id,
                "severity": "critical",
            }
        )
        violation = self.env["modsaas.violation"].create(
            {
                "name": "Spam",
                "workspace_id": self.workspace.id,
                "case_id": case.id,
                "message_id": message.id,
                "rule_code": "spam.high",
                "score": 0.98,
            }
        )

        message.invalidate_recordset(["violation_count"])
        self.assertEqual(case.message_id, message)
        self.assertIn(violation, case.violation_ids)
        self.assertIn(violation, message.violation_ids)
        self.assertEqual(message.violation_count, 1)
        self.workspace.invalidate_recordset(["moderated_message_count", "case_count"])
        self.assertEqual(self.workspace.moderated_message_count, 1)
        self.assertEqual(self.workspace.case_count, 1)
