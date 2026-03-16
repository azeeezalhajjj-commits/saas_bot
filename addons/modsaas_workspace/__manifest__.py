{
    "name": "ModSaaS Workspace",
    "summary": "Workspace and membership management for moderation SaaS",
    "version": "19.0.1.0.0",
    "category": "Tools",
    "license": "LGPL-3",
    "author": "OpenAI",
    "depends": ["modsaas_core", "portal", "contacts", "mail"],
    "data": [
        "security/ir.model.access.csv",
        "views/modsaas_workspace_views.xml",
    ],
    "installable": True,
}
