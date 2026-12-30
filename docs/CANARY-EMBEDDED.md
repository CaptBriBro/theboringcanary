# Canary Embedded — v0.27

## Scope

SDK v3 adds a floating or inline **public** panel. This is not an authenticated chat iframe. The official messenger or experimental business inbox opens in a separate top-level tab where MetaMask and existing encryption operate as before. No postMessage bridge, shared token, wallet API, session storage or message previews are used in the partner page. No browser extension/provider compatibility is assumed for an iframe. Public branding is not proof of domain ownership or recipient identity.

## Install

After deploying the official origin, paste the following HTML (replace the wallet):

```html
<div data-canary-embedded
     data-recipient="0x1111111111111111111111111111111111111111"
     data-label="Message us" data-theme="yellow"
     data-side="right" data-accent="#ffe000"></div>
<script defer src="https://theboringcanary.com/sdk/v3/canary-embedded.js"></script>
```

For personal inbox omit destination attributes. For an approved registered partner replace `data-recipient` with `data-integration="32-lowercase-hex-id"`; the official messenger resolves the registry at navigation time and rejects inactive links. For experimental shared business inbox use `data-workspace="32-lowercase-hex-id"` and `data-owner="0x..."` together, with no `data-recipient` or `data-integration`. The existing feature flag and owner/roster verification still apply. The customer should independently verify the intended wallet.

Options: `data-placement="inline"` (default floating), `data-side="left"` (default right), `data-theme="dark"`, `data-label` (48 characters), `data-accent` (six-digit hex). Custom branding never removes the Canary identity. It is not a paid entitlement or full white label. Rescan dynamically inserted elements by dispatching `canary:embedded:mount` on document. The SDK derives its destination origin from the script URL; load only the official SDK over HTTPS. Third-party JavaScript executes with host-page privileges; sites that do not wish to load it can use the plain link or isolated iframe instead:

```html
<iframe title="Canary public panel"
  src="https://theboringcanary.com/embed/panel?to=0x1111111111111111111111111111111111111111"
  sandbox="allow-popups allow-popups-to-escape-sandbox"
  referrerpolicy="no-referrer" width="350" height="380"></iframe>
```

For strict host CSP, permit the exact official origin in `frame-src` and, if using the SDK, `script-src`; inline styles may need accommodation or use the iframe without SDK. The panel loads only when opened via SDK. A plain direct link is always available inside the panel shell, even when the frame fails. In browsers blocking popups, use an ordinary direct link. No login is attempted until the user explicitly opens the official messenger and connects MetaMask. No message is sent automatically.

## Security boundary

`GET /embed/panel` is a standalone HTML response (not Svelte layout), with no scripts, forms, storage, backend calls or authenticated information. It sets CSP default-src none, sandbox with only popup permissions, frame-ancestors HTTPS (localhost HTTP for development), no-store and no-referrer. The iframe has the same sandbox restrictions. Public labels and accents are validated/escaped. The only link is constructed from a validated public target and configured official origin, with noopener/noreferrer. The same public panel is returned regardless of login status. A partner could spoof the public interface; users must check the top-level domain before signing or entering messages. Never enter a seed phrase.

Caddy and Svelte hooks retain X-Frame-Options DENY on all other paths; the exact public endpoint alone is exempt. Existing production SvelteKit page CSP remains frame-ancestors none. The endpoint must retain its own restrictive CSP in the deployed response. Do not remove frame restrictions from `/messenger`, `/business/mail`, `/inbox` or other private pages. The API does not expose a partner session. Do not add a credential-bearing postMessage channel without a separate threat model and audit.

## Test and deployment gates

- `cd frontend && npm run test:embedded` (target validation, public HTML, escaping, security headers).
- `python -m pytest -q demo/test_embedded_widget.py` (actual SDK DOM; cross-origin test requires browser navigation to intercepted test origins).
- `python -m pytest -q demo/test_demo.py -k embedded` (offline preview).
- Build SvelteKit and validate both Caddy files in staging. Inspect final HTTP response headers and ensure `/embed/panel` is frameable while private routes are not. Test external HTTPS partner site, popup behavior, mobile MetaMask, login and encrypted send/receive. If browser CSP prevents the panel from rendering, use the direct link; do not loosen private-page protections.

This release does not add an authenticated in-page chat, real push notifications, custom logos, or a token handoff. No new payments or crypto primitives. Secure Business remains experimental and disabled by default. Production payments remain off.
