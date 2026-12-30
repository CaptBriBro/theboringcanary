# v0.11 — Business Intelligence

The new section on `/admin` loads operational finance reports from SQLAlchemy. No schema migration or external service is required for this module. Upgrade frontend and backend together: the previous mixed-network revenue fields have been removed from `/admin/overview` to avoid treating nominal testnet transfers as commercial income.

## API

- `GET /admin/finance?start=2026-01-01&end=2026-01-31`
- `GET /admin/finance/receipts.csv?start=2026-01-01&end=2026-01-31`

Both endpoints require the configured administrator's authenticated session. Responses are private and non-cacheable. Dates are inclusive UTC calendar dates, defaulting to the last 30 days including today. Maximum range: 366 days, 20,000 matching receipts, 100 payment groups per JSON report. Select a shorter period if limits are exceeded. The CSV includes all matching receipts within the receipt cap. Monetary amounts in JSON are integer atomic units encoded as strings (six decimals), formatted with BigInt on the frontend. The export escapes spreadsheet formula prefixes on text fields. Protect the file: it contains wallet addresses and transaction identifiers.

## Metric definitions

- Receipts: join existing Order, PaymentIntent and PaymentEvidence, requiring matching order amount, owner and transaction hash and consistent settlement outcome. Use the block timestamp, not the timestamp at which verification was recorded. No live blockchain re-verification is performed.
- Groups: chain ID, token contract and treasury; testnet and mainnet are never summed. The label USDC assumes the configured contract is the intended six-decimal USDC token. Verify deployment settings. Do not book testnet activity as revenue.
- Allocated receipts: orders currently marked paid with an allocated evidence outcome. Payments in review are displayed separately. Neither is net accounting revenue. Refunds performed outside the app, taxes, chargebacks, fees and direct transfers not registered by the app are not reconciled here.
- Legacy missing-evidence counter: all-time paid/review orders missing terms or evidence; inconsistent rows are also excluded from totals but not counted by this particular counter.
- Vertical zone: whole order attributed to its midpoint, grouped into five 200-pixel horizontal bands; not historical price allocation per pixel.
- Referral: a receipt is attributed only if the wallet's referral record was created no later than its block timestamp. This is attribution, not proof of causation or conversion rate. Growth events are aggregate counts, not unique visitors, and may be absent when analytics is disabled or historical data expired.
- AI cost: sum of stored per-request estimates for jobs that started during the selected period, including uncertain jobs. Queued commitments are separate current values. Provider invoice costs remain unknown. Legacy jobs without GenerationRequest are counted separately for the period. Order-level estimates in the report and export are lifetime values, not limited to receipt dates; recent order table shows the latest 50 matching receipts overall and filters those by group. The optional scenario computes received units at a manually supplied hypothetical USD/USDC rate minus recorded AI estimates only; this is not profit or complete contribution margin. Credit balance is current across all wallets. There is no separate AI-credit sale or credit grant ledger yet.
- Forecast: raw price of every unsold pixel at current base price, vertical gradient and current occupancy multiplier, excluding minimum order, payment reference rounding and future multiplier increases. Reserved but unsold pixels remain included. Paid rectangles are validated for bounds and overlaps. This is a snapshot of unsold inventory at present prices, not a forecast of demand or realized sales.
- Reports reflect database state at read time. Multiple SQL queries may see different concurrent updates; the module is operational reporting, not a closed-period accounting ledger.

## Verification

Local commands:

```sh
cd backend
python -m pytest -q --ignore=tests/test_api.py
cd ../frontend
npm run test:mail && npm run test:growth && npm run test:finance
cd ..
python -m pytest -q demo/test_demo.py
```

Full HTTP auth tests include a new finance authorization/cache test in `tests/test_api.py`; run them when all backend requirements are installed. Run `npm run check && npm run build` in the frontend and the Playwright suite in staging. Local tests do not validate PostgreSQL, Redis, live blockchain, live AI billing or the SvelteKit build. Existing offline demo is unchanged. Real payments must remain disabled until live staging and independent security testing.
