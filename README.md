# ModSaaS on Odoo 19 Community

This repository is scoped around one build rule:

1. Reuse Odoo 19 Community core addons first.
2. Reuse stable OCA addons second.
3. Build custom addons only for moderation-specific SaaS features that are still missing.

The architecture baseline, addon matrix, gap analysis, and implementation plan live in [docs/architecture.md](/workspaces/codespaces-blank/docs/architecture.md).

The local development stack for Odoo 19 Community lives in [docker-compose.yml](/workspaces/codespaces-blank/docker-compose.yml).
