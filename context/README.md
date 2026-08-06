# Project Context

Working memory for the DocuSign Master Service. Use these files to understand what we are building, how it is structured, and what has been completed.

| File | Purpose |
|------|---------|
| [01-project-overview.md](01-project-overview.md) | What the service is / is not; scope |
| [02-architecture.md](02-architecture.md) | Pipeline, job states, components |
| [03-tech-stack.md](03-tech-stack.md) | Languages, frameworks, libraries |
| [04-setup-status.md](04-setup-status.md) | Accounts, tools, checklist (no secrets) |
| [05-data-model.md](05-data-model.md) | DB tables and DocuSign → output tables |
| [06-api-contract.md](06-api-contract.md) | Endpoints, HMAC, shapes |
| [07-progress.md](07-progress.md) | Living build / verification log |
| [08-decisions.md](08-decisions.md) | Architecture decision records |

**Never store secrets here** (Integration Key values, private keys, HMAC secrets, `.env` contents).

Canonical product requirements live in [`../DESIGN.md`](../DESIGN.md).
