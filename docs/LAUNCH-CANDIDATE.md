# Launch candidate v0.28 — go/no-go checklist

This version consolidates the MVP. It is not a production release. The offline demo simulates wallet signatures, encryption, AI and payments. The application has not been built end-to-end in the local authoring environment.

## Safe local validation

From a clean source checkout, install the dependencies listed in backend/requirements.txt and frontend/package.json (Python 3.12 and Node 22 are the CI target). Install Chromium through Playwright or set CHROMIUM_PATH to an installed executable. Run:

```sh
python tools/validate_release.py --output validation.json
```

Exit 1 means a completed check failed; 2 means at least one check is blocked or partial; 0 would mean all checks completed without omissions. This local validator deliberately includes mandatory external review gates as blocked, so it cannot approve production. Test counts come from completed runner summaries; a timeout contributes no completed counts. Do not copy real credentials into the source checkout. Dependency installation still requires network access. No npm lockfile is included; the builds are not yet reproducibly pinned.

## Staging

Use Docker with Compose and a test-only MetaMask wallet. See STAGING-QUICKSTART.md. Generate isolated staging configuration with `python tools/staging.py init --admin-wallet YOUR_TEST_PUBLIC_ADDRESS` (replace the placeholder with a valid public address). Existing staging installs: add `BUSINESS_MAIL_EXPERIMENTAL=false` to the existing staging backend env file if absent; keep all existing secrets and volumes. Never use a seed phrase as an argument.

```sh
python tools/staging.py doctor
python tools/staging.py up
python tools/staging.py ca
python tools/staging.py smoke --output staging-smoke.json
python tools/staging.py probe
```

CA export is a public certificate; verify it and trust it only on the staging device if needed. Access https://localhost:8443. The extended smoke checks private messenger headers (no-store, DENY, same-origin opener), public embed CSP and absence of X-Frame-Options, SDK response and service directory. A missing header blocks smoke. These checks do not prove security or encryption correctness. Staging does not enable experimental offline or business encryption.

## Release gates — all require recorded evidence

| Gate | Expected evidence |
|---|---|
| Build and dependency review | Successful `npm run check`, build, complete backend HTTP suite, dependency audits, reviewed lockfiles/pinned images |
| HTTPS and services | Docker staging smoke, PostgreSQL and Redis integration, worker probe and migrations |
| MetaMask | Two distinct test wallets, rejected signature, account switch, logout and encrypted send/receive, backup restore |
| Partner integration | Separate HTTPS partner origin, SDK v1/v2/v3 and real WordPress installation, CSP and frame policy, fallback link, no credential transfer |
| Commerce | Base Sepolia only, exact USDC transfers, finality, replay, late payments, refunds, SaaS renewal/expiry |
| AI and storage | Real provider budget and reconciliation, private media access, moderation, backup and restore |
| Product review | Mobile/desktop actual SvelteKit, accessibility, public SEO, support and privacy contact |
| Independent review | Cryptographic and security audit, legal/tax approval and approved terms |

## Non-negotiable caveats

A previously unregistered wallet needs deferred delivery or the experimental two-authority mode; the latter has a non-collusion trust assumption. Shared business encryption is experimental, without forward secrecy. Both are disabled by default and blocked in production. The embedded panel is public only; actual login and conversations occur on the official origin. No white-label authenticated iframe or push notifications are shipped here. Payments remain off by default. Launch only after the owner has reviewed real staging evidence and explicitly approved the release; no script in this package grants approval.
