# v0.19 — Launch Experience

Swiss Canary remains the common visual system. No new runtime dependency or database migration.

## User journey

- `/start?lang=en` and `/start?lang=it`: optional four-step tour with keyboard-accessible buttons and progress, accessible from landing and navigation. No wallet needed and no signature/payment occurs here. The selected step lives in memory; no persistent tracking.
- `/help?lang=en` and `/help?lang=it`: seven FAQs, including fees, payment recovery, moderation, messaging and backups. These are guidance, not a live help desk. No support address is invented; configure a public contact and reporting alternative before launch. The operational pages remain English. Guide/help use `noindex,follow` until public editorial and support approval.
- `/activity`: authenticated wallet summary with an explicit refresh button and links back to relevant workspaces. No unread flag, push notifications, polling, external messages or event history. It shows current counters, not a guaranteed actionable workflow. `GET /me/activity` derives the wallet exclusively from the existing authenticated session and returns aggregate numeric data. No ciphertext returned, no arbitrary wallet parameter, no storage of new data. The existing no-store middleware covers `/me`. Private page is excluded from indexing. Verified refunds are excluded from open payment review. Payment watch counter reflects `pending` watches only; follow up in Wall or Studio for other statuses. Counts can change during separate SQL queries; this is not an accounting snapshot. Active reservation count covers wall reservations only. Artwork review counts are for Studio placements, not legacy artwork records. Deferred ready count means a recipient key exists, not guaranteed deliverability. Inherited SQL metadata visibility and encryption trust assumptions still apply.
- Connect: clearer declined-signature error with a help link. Wall: additional fee notice and explicit warning that signing in remounts the selection. No changes to payment or auth protocol.

## Demo

Open `demo/index.html` locally. Start, Help and Activity are simulations, not the built SvelteKit frontend. The tour and activity are in memory. Activity reports example outgoing messages and simulated purchases; real UI uses authenticated backend counters. No external API or crypto action is executed. Demo remains English.

## Validation

Run `python tools/validate_release.py --output /tmp/validation.json` in a clean checkout. For dependency-free UI logic: `cd frontend && npm run test:experience`; for targeted demo flow: `python -m pytest -q demo/test_demo.py -k launch` from repository root. Full integration and build still required. See the current release report for observed results. Staging installation is unchanged (`docs/STAGING-QUICKSTART.md`).

Do not enable payments, the credit shop or experimental offline messaging until the appropriate validation and approval gates are met. No production deployment is performed by this release.
