# v0.9 staging acceptance runbook

**Status: not production-approved.** Keep real payments and public signups off until the applicable gates are met. Do not copy test keys, synthetic payment evidence or fixture data into real environments.

## 1. Offline product demonstration
Open `demo/index.html` locally. Navigate Wall → Reserve space (demo) → Simulate payment → Studio → Simulate generation → Submit for review → Admin → Approve artwork → Studio. Test Inbox and admin quotas separately. No secrets or funds are required. The demo has no real wallet, API or encryption. It supports one simulated purchase and one published artwork, and resets on reload. It is not the actual SvelteKit application.

Optional browser regression (separate Python environment):

```sh
pip install pytest playwright
python -m playwright install chromium
python -m pytest -q demo/test_demo.py
```

## 2. Automated full-stack fixture (local/CI only)
Install all backend requirements in an isolated Python environment and make `python` point to it; use Node 22:

```sh
python -m pip install -r backend/requirements.txt
cd frontend
npm install
npx playwright install chromium
npm run check
npm run build
npm run test:e2e
```

Playwright starts two loopback-only processes (ports 4173 and 8001). Backend fixture uses a temporary SQLite database and temporary media storage, genuine EIP-191 signatures with public test keys, and synthetic blockchain receipt / deterministic image adapters. Browser test wallet refuses transaction RPC methods. No payment or AI call leaves the fixture. The app itself has no demo login or payment bypass route. Do not start `backend/tests/e2e/server.py` on a public server or reuse its known keys.

Four scenarios are authored: public/SEO and HTTP auth; purchase, moderation and share; two-wallet deferred encryption, contacts and delete; session disconnect isolation. These scenarios are not yet executed in the authoring environment. CI config runs them when dependencies are available.

## 3. Real staging installation
Use a separate host, database, bucket, Redis, administrator wallet, treasury wallet, RPC provider and OpenAI project. Use a protected staging domain, HTTPS and restricted access. Configure `deploy/compose.env` and `deploy/backend.env` from the examples. Follow the v0.8 deployment instructions and keep `PAYMENTS_ENABLED=false`. Do not reuse production data or secrets. Verify `/health`, `/ready`, Alembic head, backups and restoration on a disposable instance.

For an explicitly authorized testnet exercise only, configure Base Sepolia chain ID 84532 and obtain the correct official test USDC address and RPC endpoint from the network and issuer documentation. Independently verify the token contract, network, decimals (6), and treasury ownership. Use faucet test tokens, not real funds. Enable testnet payments only on isolated staging and disable them after tests. Never use the fixture wallet keys for real tests.

## 4. Launch acceptance gates

| Gate | Expected evidence | Status in this package |
|---|---|---|
| Python regression | Selected tests pass; complete HTTP tests pass with dependencies | 90 pass locally, 2 service tests skipped; HTTP suite not collected |
| Frontend | `npm run check`, `npm run build` green | Blocked: missing npm packages |
| Browser fixture | All four scenarios pass, including auth and actual browser encryption | Authored, not executed |
| Offline demo | Six browser tests pass, desktop and mobile | Passed locally |
| PostgreSQL / Redis | Integration tests, concurrent checkout/quotas, limiter failure behavior | Pending real services |
| MetaMask | Connect, reject signature, switch account, logout, replay refusal | Pending extension test |
| Base Sepolia | Correct/incorrect token and amount, finality, collisions, late payments, restart recovery | Pending real testnet |
| Payment operations | Reconcile unknown transfers, refund policy, validated monitoring and alerts | Pending; manual review is not a refund |
| AI | Actual generation, errors, credit reconciliation, cost caps and moderation | Pending provider test and durable worker |
| Privacy | Independent review of encryption, key backup, session isolation, XSS and dependency security | Pending audit |
| Offline unknown recipient | Release without sender ever returning, or honest product copy excluding this promise | Not implemented |
| Media | S3/MinIO integration, private drafts, removal/cache expiry, coordinated restore | Pending real services |
| Public web | Mobile review, canonical URLs, crawl and social previews on real domain | Pending deployment |
| Legal/operations | Terms of publication duration, privacy, moderation, tax and crypto payment/refund policy | Pending owner review |

Do not promote staging to production based on the offline demo or synthetic receipt tests. The production enablement decision belongs to the operator after these gates and an independent security review.
