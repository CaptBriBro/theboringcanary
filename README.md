# theboringcanary — v0.29

**Create publicly. Communicate privately.**

Development MVP, not production-audited. Separate SvelteKit/TypeScript frontend and Python/FastAPI/SQLAlchemy 2 backend. No real payments enabled by default.

> The historical module notes below describe their original releases. For current deployment follow v0.8+ and the current release documentation.

## v0.29 — Deployment & Security (not production-approved)

- New `/security` wallet session controls; wallet-scoped revocation and outstanding challenge invalidation, with account-change guard in the frontend.
- Local backup now excludes authentication rows, seals a manifest, and leaves the application stopped for manual review. New verification and isolated recovery rehearsal tools.
- New production builds require real dependency locks. Candidate-lock generation workflow added; lockfiles are still missing and production builds are blocked until resolved.
- See [Deployment & Security](docs/DEPLOYMENT-SECURITY.md) for updated commands and limitations. Historical backup commands below are superseded.

## v0.28 — Launch Candidate (not production-approved)

- Public `/services` directory and shorter primary navigation; private routes retain their own authentication gates.
- CI now runs all frontend unit suites, embedded widget tests and staging/release tool tests.
- Release validator uses the `VERSION` file, distinguishes partial tests from clean passes, and excludes incomplete timed-out results.
- Staging explicitly disables both experimental mail modes; HTTPS smoke includes private messenger framing, public panel CSP and SDK delivery.
- Existing staging configs from older versions require adding `BUSINESS_MAIL_EXPERIMENTAL=false` to `deploy/staging/backend.env`; do not recreate volumes or overwrite credentials.
- See [Launch candidate checklist](docs/LAUNCH-CANDIDATE.md). No real deployment, payment enablement, cryptographic audit or production approval.

## v0.27 — Canary Embedded

Public sandboxed widget panel, configurable destinations and appearance, SDK v3, live developer preview and direct-link fallback. Private chat and MetaMask remain top-level on the official origin. See [Canary Embedded](docs/CANARY-EMBEDDED.md).

## Local setup

Backend (Python 3.11+):

```sh
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8000
```

Frontend (Node 22):

```sh
cd frontend
cp .env.example .env
npm install
npm run dev
```

Open http://localhost:5173/en. API docs: http://localhost:8000/docs. Set `ADMIN_WALLET` in backend `.env` to your own EVM address, restart the API, connect the wallet and open `/admin`. Backend verifies admin on every admin endpoint. No wallet seed phrase or private signing key is needed.

## Database

SQLite: `DATABASE_URL=sqlite:///./canary.db` (local development). PostgreSQL: `DATABASE_URL=postgresql+psycopg://canary:YOUR_PASSWORD@localhost:5432/canary`. Startup creates tables for the MVP. Add Alembic migrations before real deployments. Do not expose PostgreSQL publicly.

## Crypto checkout

Default chain ID 8453 (Base); use a testnet and test tokens first. Set the actual RPC URL, chain ID, verified six-decimal USDC contract and your treasury address. Never use a private key in configuration. Enable `PAYMENTS_ENABLED=true` only in a test deployment. Prices are denominated in USDC, not EUR; no FX conversion. Server quotes use integer atomic units, a vertical multiplier from 1 to 50 (discrete linear gradient), sold-area multiplier and minimum order. Reservations use unique 10×10 cells and expire after 15 minutes. MetaMask sends ERC-20 transfer. Confirmation verifies the receipt, token, sender, treasury, amount, time and minimum block depth, and prevents transaction reuse. The user manually submits the transaction hash; no automatic recovery for late payments. Before mainnet: implement a payment-intent contract or unique payment addresses, durable reconciliation/refund flow, finality appropriate to chain, rate limits and reservations per wallet. Review token decimals/contract and RPC trust. No real payment has been tested here.

## AI and wall

Set `OPENAI_API_KEY` and a compatible `IMAGE_MODEL` on the backend only. Paid orders grant wallet credits. Each request consumes one credit before the provider call. Square PNG generation is routed through ImageService; v0.6 converts it to full and thumbnail WebP objects using the private storage engine. Manual approval is required for public display. Multiple non-overlapping artworks can occupy a purchased space through Studio. Merging separate orders, aspect-specific generation, configurable credit packages, monetary budgets, automatic moderation, retries/refunds and durable jobs remain follow-up work. Legacy base64 data can be migrated explicitly; see the v0.6 section below. Public art pages are SSR with Open Graph image/title/description. Set `PUBLIC_API_URL` to a publicly reachable HTTPS backend for social previews. Native share/copy and X/Telegram share links are provided; social sites control preview behavior.

## Messaging

Wallet login uses a signed, expiring, single-use, origin-bound challenge (custom EIP-191 message, not full SIWE). Session tokens are random, hashed in the database, held in memory on frontend. TweetNaCl box uses local IndexedDB X25519 keys; wallet signs the public-key binding. Sender and recipient copies are separately encrypted. No private encryption keys on backend. Direct delivery requires a published recipient key. v0.5 adds an opt-in sender-encrypted pending queue for recipients without a key; it requires sender-device release after the recipient activates encryption. Offline-sender delivery is not implemented. Encrypted local key backup is available; rotation, automatic multi-device sync, forward secrecy, key transparency and independent cryptographic review remain outstanding. Browser storage loss without a backup loses access. Server sees routing metadata. A malicious frontend or XSS can access keys; HTTPS, CSP, dependency audit and trusted frontend delivery are essential.

Quotas are global and per-wallet; UTC day/month counters persist after deletion. Inbox/sent filtering by address and bulk deletion; contacts are private to the wallet via API authorization (not encrypted at rest). Storage measured as envelope bytes per visible copy, not total physical database bytes. Recipient storage checked before delivery; Pending mailbox limits and blocking are now available in v0.5; general anti-spam, trash and scheduled cleanup remain to be implemented. Plain text in UI; server cannot inspect ciphertext to verify underlying content. Admin settings and user usage endpoints require configured wallet. Admin can review public art only, not plaintext private messages.

## Architecture

- `backend/app/routes`: separate auth, mail, wall, art, admin, health routers.
- `backend/app/services.py`: domain service classes, quota and inventory transactions.
- `backend/app/security.py`: identity and session authorization.
- `backend/app/payments.py`, `ai.py`: provider boundaries.
- `backend/app/models.py`, `db.py`, `schemas.py`: SQLAlchemy models, sessions, API validation.
- `frontend/src/lib`: API client, wallet provider interface, encryption service, i18n catalog, reusable components.
- `frontend/src/routes`: landing, wall, inbox, admin, public artwork.

## Verification

```sh
cd backend
python -m pytest -q
cd ../frontend
npm run check
npm run build
```

Verified in creation environment: Python syntax compilation; in-memory SQLite schema and exclusive cell test. Full integration tests, frontend build, PostgreSQL, MetaMask, OpenAI and on-chain checkout require dependencies/services not available in the creation environment. No production deployment. Do not accept money before complete integration testing and security review. Add reverse-proxy body limits, HTTPS, CSP, rate limits, secure session invalidation, wallet-change handling, audit logs, migrations, monitoring, backups, storage limits and public content terms/moderation procedures before launch.

## v0.2
- Independent fixed-point PricingEngine, linear vertical 1–50x gradient and occupancy tiers; USDC minimum still applies.
- Reusable visual rectangle selector with overlap feedback; server remains authoritative.
- Admin overview and manual maintenance endpoint for expired sessions, challenges, reservations and obsolete send counters. No automatic deletion of live mailbox copies.
- Remaining production blockers: payment reconciliation after reservation expiry, full end-to-end testing, unregistered wallet encryption, multiple artworks per rectangle, image budget and object storage. Payments remain disabled by default.

## v0.3 — AI Artwork Studio

Open `/studio` after signing in and completing a paid order. Load spaces, choose an order, set absolute canvas coordinates in 10-pixel increments, write a prompt and generate variants individually. Each generation attempt reserves one wallet credit before contacting OpenAI. Draft previews require the owner's bearer token. Submit selected variants for admin review; approved non-overlapping rectangles render independently on the public wall. Unused drafts and rejected works can be discarded. The public wall crops square source images with CSS object-fit; custom aspect-ratio generation, merging across orders and interactive crop editing are not implemented.

New additive SQLAlchemy tables: `studio_placements`, `generation_jobs`. Existing approved works without placements occupy their full original order. Existing unapproved v0.2 works are not migrated to the new review queue; export or migrate them manually before upgrading a database with real data. Back up the DB before upgrade. Existing generation endpoint is replaced by `/studio/orders/{id}/generate`. Public art links remain unchanged.

AI limits: `AI_DAILY_GENERATIONS=100`, `AI_WALLET_DAILY_GENERATIONS=20`, `AI_MAX_DRAFTS_PER_ORDER=30` (UTC day, generation attempts, includes failed attempts). Configuration is server-side via environment; these are count limits, not monetary ceilings. A provider failure leaves the credit consumed pending reconciliation to prevent accidental repeated charges. There is no background job recovery yet. Provider calls remain synchronous. No live OpenAI requests were performed. Payments remain disabled by default; do not enable production payments before reconciliation and security testing. PostgreSQL and frontend build not verified.

Test command: `cd backend && python -m pytest -q tests/test_studio_geometry.py tests/test_schema.py tests/test_pricing.py` (5 passing in the development environment). Full API tests need eth-account/web3 and all requirements. The frontend needs `npm install && npm run check && npm run build` in a network-enabled environment.

## v0.4 — Crypto Payment Engine (supersedes the older checkout notes)

Payments are still **disabled by default**. No real USDC has been transferred or verified in this environment. Use a fresh database and testnet tokens for validation. For example, Base Sepolia uses chain ID 84532; configure a trusted testnet RPC and independently verify the test token contract and its six decimals. Never put a seed phrase or treasury signing key into the application.

### Modules and data
- `app/payments.py`: provider adapter, immutable terms, receipt validation independent of web3, canonical-block and finality checks.
- `app/checkout.py`: reservation, unique payment reference, ownership, expiry, atomic settlement and review queue.
- `app/locking.py`: shared serialization lock for inventory and quota changes (SQLite write lock or PostgreSQL policy row lock).
- Additive tables `payment_intents` and `payment_evidence`: snapshot chain, token, treasury, amount, confirmation policy, starting block and deadline; record accepted transaction hash, block hash/time and outcome. Back up before upgrade. Existing paid orders remain valid; unpaid legacy orders lack immutable terms and cannot automatically settle or create new checkouts for that wallet. Reconcile them manually before marking them cancelled in a controlled migration. Do not delete historical transaction evidence. Do not run older application versions against the upgraded database.
- `frontend/src/lib/payments.ts` and `PaymentCheckout.svelte`: reusable checkout client, countdown, exact USDC amount, locally remembered transaction hash, recovery from My orders, verification status.

### Exact amounts and reconciliation
A base price is quoted in six-decimal atomic USDC units. During reservation the quote is rounded UP to the next cent and a unique suffix of 0–9,999 atomic units is selected, never reused for the same payer/chain/token/treasury. Total adjustment is less than 0.02 USDC; the exact amount is shown before MetaMask approval. A price bucket has at most 10,000 references for the same payer and destination; exhaustion fails closed. This avoids ambiguity between new same-price orders without deploying a smart contract. Only direct ERC-20 transfer calls from the reserving EOA are supported (no routers, smart accounts, or batch transfers). The token and network are trusted configuration; the verifier checks RPC chain ID, transaction/calldata, successful receipt, transfer event, canonical block hash, minimum confirmations and optionally the finalized block. A provider that does not support finalized blocks will fail closed with finality enabled. No automatic chain switching is performed.

Reservation expiration releases space; it does not erase the order. The user can submit a transaction hash after expiry. If a valid payment was mined on time and all cells remain available, the order is allocated and credits awarded once. Otherwise a verified transfer mined after expiry, or an on-time transfer whose space was reallocated, is recorded as `payment_review` with no credits or allocation. The admin queue is `/admin/payments/review`; users can reopen the order from `/wall`. Review is a read-only exception queue, not a refund implementation. No automatic scanning, notification, refund, retry worker, replacement-hash discovery or admin resolution workflow is implemented. Unexpected amounts, wrong token/network, multiple transfers to the same order, and transfers without an order still need support/manual investigation. Do not send funds a second time when verification is pending. Local hash recovery is browser-specific, not authoritative. The treasury wallet is controlled externally. Finality and canonicality rely on the configured RPC; production needs independent verification and reorg monitoring.

### Configuration
```
PAYMENTS_ENABLED=false
PAYMENT_CONFIRMATIONS=12
PAYMENT_REQUIRE_FINALIZED=true
PAYMENT_RESERVATION_SECONDS=900
PAYMENT_MAX_ACTIVE_ORDERS=3
```
The settings are server configuration, not editable in the admin UI in this version. Old intents retain their terms. Keep a compatible RPC available to settle older intents before changing networks. The current service uses one configured RPC endpoint. A full multi-chain provider registry is future work.

### Verification and remaining launch blockers
```
cd backend
python -m pytest -q tests/test_checkout.py tests/test_pricing.py tests/test_schema.py tests/test_studio_geometry.py
python -m compileall -q app tests
```
27 tests passed in the creation environment, including two concurrent settlement requests using separate SQLite sessions, idempotency, exact receipt checks, expiry/reallocation and legacy-order rejection. RPC tests use synthetic transaction/receipt data or a fake verifier. Full pytest collection failed because `eth_account` is not installed; `web3` is also absent. SvelteKit build and PostgreSQL have not been verified. No Base Sepolia or mainnet transaction was executed. Production still requires real testnet end-to-end testing, durable chain ingestion and reconciliation/refunds, operational alerts, migration tooling, anti-abuse limits, authentication and security audit. Payment receipts and claims must be reviewed with a real treasury balance before accepting money.

## v0.5 — Encryption Engine: deferred delivery and key recovery

**This release implements encrypted deferred delivery, not recipient-only offline unlocking.** An Ethereum address alone does not supply an encryption public key; the sender must return on a device with its original encryption key (or restored backup). No threshold service is activated and there is no server-held decryption key or plaintext fallback. MetaMask signs identity and key binding, not ciphertext decryption. Do not advertise automatic first-login decryption while the sender is offline.

### Try the flow locally (after installing dependencies)

1. Sign in with wallet A and open `/inbox`; select **Activate encryption / Refresh & deliver queued**. Save an encrypted key backup under Encryption key backup.
2. Enter wallet B, which has not yet published its encryption key. Write plain text, enable the explicit deferred-delivery checkbox and send. The message appears in Outgoing, with the original expiry. It counts against A's daily/monthly send quota and reserves the full eventual envelope size in A's storage.
3. Sign in with wallet B in a separate browser profile. Incoming pending notices show sender and expiry only. Activate encryption. B may decline or block the sender. B still cannot read the pending text yet.
4. Return to wallet A on the original device. Press Refresh & deliver queued (or Deliver for an individual message). The browser verifies B's signed key, decrypts A's own box locally and encrypts the recipient copy. FastAPI atomically moves the pending message into ordinary messages; no extra send quota is consumed. If B's inbox is full, the message remains pending.
5. Refresh wallet B's inbox and click Decrypt. The server never receives the cleartext. This walkthrough is a manual acceptance test to execute with real MetaMask; it has not been run in the creation environment.

### Backend architecture and upgrade

- `app/mail_service.py`: isolated service for direct mail, queue, release, cancellation, per-wallet quota, blocks; `app/mail_envelopes.py`: structural validation and canonical serialized envelope sizing; `app/routes/mail.py`: authenticated transport only.
- `pending_mail`, `pending_mail_policy`, `pending_attempts`, `pending_deliveries`, `mail_blocks` are additive tables. Startup creates them and initializes the policy row. Existing message/key tables are unchanged. Back up the database before upgrading; do not run old and new processes together. Legacy two-box envelopes remain readable; new v2 envelopes include sender/recipient context inside ciphertext. Existing keys are intentionally immutable; an old local key that was lost cannot be reconstructed by signing again.
- `GET/POST /messages/pending`, `POST /messages/pending/{id}/release`, `DELETE /messages/pending/{id}`, `GET/POST /mail/blocks`, `DELETE /mail/blocks/{wallet}`. Outgoing results contain the sender box, incoming results contain metadata only. Key directory reads now require authentication. `GET/PATCH /admin/mail/pending-policy` requires admin; admin overview reports live pending count. Private authenticated responses are marked `Cache-Control: no-store`.
- All mutating mail/registration operations relevant to quota and delivery use the shared DB write lock. Pending delivery records allow idempotent retry for 365 days if retained (no double message or quota). Pending cancellation/expiry releases storage reservation, never restores send quota. Recipient storage checked at release. Blocking removes matching pending messages and rejects future direct/pending sends; existing delivered messages remain. Existing pending expiration is fixed at enqueue, not retroactively altered by policy changes.
- Default pending policy: enabled, 180-day retention, at most 100 active outgoing and 50 incoming per wallet, 3 attempts per sender/recipient pair per UTC day. Admin can change these defaults, disable new pending mail, and run maintenance. Expired items are immediately excluded from listing/usage, physically purged by manual cleanup. Schedule cleanup separately before launch. The per-recipient cap protects storage but a Sybil attack could fill it; wallet-level limits are not proof of unique humans. General rate limits and admission controls still required.

### Frontend modules

`src/lib/encryption/{types,codec,key-store,local,backup,mail-client}.ts` separate contracts, serialization, identity storage and signed directory, NaCl encryption, local backup and orchestration. `src/lib/crypto.ts` remains a compatibility entry point. Reusable `WalletInbox`, `PendingMailbox`, `KeyBackup`, `PendingPolicy` components. Account changes/disconnect clear the local session; inbox is keyed by session token. Key generation persists locally before registration; a different key is never silently overwritten. Backup is an encrypted JSON file using AES-256-GCM, random salt/IV, PBKDF2-SHA256 with 600,000 iterations and wallet-bound authenticated data. A strong unique passphrase is required (minimum length 12); restore checks against the signed registered public key and refuses overwriting a different local key. Backup is not uploaded; loss of both device key and backup is unrecoverable. Use HTTPS (or localhost during development). No claim of audited cryptography: browser code, IndexedDB, supply chain, wallet, key directory availability and delivery origin are trusted; an XSS or hostile delivered frontend can read keys/text. No forward secrecy, key rotation, key transparency or protection against replay by a malicious server. Structural server checks cannot determine whether a malicious client encrypted real text. Plaintext is rendered as text, not HTML. No file attachments in mail.

### Offline-address encryption research (not active)

The `AddressEncryptionProvider` interface is a future boundary only. It has no implementation, no mock fallback and no API accepting a purported threshold ciphertext. We checked current provider status on 2026-12-09: [Lit v3 announcement](https://spark.litprotocol.com/introducing-lit-protocol-v3-chipotle/) and [Chipotle whitepaper](https://litprotocol.com/whitepaper) describe a redesigned TEE and authorization model, not a drop-in replacement of the earlier wallet-condition SDK. [TACo project documentation](https://github.com/nucypher/taco-docs) describes a stewardship transition and intended relaunch; stable production availability was not verified. Do not integrate legacy SDKs based on obsolete examples. Before enabling automatic offline delivery: verify maintained service and costs, provider-independent identity conditions, browser-only encryption and local decryption, authorization bound to wallet signature and ephemeral key, denial for any unauthorized wallet (including the backend operator), expiry/replay resistance, provider trust and shutdown/recovery guarantees, SDK licensing, and run a test where A never returns after sending and B can decrypt after first signup. Audit independently. This is a separate release blocker.

### Verification

```
cd backend
python -m pytest -q tests/test_pending_mail.py tests/test_checkout.py tests/test_pricing.py tests/test_schema.py tests/test_studio_geometry.py
python -m compileall -q app tests
cd ../frontend
npm run test:mail
npm install
npm run check
npm run build
```
51 selected backend tests passed (24 new pending-mail/codec cases, 27 existing); 3 dependency-free Node 22 TypeScript codec tests passed. Backend tests use synthetic ciphertext, not actual NaCl encryption. Added a full HTTP integration test to `tests/test_api.py` but it was not run: eth-account and web3 are unavailable. `npm install` failed due to DNS resolution for registry.npmjs.org; Svelte build, browser encryption/backup, real wallet signatures, PostgreSQL and all live integrations remain unverified. Payments remain disabled by default. No production deployment. Continue with the offline-provider validation and storage/CDN after validating this version.

## v0.6 — Storage Engine, image delivery and maintenance

New images are stored outside SQL. `artwork_assets` records object identifiers, owner, byte sizes, dimensions and creation time; the existing `artworks.image` column remains for backward-compatible migration but is empty for new and migrated assets. `image_storage_policy` and `image_storage_overrides` keep quotas separate from mail. Defaults: 100 MiB per wallet and 10 GiB globally, including both WebP versions and conservative base64 length for unmigrated legacy images. Admin may adjust global limits and overrides. Lowering a quota does not delete existing work. No new asset can be stored if its final size exceeds the quota; capacity is rechecked under the shared write lock after generation. AI credits are still charged/reserved before generation, including when a subsequent storage failure prevents saving. Drafts/rejected images can be discarded to free logical quota; no published-image deletion is introduced in this version. Actual physical usage can be larger until cleanup. Admin storage audit reports managed object bytes, orphans, missing files and size mismatches; it excludes S3 versions, unrelated objects, filesystem overhead and unfinished temporary files.

### Image processing and access

`storage/processing.py`: validates base64, caps decoded input at 8 MiB, rejects animations, unsupported formats and excessive dimensions, re-encodes to WebP without source metadata; longer edge capped at 1024 px for main image and 256 px for thumbnail (no upscaling). Alpha flattened on white. Wall requests thumbnails using lazy image loading, detail pages and social preview use the main image. Thumbnail loading is not a full canvas virtualization system. Metadata API does not include image data. Moderation must retrieve both objects successfully before publishing. Private image requests require the wallet owner or, for review, the admin; unpublished works return 404 on public URLs. The Svelte `PrivateArtworkImage` component fetches authenticated blobs and revokes their object URLs on session change/unmount. Public image routes send a five-minute cache lifetime; private routes send `no-store`. Native file sharing uses actual WebP MIME type, but social platform preview/file compatibility varies; a dedicated JPEG social card is future work.

### Local configuration (default)

```env
STORAGE_BACKEND=local
STORAGE_LOCAL_DIR=./private-media
STORAGE_ORPHAN_GRACE_SECONDS=86400
```

Run from `backend/`. Keep the storage directory outside the web root, restrict filesystem access to the API service account, mount it as durable data, and back it up with the database. Do not mount it as static assets. Local storage is suitable for a single host; multiple API hosts require shared object storage. Changing the storage backend or prefix is not a data migration: existing objects must be copied and verified before switching configuration. Use a unique prefix for each environment/database.

### S3 / MinIO configuration

`storage/objects.py` provides a common `ObjectStore` interface, atomic local file writes, bounded object reads and an S3 adapter. The SDK uses standard AWS credentials or workload IAM roles. All objects must be private: block public access on the bucket, do not allow anonymous GET/list/write, and grant the runtime only the required bucket/prefix permissions (ListBucket for the prefix, GetObject/PutObject/DeleteObject within it). Use TLS for remote endpoints and server-side encryption configured on the bucket. No keys are sent to browsers. A production S3 versioned bucket needs an explicit noncurrent-version lifecycle policy if desired; the cleanup routine does not delete versions. S3-compatible endpoint behavior, credentials and IAM configuration must be tested before using production data.

For optional local MinIO, `compose.storage.yml` provides a development-only service bound to localhost. Choose and set a trusted pinned MinIO container image and development credentials in your shell (`MINIO_IMAGE`, `MINIO_ROOT_USER`, `MINIO_ROOT_PASSWORD`); then run `docker compose -f compose.storage.yml up -d`. In the console at http://localhost:9001 create a **private** bucket called `canary-media`. Use a scoped development access key where possible. Add to backend `.env`:

```env
STORAGE_BACKEND=s3
STORAGE_S3_BUCKET=canary-media
STORAGE_S3_REGION=us-east-1
STORAGE_S3_ENDPOINT=http://localhost:9000
STORAGE_S3_PREFIX=canary-dev
```

Export `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` in the backend process environment (or use an IAM role for AWS); do not put credentials in the frontend or commit them. For AWS S3 leave `STORAGE_S3_ENDPOINT` empty, choose the actual bucket region and a unique prefix. MinIO compose and remote S3 were not run in this environment.

### CDN deployment contract

The API is the origin and still authorizes each uncached public image. Configure CDN caching only for successful anonymous GET/HEAD responses at `/art/{id}/image`, with the complete query string (`variant=thumb` versus `full`) in the cache key. Honor `Cache-Control`, bypass requests with Authorization or cookies, never cache `/studio/`, `/admin/`, `/me/` or other private paths, and disable caching of errors. Never point the public CDN directly at the private bucket or expose local storage. Use a reachable HTTPS `PUBLIC_API_URL` and `VITE_API_URL` for public shares. Purge cached public objects if removed by future moderation tools. CDN itself is not provisioned or tested by this version.

### Upgrade from v0.5

1. Stop writes and take a coordinated backup of SQL and all media. Upgrade source, install updated backend requirements, configure private storage, and start API to create the three new tables. No legacy column is dropped.
2. In admin Storage select **Migrate legacy images**; alternatively run `cd backend && python -m app.storage.maintenance migrate --limit 20`. Repeat until `remaining=0`, investigate `failed_ids` (invalid legacy records need manual repair). Each asset has its own transaction. Source stays in SQL if storage/commit fails. A failed object write may leave an orphan; migration does not consume AI credits or alter approval. Existing images remain readable through authorized legacy conversion until migrated. Migration bypasses new-purchase quotas to preserve already stored work.
3. Run `python -m app.storage.maintenance audit` and verify no missing objects/size mismatches. Test published and private image access, social sharing and moderation. Keep the backup; never restore SQL alone and then run cleanup against a mismatched bucket. SQL storage space freed by clearing base64 may require separately planned DB compaction.
4. Schedule `python -m app.storage.maintenance cleanup --limit 100` on a trusted host (for example nightly via cron). Cleanup scans only managed keys in the configured prefix, skips any referenced object and skips objects younger than `max(3600, STORAGE_ORPHAN_GRACE_SECONDS)`. The grace period is measured from object modification, not from deletion of the SQL reference. Each run deletes at most the configured number of eligible objects; use separate prefixes and do not run it during a restore. No scheduler is installed automatically. Failed/crashed temporary local file writes may require manual cleanup outside this managed-key routine.

### API additions

- `GET /me/art-storage`: wallet usage and effective quota.
- `GET/PATCH /admin/storage`: global logical usage and policy.
- `GET /admin/storage/users?offset=0&limit=50`, `PATCH /admin/storage/users/{wallet}`: per-wallet usage and override (null resets).
- `POST /admin/storage/migrate`, `/cleanup`, `/audit`: manual maintenance.
- `GET /admin/review/{id}/image`: authenticated review-only image.
- `GET /art/{id}/image?variant=thumb`: public thumbnail; `full` default.
- `GET /studio/art/{id}/image?variant=thumb`: owner-only image.

### Verification and remaining risks

67 selected Python tests (including 16 new storage cases), three dependency-free Node mail-codec tests, and Python syntax compilation passed locally. The S3 adapter is tested with a mocked client only; the HTTP authorization/cache test was added but not executed because `eth_account` and `web3` remain unavailable. Frontend build was not run: offline npm cache lacks SvelteKit adapter dependency. No real OpenAI calls, S3/MinIO/CDN, PostgreSQL, MetaMask or on-chain payment test. No production deployment. The MVP uses the shared DB write lock around bounded media writes and explicit maintenance; a slow object service or large audit may block unrelated writes. Replace this with durable staging jobs and granular locks before scaling, and use coordinated backup, reconciliation and monitoring. Quotas measure logical live objects rather than a hard provider billing cap; reserve storage per running job and monitor physical overhead in a production version. Images cannot be read from SQL alone after migration. Payments remain disabled by default; offline-sender encryption is still unresolved. Next: Growth Engine (SEO, localized pages, sitemap, share cards, privacy-conscious analytics and referrals), then production testing and security hardening.

## v0.7 — Growth Engine (2026-12-09)

### New modules
- `app/growth/service.py`: `PublicCatalog` (paid + approved artwork, metadata only, cursor pagination), `GrowthService` (explicit wallet referrals, aggregate counters, daily snapshots).
- `app/growth/cards.py`: JPEG 1200×630 social cards composed server-side from an approved artwork. Images contain the title, dimensions, coordinates and shortened public wallet address. Built-in Pillow font may not cover all scripts.
- `app/routes/growth.py`: public catalog, cards, history, authenticated referral claim and admin metrics/snapshot routes.
- `src/lib/server/public-site.ts`: configured canonical site origin, private backend origin, cursor pagination for the sitemap.
- `src/lib/growth/`: isolated share links, XML escaping and optional analytics. Reusable `ArtworkShare`, `ReferralClaim`, `GrowthAdmin` components.
- Public SSR wall, artwork detail, localized landing (`/en`, `/it`), `/history`, `/robots.txt`, `/sitemap.xml`, and same-origin `/art/{id}/media/{full|thumb|card}`. Artwork page CTA can prefill the wallet address in the inbox; user still explicitly sends their message.

### Configuration
Set `PUBLIC_SITE_URL` (absolute public frontend origin, no path), `INTERNAL_API_URL` (backend origin reachable by SvelteKit server), and `VITE_API_URL` (backend URL reachable by browser) in `frontend/.env`. `PUBLIC_API_URL` remains a fallback backend origin. In production configure TLS and `APP_ORIGIN` for CORS. Set the public site URL explicitly; otherwise canonical links default to localhost. Private screens receive `X-Robots-Tag: noindex, nofollow`; robots directives are advisory and not an access-control mechanism. Actual access is enforced by backend authentication. No claims of offline delivery to unregistered recipients are made in landing copy.

Optional analytics: `GROWTH_ANALYTICS_ENABLED=false` in backend and `VITE_GROWTH_ANALYTICS_ENABLED=false` in frontend by default. To enable set both true (rebuild frontend after changing VITE variable). Counts aggregate `wall_view`, `art_view`, `share_click` by UTC day with no app-level event identifiers, IP records, cookies or wallet identity. Counts reflect browser page mounts and share interactions, not unique visitors or successful social posts. Public event requests are spoofable; do not use these numbers for billing, rewards or investment reporting. Add reverse-proxy rate limiting before enabling publicly; review proxy/access logs, consent and local privacy requirements independently. Referrals are separate: user must explicitly claim an artwork invitation after wallet login, one attribution per wallet (including existing wallets), no self-referrals, no rewards and no persistent referral cookie. The paid-wallet overlap is not an acquisition conversion metric (orders may predate attribution).

### History and scheduled maintenance
Existing installations: back up database and object storage; restart backend to create the three new tables (`growth_referrals`, `growth_daily`, `wall_snapshots`) via `create_all`. No existing columns changed. Capture a snapshot manually in Admin > Growth & analytics or schedule this command daily using cron/systemd (not scheduled automatically):

```bash
cd backend
python -m app.growth.maintenance
```

This records the first snapshot of each UTC day and removes daily analytics counters older than 90 days. No invented historical data; the first snapshot starts the history. `/history` shows up to 366 daily records with manual navigation, not a rendered video/GIF. Frames store placement metadata and reference the current approved artwork; removed/unapproved artworks are filtered out, and cached public media can remain visible for up to five minutes. It is not a permanent archive of original image bytes. Snapshot size and sitemap are bounded by the current one-million-pixel wall / 10×10 minimum block. A public social platform may cache previews longer, outside our control. Production CDN purge and content revocation procedures remain outstanding.

### Social share
X, Telegram, WhatsApp links contain an editable caption and canonical artwork URL. Native share can send a file after pressing Prepare image file, if the device supports Web Share files; otherwise it shares the URL or copies caption and URL. Saving the WebP is available separately. No auto-posting or guaranteed attachment upload to third-party platforms. Public card and artwork endpoints only serve approved artworks on paid orders. Public sharing of artwork identifies the owning wallet; this does not expose private messages or keys.

### Tests in this environment
- `cd backend && python -m pytest -q --ignore=tests/test_api.py`: 80 passed (13 new tests).
- `cd frontend && npm run test:mail && npm run test:growth`: 6 passed (3 new tests).
- Python compileall passed. Full HTTP suite fails collection because `eth_account` is absent; `web3` is absent too. npm dependencies are not cached (`npm install --offline` fails), so SvelteKit build/typecheck and browser integration remain unverified. PostgreSQL, actual social previews, CDN, MetaMask, OpenAI and testnet remain untested. Do not enable payments in production before independent review and testnet validation. Offline threshold encryption, automated payment reconciliation/refunds, full app translation and production security are still outstanding.

# v0.8 — Deployment candidate (not production certified)

## What's new

- Separate non-root backend and frontend images; Caddy is the only service exposing host ports. PostgreSQL and Redis on an internal network; proxy forwarded headers trusted only from the fixed Caddy address. Check the `172.29.81.0/24` subnet for collisions before deployment.
- Same-origin browser API under `/api`, SSR uses `INTERNAL_API_URL`. Automatic TLS with Caddy for a public domain whose DNS points to the host. SvelteKit production CSP (no `unsafe-eval`, inline styles allowed), security response headers, private no-store, bounded request bodies, IP-HMAC fixed-window rate limits using Redis. Redis failure rejects API traffic rather than bypassing limits. Local development uses a bounded in-memory limiter. This is not a DDoS defense; SSR calls share an internal client bucket and must be load-tested. Redis is ephemeral and its counters reset on restart.
- Production validation requires HTTPS origin, administrator wallet, PostgreSQL and Redis. SQLite remains supported for local development. API docs are disabled in production. `/health` is liveness; `/ready` checks database revision and Redis. Readiness does not certify external blockchain, AI or object storage.
- Logout revokes the bearer session; frontend clears sessions on MetaMask account changes/disconnect. Sessions are held in browser memory. Wallet authentication remains EIP-191 for EOA wallets, not smart-contract wallet login. Admin mutation metadata (route template, method, status) is written to application logs without request bodies/tokens. This is an operational log, not an immutable database audit trail.
- Separate single maintenance worker: every five minutes for expired mail, sessions and reservations; daily media cleanup and growth snapshot/analytics retention. Generation jobs remain synchronous API calls, not a durable queue; no automatic retries of paid AI requests.
- GitHub Actions workflow for backend, PostgreSQL/Redis integration, frontend checks/build and dependency audits. It has not been run on GitHub in this environment. Dependencies use version ranges, not yet reproducible locked builds; pin and audit before release.

## Staging installation

Use a disposable host, a domain pointing to it, Docker Engine with Compose v2 and HTTPS. Do not reuse the production wallet or live funds for staging. `compose.yml` uses local persistent media by default; the separate `compose.storage.yml` is still available for manual MinIO testing. No MinIO credentials or public bucket are created by the main stack.

```sh
cp deploy/compose.env.example deploy/compose.env
cp deploy/backend.env.example deploy/backend.env
openssl rand -hex 32  # PostgreSQL password; copy to both files
openssl rand -hex 32  # RATE_LIMIT_SECRET in backend.env
# Set SITE_HOST, SITE_ORIGIN, ADMIN_WALLET; ensure DATABASE_URL matches the DB password.
chmod 600 deploy/compose.env deploy/backend.env
docker compose --env-file deploy/compose.env config --quiet
docker compose --env-file deploy/compose.env up -d --build
docker compose --env-file deploy/compose.env ps
curl -fsS https://YOUR_HOST/api/ready
```

Keep `PAYMENTS_ENABLED=false`. The migration container runs once before API startup, and seeds singleton policies. Never run multiple migration/bootstrap processes concurrently. `EVM_CHAIN_ID=84532` in staging example; configure verified test token/treasury/RPC and run testnet payment tests before enabling even testnet payments. Never store treasury private keys. AI is separately disabled in practice until API credentials/model are configured; set provider budget and test moderation. To use S3 instead, supply a private bucket, dedicated prefix and least-privilege credentials; live S3/MinIO not tested. No automatic CDN purge is provided.

## Schema migrations

`0001_baseline` is a frozen explicit migration generated from the v0.7 SQLAlchemy metadata, not a runtime call to `create_all`. `python -m app.deploy` creates a fresh schema or stamps an existing unversioned schema only if Alembic comparison detects no differences, then upgrades and seeds. Comparison is not an exhaustive audit of constraints/defaults/data. Back up, inspect and rehearse adoption on a copy before upgrading an existing deployment. If a mismatch is detected the bootstrap stops; do not force stamp. Downgrade intentionally refuses destructive operations. Development may continue using automatic schema creation for disposable DBs; use migrations for persisted data.

```sh
cd backend
python -m app.deploy
alembic check
```

For upgrade deploy, stop writers first, take a coordinated backup and explicitly rerun the migration service before starting new API workers. Do not rely on an old completed migration container. Do not convert an existing SQLite data file into PostgreSQL by simply changing DATABASE_URL; export/import and validate separately.

## Backups and recovery

For the default **local** storage Compose deployment, the v0.29 command `bash deploy/backup.sh --writers-stopped` stops application services, takes a PostgreSQL custom-format dump (without session/challenge rows) and media tarball, writes and verifies a SHA256 manifest, and leaves the stack stopped for manual review. Stop external writers first. See the [current recovery runbook](docs/DEPLOYMENT-SECURITY.md). This entails downtime. Encrypt the backup, copy it off-host, restrict access (it contains user metadata and private drafts), and separately protect configuration/secrets. It has not been executed against Docker in this environment. For S3, use a separately coordinated bucket backup/versioning policy, not this script.

Rehearse restore on an isolated fresh stack with matching software/configuration. Check the checksum manifest first. Start only DB/Redis, do **not** start migrations or writers yet; restore into an empty `canary` database using `pg_restore --exit-on-error --no-owner -U canary -d canary` through `docker compose exec -T db` with the dump redirected into stdin. Restore the trusted media archive into an empty media volume using `docker compose run --rm --no-deps -T backend tar -C /media -xzf -` with the archive redirected into stdin. Commands require `--env-file deploy/compose.env` (or the equivalent staging env) on every Compose invocation. Do not overwrite a live database or media directory. Run migration/bootstrap, media audit, check balances/quotas and test authentication and payment reconciliation before reopening traffic. User-side encryption keys must be backed up separately by users; a server backup cannot recover them.

## Verification status / release gates

Local selected suite: `cd backend && python -m pytest -q --ignore=tests/test_api.py` — 90 passed, 2 skipped (live service tests not configured). `cd frontend && npm run test:mail && npm run test:growth` — 6 passed. Full HTTP suite requires missing eth-account/web3; frontend check/build requires npm dependencies unavailable here. Docker, TLS, PostgreSQL/Redis services, S3 and real wallet/payment flows have not been tested here. Run CI, staging browser tests and load tests; audit dependencies, authorization, cryptography and payment logic independently before accepting real payments. Set up log retention/alerting and restore drills. Real-time chain ingestion/refunds and offline-recipient threshold encryption are still incomplete. Deployment is a candidate, not an audited or published service.

# v0.9 — Staging & Integration Testing

This version adds a standalone offline interactive demo in `demo/index.html`, four full-stack Playwright scenarios with a disposable loopback-only backend fixture, and a staging acceptance runbook in `docs/STAGING.md`. The fixture signs real test challenges and exercises the application code with synthetic payment receipts and sample images; it is not included in the production backend image and has no production bypass endpoints. The offline demo simulates all operations and must not be used for private messages or actual purchases.

Private frontend view content is keyed by the session token, and the API client checks for session changes after reading the response body and clears an expired current session on HTTP 401. These changes still require SvelteKit build and E2E validation.

Local validation for v0.9: 90 selected Python tests passed, two external-service tests skipped, six Node unit tests passed, and six offline demo tests passed in Chromium using HTML injected into an isolated page (browser navigation is restricted in this environment). The four real application browser scenarios were not executed because required dependencies could not be installed. No real blockchain payments, MetaMask extension, OpenAI calls, Docker deployment, PostgreSQL or Redis services were validated. See `docs/STAGING.md` for commands and remaining acceptance gates. Payments must stay disabled outside deliberately configured testnet staging.

# v0.10 — Operations Center

Added persistent AI queue, revision-checked operational controls, worker heartbeat records, credit reconciliation, submitted-payment hash monitoring, and an admin UI. See [Operations guide](docs/OPERATIONS.md) for updated API contracts, migration instructions, failure handling and limitations. The frontend and backend must be upgraded together. The old v0.9 offline demo remains unchanged. Keep real payments disabled until staging and independent security validation are complete.

## v0.11 — Business Intelligence

Added a read-only finance module under `/admin`, grouped verified receipts, UTC period filters, daily totals, vertical-zone analysis, referral attribution, estimated AI costs and unsold-wall value at current pricing, optional hypothetical contribution scenario, and authenticated CSV export. No new database tables. See [Finance guide](docs/FINANCE.md) for precise definitions, API and limitations. Upgrade both frontend and backend together. Actual invoice costs, refunds, accounting profit, and a complete credit ledger are not implemented. Payments remain disabled by default.


## v0.12 — Release candidate preparation

See [release runbook](docs/RELEASE.md) and [unpublished legal drafts](docs/LEGAL-DRAFTS.md). New moderation and reconciliation notes use migration `0003_moderation`. No production launch has been approved. Do not enable live payments before the acceptance gates. `PAYMENT_LIVE_APPROVED=false` is a new startup safeguard for networks other than Base Sepolia. All previous payment and encryption limitations still apply. The previous offline demo is unchanged.

## v0.13 — Design Lab & Launch Validation

Three selectable, fully navigable visual proposals in `demo/index.html`: Paper & Ink, Canary After Dark and Pixel Club. The production frontend remains unchanged until the owner selects a design. The demo adds canvas click selection, size presets, visible quote and a vertical price guide. See [DESIGN-LAB.md](docs/DESIGN-LAB.md). Run `python tools/validate_release.py --output validation.json` from a clean checkout; the validator reports passed and blocked gates without connecting to external services. Local run: 123 backend, 10 frontend unit and 10 demo tests passed (143 total); 2 backend service tests skipped. Full build, HTTP and real staging remain blocked. See `docs/validation-local.json`. Payments stay disabled by default; no real checkout or provider calls were made.

## v0.14 — Swiss Canary (selected direction D)

The selected Swiss design is implemented in SvelteKit source and in the standalone demo. See [Swiss Canary design and validation](docs/SWISS-CANARY.md). Open `demo/index.html` for a simulated interface; the real application retains its existing auth, payment and AI integrations. The local release validator passed 123 backend, 10 frontend helper and 12 standalone browser tests (145 total); 2 backend service tests skipped. Real SvelteKit check/build and integration gates remain blocked. Real payments remain disabled by default.

## v0.15 — Swiss Canary: full-site interface

All public and private routes use the approved Swiss Canary visual system. Admin is divided into eight workspaces; inbox into five views; Studio loads paid spaces automatically and has a separate queue panel. Artwork detail, history, content policy, errors, responsive navigation and footer are aligned. Existing API endpoints, backend models, payment defaults and encryption behavior remain unchanged. The standalone demo contains all major page types and simulated controls; it is not the compiled application. See [Full-site design notes](docs/SWISS-FULL-SITE.md).

## v0.16 — Commerce

Swiss Canary now includes an AI credit shop in Studio, a shared payment reference and evidence registry, and administrator verification of full refunds for unallocated payments. The shop and payments are disabled by default. See [Commerce guide](docs/COMMERCE.md) for staging instructions, proposed packages, limitations and the separate finance export. Migration `0004_commerce` is additive. `demo/index.html` illustrates the credit shop with simulated purchases only.

## v0.17 — Experimental offline mail

Optional, development-only two-authority sealed-share delivery, recipient claim without sender return, and wallet-signed envelope. Normal NaCl/deferred mode remains default. Not pure E2EE; both authorities can collude. See [experimental setup and threat model](docs/OFFLINE-MAIL.md). No schema migration.

## v0.18 — isolated staging

The new [staging quickstart](docs/STAGING-QUICKSTART.md) provides a separate loopback-only HTTPS stack, configuration generator, strict doctor, certificate export, external smoke and internal worker/storage probe. The Swiss Canary interface displays a staging warning when enabled by the runtime environment. Run `python tools/staging.py --help` for the operator commands. Production configuration and the development-only offline encryption experiment are unchanged. Docker deployment has not been verified in the authoring environment; consult the release report.

## v0.19 — Launch Experience

Optional bilingual first-visit tour and help, private live activity counts, clearer wallet and payment guidance, and updated standalone demo. See [Launch Experience](docs/LAUNCH-EXPERIENCE.md) and [validation report](docs/VALIDATION-v0.19.json). No migration needed. Production not approved; staging gates remain open.

## v0.20 — Million Canary Wall Experience

Zoom, fullscreen, free-space highlight, public-art search and server-side budget discovery. No schema migration. See [Wall Experience](docs/WALL-EXPERIENCE.md) and [validation report](docs/VALIDATION-v0.20.json). Local validation only; production not approved.

## v0.21 — Canary Messenger & Community

Website integration with a plain link or a versioned JavaScript launcher, a dedicated top-level MetaMask messaging route, a developer configurator and public wallet galleries. No database migration. See [integration documentation](docs/INTEGRATIONS.md) and [validation report](docs/VALIDATION-v0.21.json). No authenticated iframe, cross-domain SSO or live service approval.

## v0.22 — Canary Connect

Optional manually reviewed partner registry, revocable links, floating SDK v2, WordPress plugin, partner/admin dashboards and a new demo. See [Canary Connect documentation](docs/CANARY-CONNECT.md) and [validation](docs/VALIDATION-v0.22.json). No authenticated iframe, automatic DNS verification, push notifications, billing, or production approval.

## v0.23 — Canary Connect Pro

Wallet conversation threads, recipient-private unread state, in-app unread count polling, and source launchers for React, Vue and Svelte. Run the additive migration before upgrading an existing database. See [Connect Pro](docs/CONNECT-PRO.md) and [validation](docs/VALIDATION-v0.23.json). No real payments, push, white label, billing or production approval.

## v0.24 — Canary Business

Wallet team workspaces, opt-in coordination metadata, scoped roles and revocation. No shared private mailbox or corporate-wallet impersonation. See [Canary Business](docs/CANARY-BUSINESS.md).

## v0.25 — Canary SaaS

Fixed prepaid 30/365-day plans, configurable future prices and site/team limits, shared immutable payment verification, manual renewal, expiry without data loss and verified refund reporting. See [Canary SaaS](docs/CANARY-SAAS.md) for all settings and limitations. Additive migration `0008_saas`. New purchases require `SAAS_CHECKOUT_ENABLED`, `SAAS_LIMITS_ENABLED` and `PAYMENTS_ENABLED`, all off by default. Existing operators/sites are deliberately preserved after expiry; this is not strict paid-access enforcement. The `/plans` page and admin Prepaid plans section are implemented in source; full SvelteKit build and real payments are not verified. The standalone demo is simulated. See [validation](docs/VALIDATION-v0.25.json).

## v0.26 — Canary Secure Business (experimental)

Separate organization mailbox with owner-signed membership epochs, per-message content keys, recipient-specific wraps, revocation and customer replies. Disabled by default and blocked in production. See [SECURE-BUSINESS.md](docs/SECURE-BUSINESS.md) for deployment, trust model and testing limitations. Existing payment flags remain disabled by default.
