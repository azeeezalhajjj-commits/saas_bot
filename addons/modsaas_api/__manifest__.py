{
    "name": "ModSaaS API",
    "summary": "External API clients and sync cursors",
    "version": "19.0.1.0.0",
    "category": "Tools",
    "license": "LGPL-3",
    "author": "OpenAI",
    "depends": ["modsaas_group", "modsaas_moderation", "modsaas_rules"],
    "data": [
        "security/ir.model.access.csv",
        "views/res_config_settings_views.xml",
        "views/modsaas_api_client_views.xml",
        "views/modsaas_sync_job_views.xml",
    ],
    "installable": True,
}
