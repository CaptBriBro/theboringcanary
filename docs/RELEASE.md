# v0.12 — Release candidate preparation (not approved for production)

## Changes
- Authenticated reports: one report per wallet/artwork, ten per UTC day; private admin queue, no automatic takedown by vote count.
- Admin removal is atomic with report resolution and audit log; paid pixels, credits and financial evidence are preserved. Removed artwork remains accessible to its owner privately, not to the public. A new approved draft can replace it within the purchased rectangle.
- Public media, artwork pages, wall/history SSR and sitemap use no-store; existing external caches, downloads and in-flight requests cannot be recalled. Purge any pre-existing CDN caches before deployment and test removal end-to-end.
- Admin reconciliation journal appends operational notes; it cannot mark a payment refunded or change accounting. Use an externally verified, documented refund procedure before launch.
- Additive Alembic revision 0003_moderation. Back up the database and storage first. Exact unstamped historical schemas can be adopted; unknown schemas still fail closed.
- Startup guard: PAYMENTS_ENABLED=false by default. Base Sepolia (84532) is the default deployment test chain; any other payment network requires PAYMENT_LIVE_APPROVED=true as a separate explicit opt-in. The guard does not independently certify a deployment or token contract.

## Required go/no-go gates
1. Run all Python HTTP tests, frontend typecheck/build, Playwright and PostgreSQL/Redis integration on isolated staging. See STAGING.md; do not use fixture keys outside loopback tests.
2. Test MetaMask signature, logout/account switch, encryption and backup restoration in actual browsers. Commission independent security and cryptographic review. Unknown recipients still require sender to return; do not advertise offline-independent delivery.
3. Test Base Sepolia USDC transfer, finality, collisions, late payments, wrong token, worker restart and refund runbook. No mainnet funds. Configure the token and RPC from independently verified issuer/network sources.
4. Test AI queue and actual cost reconciliation, storage quotas, S3/MinIO permissions, CDN removal, backup restoration. No unapproved public content. Add moderation escalation and a contact route accessible without a wallet before launch.
5. Complete and review the legal drafts, verified business identity, publication term, refund policy, privacy contact, data retention and applicable tax/compliance requirements. Add them to the website only when approved. A public content-safety explainer is included; it is not legal terms.
6. Run accessibility/mobile checks, SEO crawl, real social sharing and load tests. Audit dependencies and pin reproducible builds. Do not enable payments merely because local tests pass.

Not included: standalone paid AI credit purchases, verified refund settlement, provider cost invoices, autonomous offline-recipient encryption, real testnet transactions, independent audit. These remain launch decisions/blockers, not completed features.
