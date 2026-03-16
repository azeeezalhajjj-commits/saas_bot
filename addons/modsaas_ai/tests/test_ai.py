from odoo.tests.common import TransactionCase


class TestModSaaSAI(TransactionCase):
    def setUp(self):
        super().setUp()
        partner = self.env["res.partner"].create({"name": "AI Customer"})
        self.workspace = self.env["modsaas.workspace"].create(
            {
                "name": "AI Workspace",
                "partner_id": partner.id,
                "owner_id": self.env.ref("base.user_admin").id,
                "company_id": self.env.company.id,
                "state": "active",
            }
        )
        self.message = self.env["modsaas.message"].create(
            {
                "workspace_id": self.workspace.id,
                "platform": "telegram",
                "external_message_id": "ai-1",
                "author_name": "AI User",
                "content": "Needs AI scoring",
            }
        )

    def test_ai_result_name_is_computed(self):
        provider = self.env["modsaas.ai.provider"].create(
            {"name": "OpenAI", "code": "openai.main", "provider_type": "openai"}
        )
        result = self.env["modsaas.ai.result"].create(
            {
                "workspace_id": self.workspace.id,
                "message_id": self.message.id,
                "provider_id": provider.id,
                "score": 0.91,
                "outcome": "flag",
            }
        )

        self.assertEqual(result.name, "OpenAI / telegram:ai-1")
