from psycopg2 import IntegrityError

from odoo.tests.common import TransactionCase
from odoo.tools import mute_logger


class TestModSaaSGroup(TransactionCase):
    def setUp(self):
        super().setUp()
        self.partner = self.env["res.partner"].create({"name": "Group Customer"})
        self.workspace = self.env["modsaas.workspace"].create(
            {
                "name": "Group Workspace",
                "partner_id": self.partner.id,
                "owner_id": self.env.ref("base.user_admin").id,
                "company_id": self.env.company.id,
                "state": "active",
            }
        )

    def test_group_connection_name_is_computed(self):
        connection = self.env["modsaas.group.connection"].create(
            {
                "workspace_id": self.workspace.id,
                "platform": "telegram",
                "external_group_id": "tg-1",
                "external_group_name": "Moderators",
            }
        )

        self.assertEqual(connection.name, "Group Workspace / telegram / Moderators")

    def test_group_identifier_is_unique_within_workspace_and_platform(self):
        vals = {
            "workspace_id": self.workspace.id,
            "platform": "telegram",
            "external_group_id": "tg-dup",
            "external_group_name": "Moderators",
        }
        self.env["modsaas.group.connection"].create(vals)

        with mute_logger("odoo.sql_db"), self.assertRaises(IntegrityError):
            self.env["modsaas.group.connection"].create(vals)

    def test_group_identifier_is_unique_across_workspaces_for_same_platform(self):
        other_partner = self.env["res.partner"].create({"name": "Second Group Customer"})
        other_workspace = self.env["modsaas.workspace"].create(
            {
                "name": "Second Group Workspace",
                "partner_id": other_partner.id,
                "owner_id": self.env.ref("base.user_admin").id,
                "company_id": self.env.company.id,
                "state": "active",
            }
        )
        self.env["modsaas.group.connection"].create(
            {
                "workspace_id": self.workspace.id,
                "platform": "telegram",
                "external_group_id": "tg-global-dup",
                "external_group_name": "Moderators",
            }
        )

        with mute_logger("odoo.sql_db"), self.assertRaises(IntegrityError):
            self.env["modsaas.group.connection"].create(
                {
                    "workspace_id": other_workspace.id,
                    "platform": "telegram",
                    "external_group_id": "tg-global-dup",
                    "external_group_name": "Other Moderators",
                }
            )
