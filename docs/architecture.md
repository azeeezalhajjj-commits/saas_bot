# Architecture Baseline

## Master Rule

Build the product on Odoo 19 Community only.

- Rule 1: reuse existing Odoo Community addons first.
- Rule 2: reuse stable OCA addons second.
- Rule 3: create custom addons only for moderation SaaS features that do not already exist.

## Engineering Policy

- Never build custom code for features already covered by Odoo Community or OCA.
- Before writing a module, check whether Odoo Community already provides the feature.
- If not, check whether a stable OCA addon provides the feature.
- If yes, prefer extending existing models, views, ACLs, and flows over creating parallel business objects.
- Treat addon installation as curated, not exhaustive. Adding apps in Odoo can pull extra dependencies and affect other apps.

## Dependency Map

### Odoo 19 Community core addons to install first

| Area | Addons | Why |
| --- | --- | --- |
| Framework | `base`, `web` | Core ORM, security, menus, views, actions, technical framework |
| Communication | `mail` | Chatter, followers, activities, notifications, audit trail |
| Identity and CRM basics | `contacts` | Companies, contacts, addresses, partner records |
| External access | `portal` | Customer and workspace portal access |
| Commercial flows | `sale` | Quotations, orders, commercial documents |
| Finance | `account` | Invoices, journal entries, receivables, taxes |
| Payments | `payment` | Payment providers and transaction framework |
| Website | `website` | Public site, forms, content pages |
| Self-serve checkout | `website_sale` | Optional; only if the product needs website checkout |

### OCA addon families to evaluate before custom code

| OCA repo or family | Candidate usage | Decision gate |
| --- | --- | --- |
| `OCA/connector` | Connector framework, async jobs, componentized integrations | Use if a 19.0 branch exists and passes smoke tests; otherwise vendor only the minimal integration pattern needed |
| `OCA/contract` | Recurring billing, subscription-like behavior, metered invoice generation seed | Prefer for Community recurring billing; verify 19.0 branch maturity before adoption |
| `OCA/sale-workflow` | Sales automation and order lifecycle extensions | Use selectively for concrete gaps in sales flow |
| `OCA/web` | Backend UX and productivity improvements | Use only stable modules that do not fight core web behavior |
| `OCA/partner-contact` | Contact and company enhancements | Use selectively for partner metadata and workflows |
| `OCA/account-*` | Accounting extensions | Adopt only when a finance gap is confirmed |
| `OCA/payment-*` | Extra payment integrations and payment flow extensions | Adopt only for a required provider or flow |

### Compatibility note

Odoo 19 Community is available, but OCA migration coverage is still uneven by repository. This project should not assume an OCA repo is production-ready for 19.0 until the target module has an actual 19.0 branch or verified migration path and passes local integration tests.

## Addon-by-Addon Implementation Matrix

| Product feature | Reuse | Extend | Custom | Notes |
| --- | --- | --- | --- | --- |
| Admin shell, menus, actions, backend UI | Odoo `base`, `web` | Yes | No | Use native backend as the main admin/frontend for staff |
| Users, groups, ACLs, record rules | Odoo `base` | Yes | No | Moderation roles should be new groups and rules, not new auth objects |
| Companies and contacts | Odoo `contacts` | Yes | No | Keep workspace customer identity on `res.partner` |
| Chatter, notifications, activities | Odoo `mail` | Yes | No | Attach moderation cases and escalations to chatter threads |
| Customer portal | Odoo `portal` | Yes | No | Appeals and plan visibility should surface here |
| Public website and docs pages | Odoo `website` | Yes | No | Use for marketing site and support/legal content |
| Website self-serve checkout | Odoo `website_sale` | Yes | No | Optional based on GTM model |
| Quotations and order capture | Odoo `sale` | Yes | No | Use products/pricelists before inventing plan order objects |
| Invoicing/accounting basics | Odoo `account` | Yes | No | Use invoices and payments as source of truth for billing docs |
| Payment framework | Odoo `payment` | Yes | No | Extend only for missing provider-specific behavior |
| Subscription-style recurring billing | OCA `contract` family | Likely | Maybe | Community core is not enough; target `subscription_oca`/related modules first |
| Sales workflow enhancements | OCA `sale-workflow` | Maybe | No | Only if a real workflow gap appears |
| Partner/contact enhancements | OCA `partner-contact` | Maybe | No | Add only proven needed modules |
| Web client enhancements | OCA `web` | Maybe | No | Keep minimal to avoid frontend regressions |
| Connector/job framework | OCA `connector` | Likely | Maybe | Good fit for Telegram/Discord sync if 19.0 compatibility is acceptable |
| Workspace tenancy | Odoo `base`, `contacts`, `portal` | Yes | `modsaas_workspace` | Thin custom layer for workspace concept and membership semantics |
| Connected groups/channels | None | No | `modsaas_group` | Platform-specific external group mapping belongs in custom code |
| Moderation queue | Odoo views + `mail` activities | Yes | `modsaas_moderation` | Queue logic and workload rules are product-specific |
| Messages, violations, cases | None | No | `modsaas_core`, `modsaas_moderation` | New domain models |
| Moderation rules engine | None | No | `modsaas_rules` | Domain-specific policy engine |
| AI moderation scoring/results | None | No | `modsaas_ai` | Separate provider adapters from scored results models |
| Appeals workflow | Odoo `portal`, `mail` | Yes | `modsaas_appeals` | Portal and chatter can be reused; appeals state machine is custom |
| Usage metering and plan entitlements | OCA `contract` plus Odoo sale/account | Yes | `modsaas_entitlements` | Meter aggregation and entitlement enforcement are custom |
| External sync API | Odoo controllers/framework | Yes | `modsaas_api` | Use standard HTTP controllers and cron jobs |
| Dashboards and reporting | Odoo list/form/kanban/graph/pivot | Yes | Small custom views only | Avoid external BI until native views stop being enough |

## Gap Analysis

### Covered well by Odoo 19 Community

- Security model, menus, backend views, and admin framework
- Contacts, companies, portal users, and website foundation
- Sales order flow, invoice flow, and payment framework
- Chatter, activities, and internal collaboration
- Standard reporting via Odoo backend views

### Partially covered and should be filled with OCA where stable

- Recurring billing and subscription-like contracts
- Sales workflow automation beyond core quoting and invoicing
- Connector and queue patterns for robust external sync
- Partner metadata and contact workflow enhancements
- Optional web client productivity improvements

### Not covered and should remain custom

- Moderation domain models: messages, violations, incidents, cases
- Telegram and Discord group connectivity
- AI scoring pipeline and provider abstractions
- Moderation rule engine and enforcement logic
- Appeals workflow and review queues
- SaaS usage metering by message volume, group count, and AI usage
- Entitlement checks that gate product behavior based on plan and usage

## Custom Addon List

### Minimal custom addon set

| Addon | Responsibility | Depends on |
| --- | --- | --- |
| `modsaas_core` | Shared moderation domain primitives, base settings, common mixins | `base`, `mail`, `contacts` |
| `modsaas_workspace` | Workspace model, membership, tenancy boundaries, portal linkage | `modsaas_core`, `portal`, `contacts` |
| `modsaas_group` | Telegram/Discord group connection records, sync state, webhook metadata | `modsaas_workspace` |
| `modsaas_moderation` | Message ingestion, moderation queue, violations, cases, analyst workflow | `modsaas_core`, `modsaas_group`, `mail` |
| `modsaas_rules` | Rulesets, triggers, severity logic, enforcement policies | `modsaas_moderation` |
| `modsaas_appeals` | Appeal submission, review workflow, portal exposure | `modsaas_moderation`, `portal`, `mail` |
| `modsaas_ai` | AI provider config, scoring jobs, result storage, confidence thresholds | `modsaas_moderation` |
| `modsaas_entitlements` | Plan limits, usage meters, enforcement, billing bridge | `sale`, `account`, `payment`, OCA `contract` if adopted |
| `modsaas_api` | External API endpoints, webhooks, sync callbacks | `modsaas_core`, `modsaas_group` |

### Sequencing rule

Build `modsaas_core`, `modsaas_workspace`, and one thin billing bridge first. Delay AI, appeals, and advanced rule automation until the standard commercial and support flows are proven.

## Implementation Plan

### Phase 1: baseline platform

1. Stand up Odoo 19 Community with PostgreSQL and persistent volumes.
2. Install only core addons: `base`, `web`, `mail`, `contacts`, `portal`, `sale`, `account`, `payment`, `website`.
3. Add `website_sale` only if self-serve checkout is required.
4. Model customers, staff roles, and workspace membership on top of Odoo users and partners.

### Phase 2: curated OCA evaluation

1. Evaluate `OCA/contract` first for recurring billing and subscription behavior.
2. Evaluate `OCA/connector` second for async integration patterns.
3. Evaluate `OCA/sale-workflow`, `OCA/web`, and `OCA/partner-contact` only against specific confirmed gaps.
4. For each candidate module, require: 19.0 branch or verified migration path, install success, no conflicting dependencies, and passing smoke tests.

### Phase 3: thin custom domain layer

1. Create `modsaas_core` and `modsaas_workspace`.
2. Add `modsaas_group` for Telegram/Discord identity mapping and sync metadata.
3. Add `modsaas_moderation` for queue, violations, and case handling.
4. Add `modsaas_entitlements` only after the billing approach is fixed.

### Phase 4: advanced product features

1. Add `modsaas_rules` for rule authoring and enforcement.
2. Add `modsaas_ai` for scoring jobs and provider routing.
3. Add `modsaas_appeals` for customer-facing review flows.
4. Add `modsaas_api` for external sync and product API surface.

## Adoption Gates

Use this checklist before adding any addon:

- Does Odoo Community already provide the feature?
- If not, does OCA provide it with a credible 19.0-compatible path?
- Can the feature be added by extending an existing model or view?
- What extra dependencies will the addon install?
- Does the addon overlap with planned custom moderation models?
- Can the addon be removed later without data model damage?

## Source Notes

This plan is aligned with:

- Odoo 19 documentation for apps/modules and the core framework: https://www.odoo.com/documentation/19.0/
- Odoo apps/modules guidance on dependency impact: https://www.odoo.com/documentation/19.0/applications/general/apps_modules.html
- Odoo subscription app documentation as a warning that Community-only recurring billing may need alternatives: https://www.odoo.com/documentation/19.0/applications/sales/subscriptions.html
- OCA connector repository: https://github.com/OCA/connector
- OCA contract repository: https://github.com/OCA/contract

Inference: some OCA families still appear to be mid-migration for 19.0, so the project should treat OCA adoption as curated and test-driven instead of assumed.
