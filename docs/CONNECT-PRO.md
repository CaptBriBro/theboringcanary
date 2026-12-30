# Canary Connect Pro — v0.23

## Universal mailbox
The existing wallet identity and encrypted message envelopes are unchanged. Both `/inbox` and `/messenger` use `WalletInbox`, now opening Conversations by default (external recipient links still open Compose). The traditional Inbox/Sent, pending delivery, contacts, blocking and backup sections remain available. No plaintext preview is fetched, no read status is exposed to the other party. A recipient's successful local decryption triggers a separate, authenticated read-marker request. The API cannot prove a client actually decrypted a message: a marker means the recipient client marked it read. A failed marker can be retried. Read markers are stored in the database, not encrypted metadata, and are not an end-to-end cryptographic guarantee. Server operators with database access can see them.

## API
All routes use the existing Bearer wallet authentication, private no-store policy and rate limits. No CORS changes, cross-origin tokens or iframe session handoff.

- `GET /mail/conversations?limit=25&offset=0` returns peer, private contact alias, latest message ID, maximum creation timestamp, count and unread count. Maximum 50 rows; offset 0–10,000. Ordered by latest delivered ID; pages may shift as new messages arrive. Refresh to see a new snapshot.
- `GET /mail/conversations/{peer}?limit=25&before=123` returns at most 50 encrypted envelopes and a cursor for older entries. Only the authenticated wallet's visible copies are returned. The `unread` flag is true only for the recipient's own unmarked messages. No sender-side receipt. Deferred messages may have an earlier creation time than their delivery order.
- `GET /mail/notifications` returns unread received-message and distinct sender counts; excludes deleted messages and pending undelivered messages. No contents or peer list. Counts poll every 30 seconds only while the conversation panel is mounted, the document is visible and the panel is not busy. A manual refresh fetches current threads; no background/push notifications.
- `POST /mail/read/{message_id}` is idempotent and only available for the non-deleted incoming copy. Sender and unrelated wallets receive 404. The shared write lock coordinates with deletion. Foreign key cascade removes markers on physical deletion. A recipient's deleted copy stops counting immediately; the marker remains until physical deletion if the sender retains their copy.

Existing messages start unread (there is no historical read state to import). Legacy list APIs remain compatible; the previous unbounded message list is still available in the classic Inbox/Sent view, while the new conversation view paginates. Queries aggregate over the wallet's visible metadata; load testing and additional indexes may be necessary at scale. There is no email, push, typing indicator, online presence, sender read receipt, or per-partner inbox. Pending notices remain separate.

## Migration
Back up DB and media, stop old application workers, run `cd backend && python -m app.deploy` before starting the updated code. Migration `0006_message_reads` adds one table, no message rewrite. Existing unversioned schemas exactly matching v0.22 can be adopted by the deployment helper. SQLite and PostgreSQL are supported by the schema; only SQLite was exercised here. Existing development databases also require this migration: `create_all()` is not a migration strategy. Rollback by restoring the coordinated backup, not by dropping tables.

## Framework launchers
Copy `integrations/frameworks/canary-link.mjs`, `canary-link.css` and one of `CanaryLink.jsx`, `CanaryLink.vue`, or `CanaryLink.svelte` into an existing React, Vue 3 or Svelte project. Pass either `recipient` (nonzero EVM public address), `integration` (approved public 32-hex ID), or neither (personal inbox). The helper generates a fixed HTTPS link to the future official domain; for a different trusted deployment change the constant in your own source. Do not accept an origin from an untrusted URL. All wrappers open a new tab with `noopener noreferrer`. They do not call the wallet or receive messages, and the website must not collect the seed phrase or session token. The original SDK v1/v2 and WordPress plugin are unchanged. These are copyable source examples, not published npm packages. Only the URL helper is unit-tested; framework compilation and real cross-domain MetaMask login remain unverified.

React: `<CanaryLink recipient="0x1111111111111111111111111111111111111111" />` (named import).
Vue: `<CanaryLink :recipient="wallet" />` (default component import).
Svelte: `<CanaryLink recipient={wallet} />` (default component import).

## Demo and validation
`demo/index.html` is standalone, uses synthetic received messages and memory-only simulated plaintext, and is not a real encryption client. Do not enter private data. It demonstrates incoming messages, manual simulated decrypt, reply and reset. Actual backend tests cover visibility, private aliases, marker idempotence, deletion, pagination and additive migration. Existing browser E2E scenario now checks the actual decrypted read workflow but was not executed: SvelteKit and wallet dependencies are absent. See `VALIDATION-v0.23.json` for actual results.

## Out of scope
Team/operator delegation, white label, paid subscriptions, integration statistics, automatic DNS verification, push and authenticated iframe remain future work. No real payment enabled, no deployed service, no production security approval. Experimental offline encryption remains disabled by default and is not pure E2EE.
