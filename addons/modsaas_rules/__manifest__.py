{
    "name": "ModSaaS Rules",
    "summary": "Moderation policy rules and thresholds",
    "version": "19.0.1.0.0",
    "category": "Tools",
    "license": "LGPL-3",
    "author": "OpenAI",
    "depends": ["modsaas_moderation"],
    "data": [
        "security/ir.model.access.csv",
        "views/modsaas_rule_views.xml",
        "views/modsaas_rule_menus.xml",
    ],
    "installable": True,
}
