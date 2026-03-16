from odoo.tests.common import TransactionCase


class TestModSaaSEntitlements(TransactionCase):
    def setUp(self):
        super().setUp()
        partner = self.env["res.partner"].create({"name": "Entitlement Customer"})
        self.workspace = self.env["modsaas.workspace"].create(
            {
                "name": "Entitlement Workspace",
                "partner_id": partner.id,
                "owner_id": self.env.ref("base.user_admin").id,
                "company_id": self.env.company.id,
                "state": "active",
            }
        )

    def test_entitlement_name_is_computed(self):
        plan = self.env["modsaas.plan"].create({"name": "Starter", "code": "starter"})
        entitlement = self.env["modsaas.entitlement"].create(
            {
                "workspace_id": self.workspace.id,
                "plan_id": plan.id,
                "state": "active",
            }
        )

        self.assertEqual(entitlement.name, "Entitlement Workspace / Starter")
