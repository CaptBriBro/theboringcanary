# Operations Center (v0.10)

## Upgrade and startup

1. Stop application and worker traffic; take coordinated database/media backups and test restoration.
2. Replace both backend and frontend together (generation response contract changed). For Compose, rebuild and run the migration service before the new application/worker. `python -m app.deploy` applies revision `0002_operations` and seeds the new singleton policy; existing SQLite databases at the baseline are supported. PostgreSQL migration must be tested in staging.
3. In local development use `uvicorn app.main:app` and, in a **second** process from the backend directory with the same `.env`, `python -m app.worker`. Start the HTTP server first so the local schema is seeded. Compose starts the worker automatically. Keep `PAYMENTS_ENABLED=false` outside deliberately configured testnet staging.
4. Open `/admin` as the configured administrator wallet and choose **Load operations**. The readiness check tests the database and rate limiter, while configuration labels for AI, RPC and storage are not live probes. Worker heartbeat age is a liveness hint, not a proof of successful external calls.

## Emergency controls

`maintenance` is a pause of new activity, not a global website shutdown. In maintenance, new wallet registrations, generation submission/claim, new checkout reservation, sending and deferred release are paused. Existing users can log in, read, delete, cancel queued jobs and access admin. Previously created reservations and payment verification are not invalidated. Operators must communicate the pause to users; already transmitted transactions cannot be reversed. AI calls already claimed may finish. The checkout flag cannot activate blockchain integration unless environment configuration also allows payments. The existing environment payment kill switch disables verification as well as checkout, so retain it only when no live reconciliation is required.

Policy updates are revision-checked to prevent overwriting concurrent edits. Administrative policy mutations and AI credit adjustments are recorded in SQL, not in an immutable audit log. Controls are enforced inside the existing database write lock, not only in the UI.

## Durable AI queue

`POST /studio/orders/{id}/generate` now takes a unique client `request_key` and returns HTTP 202 with a **job ID**, not an artwork ID. Read `/studio/jobs/{id}` or `/studio/jobs?order_id=...`. `artwork_id` is present on successful completion. `POST /studio/jobs/{id}/cancel` works only before the worker claims the job. The frontend polls while jobs are active and preserves a retry key in session storage when a request fails; it does not persist the raw prompt in browser retry storage. The existing synchronous service is retained for legacy unit tests but is no longer an HTTP route.

Jobs reserve one credit exactly once, with owner/order/geometry validation, bounded active queue (5 per wallet/1000 total), daily submission and execution limits and an estimated monetary budget. Both the queued work and today's started attempts count toward the estimated commitment. The policy defaults to USD 10/day and USD 0.10/attempt, in integer micro-dollars. These are configurable **planning estimates**, not actual API billing, and do not guarantee that OpenAI invoices will remain below the limit. Set the estimate conservatively for the configured model and use separate provider limits/alerts. Changing the estimate does not change existing jobs' reserved amount. A changed model leaves old jobs queued until the model is restored or the jobs are cancelled.

The worker persists `running` before making a provider request, and never automatically retries an ambiguous generation. A timeout, provider/storage error or stale running job (30 min) becomes `uncertain`. No exact-once guarantee is possible across an external provider and the SQL transaction; this conservative approach avoids a second automatic attempt. A process killed between claiming and starting the provider request also becomes uncertain. Admin can return one credit after review; no automatic refund for unknown provider outcomes. Cancellation before claim returns the credit. Retried cancellation/refund is idempotent. Terminal jobs clear the original prompt, but retain title/caption and bookkeeping; backups retain old data according to their lifecycle. No actual provider cost reconciliation yet. Old v0.9 `generation_jobs` without a `generation_requests` row are not retried or automatically credited; review manually.

## Payment monitoring

The checkout registers the wallet-submitted transaction hash on the authenticated order (`POST /wall/orders/{id}/watch`). A worker verifies registered hashes using the existing immutable payment terms and receipt/finality checks. No funds are transferred by the server, no treasury key is stored, and no blockchain payment is accepted solely on the basis of a submitted hash. Manual verification remains available. One hash per order is registered; if the user replaces a transaction, use manual verification or support. A hash can be recovered from server order data on a different device. Monitoring retries at least 120 seconds apart, up to 120 attempts or approximately 24 hours, then marks for manual review. A failed RPC cannot be distinguished reliably from an invalid payment in this queue, so no automatic refund is attempted. There is no chain-wide scanner or discovery of payments whose hash was never registered. Administrators must reconcile those using the transaction hash. The current worker loops are intended for one worker container and are not an HA job system.

## Acceptance gates

- Run all Python tests including `tests/test_api.py`, PostgreSQL and Redis integration, Alembic upgrade and `alembic check`.
- Build SvelteKit, run `npm run check`, `npm run test:mail`, `npm run test:growth`, and `npm run test:e2e`. The fixture now exercises the asynchronous queue with a test-only image provider; no payment or OpenAI charge is made in that test.
- Verify real MetaMask and Base Sepolia, AI billing, S3/MinIO permissions and backup/restore on staging.
- Check that existing admin can still sign in while maintenance is enabled, that user A cannot read user B's jobs, that queued work resumes on worker restart, and that interrupted jobs are not automatically regenerated.
- Check notification and escalation procedures for uncertain AI jobs, failed workers, and manual payment reconciliation. External alerts, RPC-wide reconciliation, actual provider-cost measurement and decentralized offline-recipient encryption are not implemented.

No production deployment has been performed. Existing offline HTML demo is still the v0.9 demonstration, not a live preview of this operational module.
