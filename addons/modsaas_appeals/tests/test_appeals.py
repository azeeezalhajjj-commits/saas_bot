from odoo.tests.common import TransactionCase


class TestModSaaSAppeals(TransactionCase):
    def setUp(self):
        super().setUp()
        self.partner = self.env["res.partner"].create({"name": "Appeal Customer"})
        self.workspace = self.env["modsaas.workspace"].create(
            {
                "name": "Appeals Workspace",
                "partner_id": self.partner.id,
                "owner_id": self.env.ref("base.user_admin").id,
                "company_id": self.env.company.id,
                "state": "active",
            }
        )
        message = self.env["modsaas.message"].create(
            {
                "workspace_id": self.workspace.id,
                "platform": "discord",
                "external_message_id": "appeal-1",
                "author_name": "Appeal User",
                "content": "Appealable content",
            }
        )
        self.case = self.env["modsaas.case"].create(
            {
                "name": "Appeal Case",
                "workspace_id": self.workspace.id,
                "message_id": message.id,
                "assignee_id": self.env.ref("base.user_admin").id,
            }
        )

    def test_appeal_links_case_and_partner(self):
        appeal = self.env["modsaas.appeal"].create(
            {
                "name": "Appeal A",
                "workspace_id": self.workspace.id,
                "case_id": self.case.id,
                "appellant_partner_id": self.partner.id,
                "reason": "This was a mistake.",
            }
        )

        self.assertEqual(appeal.case_id, self.case)
        self.assertEqual(appeal.state, "submitted")
