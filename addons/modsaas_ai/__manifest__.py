{
    "name": "ModSaaS AI",
    "summary": "AI provider configuration and scoring results",
    "version": "19.0.1.0.0",
    "category": "Tools",
    "license": "LGPL-3",
    "author": "OpenAI",
    "depends": ["modsaas_moderation"],
    "data": [
        "security/ir.model.access.csv",
        "views/modsaas_ai_provider_views.xml",
        "views/modsaas_ai_result_views.xml",
    ],
    "installable": True,
}
