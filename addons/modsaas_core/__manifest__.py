{
    "name": "ModSaaS Core",
    "summary": "Shared security, metadata, and core extensions for moderation SaaS",
    "version": "19.0.1.0.0",
    "category": "Tools",
    "license": "LGPL-3",
    "author": "OpenAI",
    "depends": ["base", "mail", "contacts"],
    "data": [
        "security/modsaas_security.xml",
        "security/ir.model.access.csv",
        "views/res_company_views.xml",
        "views/res_partner_views.xml",
        "views/modsaas_core_menus.xml",
    ],
    "application": True,
    "installable": True,
}
