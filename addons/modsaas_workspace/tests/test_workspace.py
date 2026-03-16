from psycopg2 import IntegrityError

from odoo.tests.common import TransactionCase
from odoo.tools import mute_logger


class TestModSaaSWorkspace(TransactionCase):
    def setUp(self):
        super().setUp()
        self.company = self.env.company
        self.partner = self.env["res.partner"].create(
            {
                "name": "Workspace Customer",
                "email": "workspace@example.com",
            }
        )
        self.owner = self.env.ref("base.user_admin")
        self.workspace = self.env["modsaas.workspace"].create(
            {
                "name": "Acme Workspace",
                "partner_id": self.partner.id,
                "owner_id": self.owner.id,
                "company_id": self.company.id,
                "state": "active",
            }
        )

    def test_workspace_creation_sets_core_relationships(self):
        self.assertEqual(self.workspace.partner_id, self.partner)
        self.assertEqual(self.workspace.owner_id, self.owner)
        self.assertEqual(self.workspace.company_id, self.company)
        self.assertEqual(self.workspace.state, "active")

    def test_workspace_member_must_be_unique_per_user(self):
        member_vals = {
            "workspace_id": self.workspace.id,
            "user_id": self.owner.id,
            "role": "owner",
        }
        self.env["modsaas.workspace.member"].create(member_vals)

        with mute_logger("odoo.sql_db"), self.assertRaises(IntegrityError):
            self.env["modsaas.workspace.member"].create(member_vals)
