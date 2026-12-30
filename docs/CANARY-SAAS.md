# Canary SaaS — v0.25

## Scope and trust boundary

Prepaid, fixed 30-day or 365-day terms for the registered partner-site and business-team quotas. These are **not** recurring debits, token approvals, invoices, a payment processor or a shared encrypted business inbox. A wallet must explicitly authorize each USDC transfer. No custody, treasury signing key or additional permissions are introduced. A plain wallet launcher continues to work independently of registered partner sites. Limits apply to the owner's registered sites and workspace, not a customer's private mailbox.

| Plan | 30 days (USDC) | 365 days (USDC) | Registered sites | Seats incl. owner |
|---|---:|---:|---:|---:|
| Free | 0 | 0 | 1 | 1 |
| Creator | 9.99 | 99.90 | 3 | 1 |
| Business | 29.99 | 299.90 | 10 | 5 |
| Pro | 79.99 | 799.90 | 30 | 20 |

Provisional defaults. The administrator can change prices, site/seat limits and availability for future paid quotes. Amounts are integer micro-USDC. Existing quotes and paid periods are unaffected. The exact transfer amount may be rounded up to cents and include a unique reference suffix of less than 0.01 USDC. Network fees are separate. A 365-day term is a fixed duration, not a calendar-year term.

## Deployment

Back up database and storage, apply `python -m app.deploy` from the backend directory; migration `0008_saas` is additive. If upgrading a previously initialized staging directory, add the two new flags to its backend.env (both false). Never regenerate or replace existing database credentials merely to add these flags.

```env
SAAS_CHECKOUT_ENABLED=false
SAAS_LIMITS_ENABLED=false
PAYMENTS_ENABLED=false
```

All three must be true before a new paid SaaS quote is possible. The existing operational checkout/maintenance switches and finalized-payment requirements still apply. Staging permits Base Sepolia only; do not activate mainnet before successful staging, legal review and independent audit. Setting only `SAAS_LIMITS_ENABLED=true` turns on the free-tier limits for new registrations/invitations even with checkout disabled; evaluate existing accounts first. Both false preserve the previous platform quotas (10 historical partner entries and 20 collaborators). Neither switch deletes existing resources. An approved site remains approved after expiry, and an active operator retains access until revoked. New pending/active domains and invitations are quota-controlled, with hard history bounds of 100 domains / 100 membership rows. An expired invitation cannot be accepted if the current active seat count would exceed the new plan. This conservative policy is **not hard subscription enforcement for already-created resources**; a plan can be allowed to lapse without losing existing access. Decide on a stricter, non-destructive commercial entitlement policy before launch.

## Payments and entitlement periods

- `/saas/catalog` (public); `/saas/purchases` GET/POST (authenticated); `/saas/purchases/{id}/watch` and `/confirm` POST (owner only). Shared immutable `PaymentIntent`, `PaymentEvidence`, `VerifiedRefund`, `PaymentWatch` records prevent a single receipt from being used twice across pixel, AI-credit and plan products. The server verifies the exact amount, payer, token, treasury, network, confirmations and finality through the existing PaymentVerifier.
- Quote is idempotent by `(owner, request_key)` and stores plan, duration and quota snapshot. One active SaaS reservation per wallet. Same-plan renewal appends a non-overlapping period to the end of the last paid term; new access begins at settlement (or future prepaid start). The active quota is the snapshot for the current period, not the next one. Different plans are only purchasable after all already-paid periods expire. No prorated upgrades, scheduled downgrades or recurring debits. A prepaid horizon check prevents more renewal requests if already more than 365 days ahead; one accepted annual renewal can extend the horizon further.
- Late payment, or conflicting out-of-order settlement, goes to review without allocation. Admin can record a previously executed full refund using the existing `/admin/commerce/refunds/{id}`; no transfer is performed by the platform. Allocated subscriptions are not eligible for this refund registry. Do not send a second payment when confirmation is uncertain.
- `/admin/saas` returns the catalog, active-term counts and the latest 200 verified receipts; `PATCH /admin/saas/plans/{id}` edits future terms and logs the action. Financial reports and CSV at `/admin/commerce/finance` include SaaS receipts, review receipts and verified refunds separately by chain, token, treasury. These are gross cash receipts and active-term counts, not recognized revenue, MRR, invoices or tax reports.

## Frontend

`/plans` in Swiss Canary, public catalog with login required for purchase; administrator section Prepaid plans. The demo under `demo/index.html` is completely simulated; click Plans, select a term, simulate payment or expiry. It makes no wallet/RPC/AI calls. No white-label feature or new shared inbox cryptography in this release. Existing SDKs and WordPress plugin unchanged.

## Validation and release blockers

Local SQLite regression and migration, synthetic receipt settlement, isolated Node tests and two Chromium demo tests. SvelteKit check failed because `svelte-kit` is not installed. HTTP integration, Docker, PostgreSQL, Redis, live MetaMask, actual Base Sepolia transactions, and production security audit remain unverified. Do not treat this as production ready. See `VALIDATION-v0.25.json` for exact current-run results. Next priority is full staging validation and a secure organization mailbox design; no need to add more commercial features until the payment and auth integration are proven.
