# Setup Status

Checklist only — **do not put secret values in this file**.

## Accounts & access

| Item | Status |
|------|--------|
| GitHub account | Done |
| Repo `docusign-master-service` | Done |
| `DESIGN.md` in repo | Done |
| Project contact notified (GitHub username) | Done |
| DocuSign developer (demo) account | Done |
| Integration Key created | Done |
| RSA keypair generated; private key stored safely | Done |
| Redirect URI configured | Done |
| JWT consent (`signature` + `impersonation`) granted | Done |
| User ID / API Account ID recorded locally | Done |

## Local machine

| Item | Status |
|------|--------|
| Python 3.11+ | Done |
| Docker Desktop | Done |
| Git | Done |

## Application (code)

| Item | Status |
|------|--------|
| `context/` knowledge base | In progress |
| App skeleton / Compose / `.env.example` | Pending |
| DB models + health | Pending |
| DocuSign JWT auth | Pending |
| Extraction + rate limits | Pending |
| Normalization | Pending |
| MinIO + HMAC + DLQ | Pending |
| Tests + README polish | Pending |

## Secrets (local only)

Keep in gitignored `.env` / `secrets/` — never commit:

- `DOCUSIGN_INTEGRATION_KEY`
- `DOCUSIGN_USER_ID`
- `DOCUSIGN_ACCOUNT_ID` (optional target)
- `DOCUSIGN_PRIVATE_KEY_PATH` (path to RSA private key)
- `HMAC_SECRET_KEY_CORE` / `HMAC_SECRET_KEY_ENGINEER`
- `DATABASE_URL`, MinIO credentials
