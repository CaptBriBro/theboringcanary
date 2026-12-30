# v0.16 — Credit shop and verified refund registry

The shop is **disabled by default** (`CREDIT_SHOP_ENABLED=false`, `PAYMENTS_ENABLED=false`).
The catalog uses proposed launch prices, not a financial forecast: Starter 10 credits / 4.99 USDC; Creator 30 / 12.99; Studio 100 / 39.99. Packages are defined in `app/commerce/service.py`. Credits do not buy a wall space. A paid space is still required to generate images. The AI budget, generation limits, and draft limits continue to apply. Existing package reservations retain their original price and quantity.

## Payment

1. Apply migration `0004_commerce` using the existing database bootstrap. Back up before migration. No existing receipt is changed.
2. In an isolated Base Sepolia staging deployment, configure a valid test token, treasury and RPC. Enable `PAYMENTS_ENABLED` and `CREDIT_SHOP_ENABLED` only for testing. Keep live approval false. Never use a real token or mainnet for testing.
3. Connect the wallet, select a package in Studio, and send the exact displayed amount using MetaMask. The shared `payment_intents` table gives each payer/chain/token/treasury a never-reused amount across wall and credit purchases. Rounding and the micro-reference may increase a listed price by less than 0.02 USDC. No native gas reimbursement.
4. Submit the transaction hash; the existing worker retries registered hashes. Manual verification remains possible. Credits are granted atomically once after matching calldata, transfer event, confirmations and finality. A late payment enters review without credits. Expired reservations with an on-time verified payment may still settle. No private keys are requested or stored.
5. Keep the transaction hash if registration or the browser fails; do not send twice. Cross-device duplicate wallet transfers remain possible; there is no on-chain order contract or automatic discovery of unsubmitted payments. The request idempotency key is kept for retries in the mounted UI, and history is bounded to 100 purchases.

## Refunds

Only previously verified, **unallocated** review payments can be recorded as refunded. The administrator manually performs a direct full ERC-20 transfer outside the application from the original treasury to the original payer on the original chain and token, for the exact amount received. Check that the refund was not already sent before initiating one. Then supply its transaction hash in Admin > Payments. The verifier checks reversed sender/receiver, exact amount, canonical block, later block, confirmations and mandatory finality. One refund per original receipt; globally reused transaction hashes are rejected. No automatic transfer or refund, no partial refunds, no refund of allocated credits or pixels. The operator must retain external transaction evidence and reconcile accidental duplicate transfers manually. RPC configuration must still point to the original chain; if historical chain differs, verification is unavailable until an appropriate configuration is provided.

The original incoming record and review status remain immutable; refund evidence is displayed separately. The existing wall receipt report remains gross; a second CSV and report under Finance includes credit receipts and verified refund outflows (both wall and credits), grouped by chain, token, treasury and UTC dates. A refund may occur in a later period. These are operational records, not statutory accounts or tax advice.

## Verification

The local regression uses fake verifier adapters and synthetic transaction receipts; it cannot establish real testnet payment success. The HTML demo is an isolated simulation with no financial or cryptographic operations. Full SvelteKit build and real services must be validated in staging. No public launch approval is implied.
