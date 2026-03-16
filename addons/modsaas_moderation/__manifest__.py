{
    "name": "ModSaaS Moderation",
    "summary": "Moderation queue, messages, violations, and cases",
    "version": "19.0.1.0.0",
    "category": "Tools",
    "license": "LGPL-3",
    "author": "OpenAI",
    "depends": ["modsaas_workspace", "mail"],
    "data": [
        "security/ir.model.access.csv",
        "views/modsaas_inbound_event_views.xml",
        "views/modsaas_message_views.xml",
        "views/modsaas_case_views.xml",
        "views/modsaas_violation_views.xml",
    ],
    "installable": True,
}
