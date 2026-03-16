{
    "name": "ModSaaS Appeals",
    "summary": "Customer appeals for moderation cases",
    "version": "19.0.1.0.0",
    "category": "Tools",
    "license": "LGPL-3",
    "author": "OpenAI",
    "depends": ["modsaas_moderation", "portal", "mail"],
    "data": [
        "security/ir.model.access.csv",
        "views/modsaas_appeal_views.xml",
    ],
    "installable": True,
}
