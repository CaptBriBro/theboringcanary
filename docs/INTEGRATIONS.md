# Canary Messenger — website integration v1 (v0.21)

## Quick start

After deploying the SvelteKit frontend on your own canonical HTTPS origin, open `/developers`. The configurator generates HTML or a versioned JavaScript launcher. In the examples below replace `https://theboringcanary.com` with the actual deployed origin and replace the illustrative wallet with a verified public recipient address. The example domain is not a claim that a service is currently live.

### Option 1: a plain link (recommended, no remote JavaScript)

```html
<a href="https://theboringcanary.com/messenger?to=0x1111111111111111111111111111111111111111"
   target="_blank" rel="noopener noreferrer">Message us via Canary</a>
```

Remove `?to=...` for the general inbox. The recipient is editable by the user after login; no content is sent automatically. Do not include private message text, wallet tokens or credentials in URLs. A public wallet in a URL may appear in browser history and server logs.

### Option 2: the hosted launcher

```html
<div data-canary-messenger data-recipient="0x1111111111111111111111111111111111111111">
  <a href="https://theboringcanary.com/messenger?to=0x1111111111111111111111111111111111111111"
     target="_blank" rel="noopener noreferrer">Message us</a>
</div>
<script defer src="https://theboringcanary.com/sdk/v1/canary-messenger.js"></script>
```

Omit `data-recipient` for a general inbox launcher. It renders a Swiss Canary button using a shadow DOM, with an ordinary link fallback if JavaScript is unavailable. Invalid or zero recipients are rejected by the launcher and by the messenger route. Load the script from the deployed Canary origin, not a third-party mirror: the destination is derived from the script origin, not from data supplied by the partner. HTTPS is required except loopback HTTP for development. The widget can be used in a WordPress Custom HTML block, a static website or an application that allows custom scripts. WordPress policies and CSP may block remote scripts or inline styles; the plain HTML link remains the simplest option. For SPAs, insert a fresh element and dispatch `document.dispatchEvent(new Event('canary:mount'))` after rendering it. Do not reuse a mounted element for a different recipient.

No remote script is necessary if you choose the link. If you choose the SDK, review and trust the delivered JavaScript, as with any external script. The SDK does not call `window.ethereum`, fetch APIs, create sessions, read storage, install trackers, use `postMessage`, or transmit user information. The ordinary script request itself may generate standard hosting logs and receive a referrer under the partner's referrer policy; choose the plain link if that is undesirable. The script runs with the host page's privileges, and shadow DOM is style isolation, **not** a security boundary.

## Login and privacy

The launcher opens `/messenger` as a top-level page on Canary's domain, with `noopener noreferrer`. The actual messenger uses the existing `WalletInbox`, wallet authentication, key directory, quotas, blocklists and encryption services; there is no partner API for private data. The wallet session is held in the existing in-memory store, so a new tab may require a new MetaMask signature. Local messaging keys remain scoped to the Canary origin and persisted via the existing IndexedDB mechanism. New tabs on the same origin can reuse those keys, not automatically reuse bearer sessions. No seed phrase or private wallet key is requested. Authentication uses the existing injected EIP-1193 provider intended for MetaMask; mobile browsers without an injected provider need an appropriate wallet browser. MetaMask mobile/deep-link SDK integration is not included in this release.

`/messenger` has no-store, noindex, no-referrer, X-Frame-Options DENY, and a COOP same-origin header. Existing production CSP `frame-ancestors 'none'` is retained. The host cannot receive message data, login tokens, private keys or wallet signatures through this integration. The host can still misrepresent its own button/address; the recipient is displayed in full and the user must verify it independently. Do not advertise this as a full embedded chat iframe or federated login. No cross-domain SSO, automatic login, authenticated iframe, delivery webhooks, API send, domain allowlists, read receipts or partner analytics are provided. Existing encryption caveats remain: unregistered recipients require deferred delivery or the disabled experimental two-authority mode; the latter is not pure E2EE.

## Community gallery

`/community` lists existing paid/approved public artworks, 24 per page. `/community?wallet=0x…` filters by public artwork owner and links to the messenger. No user account existence, private data or registration status is returned by the public gallery. This is a gallery of already-public content, not a new opt-in public profile system. Recent publications, favorites, personal collections and rankings remain to be built. No database migration is needed.

## Validation and release

- Unit tests for address normalization and gallery privacy; Chromium DOM tests execute the actual SDK with a simulated source URL, inspect the generated link and check absence of wallet calls and fetches.
- Browser sandbox blocks HTTP navigation, even with intercepted origins. Actual cross-origin navigation, MetaMask login and the SvelteKit build are not validated locally. A new Playwright application test is included for CI/staging.
- `examples/partner-site.html` shows how a partner can integrate the real widget after deployment. `demo/index.html` is offline and uses simulated messaging, not the live SDK or real encryption.
- Deploy, run `npm run check`, `npm run build`, the backend suite and application Playwright suite; then test a partner origin with the browser extension, verify the expected origin/address, send and decrypt a test message between two test wallets and validate headers. Never enable production payments as part of these tests.
