# Canary 0.18 — isolated staging quickstart

This is a staging recipe, not production approval. The existing production `compose.yml` is unchanged. No automatic public deployment, wallet key import, fund transfer or AI call is performed by these tools.

## 1. Prerequisites

Use a trusted local machine or isolated VM with Python 3.10+, current Docker Engine/Desktop and Compose v2 (a working `default` Docker context), sufficient disk/RAM and internet access to install/build dependencies. Use current Docker releases and firewall rules; do not rely solely on loopback publishing on old Docker versions. The stack uses `127.0.0.1:8443`, a distinct Compose project `theboringcanary-staging`, and subnet `172.29.82.0/24`. Resolve port or network conflicts before running it. Do not copy production data or secrets. Use two disposable browser wallets and a separate test treasury; only their public addresses are required.

Run from the root of the extracted repository:

```sh
python tools/staging.py init --admin-wallet YOUR_PUBLIC_TEST_ADMIN_ADDRESS
python tools/staging.py doctor
python tools/staging.py up
python tools/staging.py status
```

Replace the placeholder with your actual 42-character public EVM address. `init` generates two random secrets, stores them under gitignored `deploy/staging/`, and refuses to overwrite an existing directory. Protect these files; the tool never asks for seed phrases/private keys. `doctor` validates the exact expected configuration, local Docker and Compose syntax without dumping expanded secrets. `up` builds and starts the isolated stack; status alone does not establish health. No production config is read. The staging Compose file runs application production-mode security checks with a local-only origin, test chain, local storage, offline experiment disabled, and distinct volumes. Payment and AI shop defaults are off; AI API key is blank.

## 2. HTTPS and smoke tests

Caddy creates a dedicated internal CA. Export its **public certificate only** after the proxy starts:

```sh
python tools/staging.py ca
python tools/staging.py smoke --output staging-smoke.json
python tools/staging.py probe
```

If startup is still in progress, retry these checks after inspecting `status`. Smoke verifies TLS using the exported root explicitly, never `verify=False`, and refuses redirects. It checks both localized landings, staging banner, wall API, readiness, anonymous access rejection, noindex, robots, hidden sitemap and OpenAPI. Probe runs inside the backend container and verifies schema revision, worker heartbeats and a disposable storage write/read/delete. A fresh heartbeat proves recent activity only, not full job correctness. All checks report only booleans. A nonzero exit means not ready; skipped or blocked is not a pass. JSON reports contain no secrets.

Open https://localhost:8443 in your browser only after you have independently verified the exported root and explicitly trusted that local CA in an isolated test browser/profile as appropriate to your operating system. Never bypass certificate warnings, share the CA private key or install an unknown CA. Remove trust when done. Caddy reference: https://caddyserver.com/docs/running#local-https-with-docker . For a remote VM, use a trusted SSH tunnel to its loopback port and the same hostname; do not expose the port publicly. Avoid reusing the CA for other apps. Staging uses `X-Robots-Tag: noindex`, a deny-all robots response and no sitemap. These are crawler hints, not access control.

## 3. Manual acceptance (use only disposable data)

| Test | Expected evidence |
|---|---|
| Login wallet A and then B | Address, role and state correctly switch; admin endpoints deny B |
| Direct encrypted messages | Local decode, sender/recipient isolation, logout, backup/restore |
| Deferred messages | A queues to a new wallet; B registers; A releases |
| Offline prototype | Separate development-only environment as in OFFLINE-MAIL.md; not enabled in staging |
| Wall selection | Minimum size, occupied space rejection, locked price, keyboard/mobile |
| AI job queue | Queue, cancel before execution, no duplicate jobs, private drafts, moderation |
| Content reports | Only approved paid artwork public; removal from wall, history and catalog |
| Financial reporting | Testnet separated from mainnet, duplicate hash denied, review/refund records |
| Backup/restore | Practice on a disposable copy using PostgreSQL dump and coordinated media backup; production backup script targets production, do not invoke it for staging |

### Opt-in Base Sepolia only

In `deploy/staging/backend.env`, configure an HTTPS Base Sepolia RPC and the public test treasury address; set `PAYMENTS_ENABLED=true` and optionally `CREDIT_SHOP_ENABLED=true`. Keep chain 84532, `PAYMENT_LIVE_APPROVED=false`, finalized receipts and the configured test USDC contract. Verify the token address against Circle's official documentation before any test: https://developers.circle.com/stablecoins/usdc-contract-addresses . Chain reference: https://docs.base.org/base-chain/api-reference/ethereum-json-rpc-api/eth_chainId . Use only test ETH and test USDC, never funds or wallets containing real assets. Run doctor/up again. Confirm RPC chain, exact token, receiver, amount and network in the wallet before signing. Verify reservation, payment, repeated confirmation, watcher after browser exit, and a late payment review. Record hashes in a private test log. To disable purchases again, set flags false and rerun up; disabling payments also interrupts verification of outstanding transfers, so reconcile test transactions first.

### Optional AI integration

Set both `OPENAI_API_KEY` and `IMAGE_MODEL` only when intentionally testing a real provider, using a restricted test project and provider-side budget/rate limits. This can incur real API charges even in staging. The local estimated budget is not a provider billing cap. Do not use personal content. Never commit the credentials. A blank key means no real provider integration is validated.

## 4. Stop and retain data

```sh
python tools/staging.py stop
```

The command stops only the staging project and preserves volumes. It does not erase test data or affect production. Do not run `down -v` unless you deliberately want to destroy the staging database, media and CA. Remove the staging CA trust from test devices when no longer needed. No external monitoring or real transaction test is automatically performed.

## 5. Go/no-go

Docker smoke, the full HTTP suite, SvelteKit check/build, Playwright, testnet receipts, a real wallet flow, storage/restore, AI integration, dependency and independent security audits, and legal/tax review must all be evidenced before launch. The experimental offline mechanism requires separate review and deployment with independently operated authorities. The production environment retains disabled live payments by default. Local tests and a configured CI workflow are not evidence of completed deployment.
