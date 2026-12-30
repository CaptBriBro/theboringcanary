# v0.13 — Design Lab and launch validation

This version keeps the production SvelteKit theme and FastAPI business logic unchanged while the owner chooses a visual direction. The offline HTML prototype is deliberately isolated from all production services. No user accounts, real funds, encryption, or AI provider calls are involved. The mock artwork is original procedural SVG, not an AI generation.

## Directions

- **A — Paper & Ink**: warm ivory, serif display typography, ink black, canary yellow; art-first and approachable.
- **B — Canary After Dark**: charcoal, strong sans-serif type, yellow accent; technology-first and dramatic.
- **C — Pixel Club**: retro blue, monospace display typography, sharp edges and offset shadows; canvas-first.

Open `demo/index.html` locally. The theme selector switches all five screens without resetting the simulated purchase, message list or credits. Choose a free rectangle by clicking the wall or entering coordinates; quick size buttons set both dimensions. Start with a 10×10 rectangle. The vertical scale describes the position multiplier, not the combined price including occupancy. Checkout displays the full simulated quote and locks the selection while reserved. The demo supports one simulated order per session.

After design approval, port the chosen tokens into `frontend/src/style.css`, extract a shared brand/header and wall shell, implement localized copy through the existing i18n system, and validate actual Svelte pages. Keep the admin-only controls behind existing backend authorization; demo admin is intentionally open. The design lab is not a production route.

## Local validation

From a clean source checkout with test dependencies installed:

```sh
python tools/validate_release.py --output validation.json
```

This executes the local selected backend regression, HTTP tests if their dependencies exist, frontend unit tests, SvelteKit check/build if dependencies are installed, and isolated browser demo tests. It uses a temporary SQLite database, disables real payments and clears inherited application credentials. It rejects local dotenv configuration files. It does not install dependencies, deploy anything, call OpenAI or submit transactions. It is not a security sandbox for arbitrary third-party code. Exit 1 indicates a failure; exit 2 indicates outstanding gates. Human approval and full staging validation remain separate.

Current run: 123 backend passed (2 skipped), 10 frontend unit tests passed, 10 offline Chromium tests passed. Four new tests cover mobile navigation in three themes and canvas selection, presets and quote persistence. Missing eth_account/web3 and npm dependencies prevented the HTTP suite and real frontend check/build. All external service gates remain unverified. `validation-local.json` records the run. No production approval is asserted.

Not included in this iteration: paid AI-credit packages, on-chain refund verification, permanent-offline recipient encryption, production theme migration, independent audit, or public launch. No change to payment guard flags.
