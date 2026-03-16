{
    "name": "ModSaaS Entitlements",
    "summary": "Plans, limits, and workspace entitlements",
    "version": "19.0.1.0.0",
    "category": "Tools",
    "license": "LGPL-3",
    "author": "OpenAI",
    "depends": ["modsaas_workspace", "sale", "account", "payment"],
    "data": [
        "security/ir.model.access.csv",
        "views/modsaas_plan_views.xml",
        "views/modsaas_entitlement_views.xml",
    ],
    "installable": True,
}
