{
    "name": "ModSaaS Group",
    "summary": "Connected group mappings for external moderation platforms",
    "version": "19.0.1.0.0",
    "category": "Tools",
    "license": "LGPL-3",
    "author": "OpenAI",
    "depends": ["modsaas_workspace", "mail"],
    "data": [
        "security/ir.model.access.csv",
        "views/modsaas_group_connection_views.xml",
    ],
    "installable": True,
}
