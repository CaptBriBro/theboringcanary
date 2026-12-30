# v0.20 — Million Canary Wall Experience

Swiss Canary remains the design system. The application adds a scrollable 1×/2×/4× canvas, an optional native fullscreen mode, free-space highlighting, public-art search (title or public owner wallet), and a budget finder. A search result links to the public artwork or centers its coordinates on the canvas. A suggested rectangle updates selection only; a fresh server quote and explicit reservation are still required.

## API

`GET /wall/suggestions?budget_units=25000000` takes integer USDC atomic units (six decimals), range 1 through 1,000,000,000,000. It returns `as_of`, `budget_units` and up to four `items` (`x`, `y`, `w`, `h`, `amount`). The results contain the cheapest available square for each of 100, 50, 20 and 10 pixels, ordered largest first, with ties preferring the bottom then left. They are read-only snapshots, not price locks. Paid and active reserved rectangles block candidates. Expired reservations do not. The existing PricingEngine supplies the price, including its occupancy multiplier and minimum. A summed-area table makes rectangle occupancy checks constant time after building the 100×100 grid. The final checkout amount can be slightly higher due to its existing unique reference rounding; network fees are separate. Concurrent purchases and policy changes can invalidate a suggestion. The existing reservation transaction remains authoritative.

`GET /wall` now includes the public `owner` field for each approved, published artwork associated with a paid order. Owners of unpublished artwork or reservations are not added. The same owner is already exposed by the public catalog. Frontend searches the currently loaded map and returns at most 30 matches; it does not search private drafts. No database migration or new external dependency is required.

## UI and testing

- `WallSelection.svelte`: zoom, scroll, fullscreen, highlight, selection and locate.
- `WallDiscovery.svelte`: public search and budget suggestions.
- `lib/wall/explore.ts`: exact budget parsing, search and coordinate mapping.
- `app/wall_explore.py`: read-only suggestions service.
- `demo/index.html`: separate offline Swiss Canary prototype; it has simulated prices, public wallet labels and artwork. Zoom uses SVG viewBox and directional buttons, not the live application's scroll viewport. The demo never sends payments.
- `test_wall_explore.py`, `wall-explore.test.mjs`, and three browser tests cover new behavior. CI and the release validator now include the frontend wall unit suite.

## Limits

No per-artwork rankings or most-recent publication feed: the current analytics aggregates do not measure views per artwork, and existing records do not consistently record publication time. No drag/pinch gesture system; the production implementation uses native scrolling and discrete zoom. Fullscreen depends on browser support. Full application SvelteKit check/build and HTTP/E2E integration are not verified here because dependencies are unavailable. The screenshot is of the standalone demo, not a deployed site. Payments and experimental offline encryption remain disabled by default; no real service was contacted. Launch requires staging, external integration tests, security audit and legal review.
