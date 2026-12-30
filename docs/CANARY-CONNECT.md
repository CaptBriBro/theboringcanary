# Canary Connect v0.22

## Install on a website

Once the official frontend is deployed at `https://theboringcanary.com`, use the versioned public launcher. A direct, unregistered integration remains available, just as in v1:

```html
<div data-canary-connect data-recipient="0x1111111111111111111111111111111111111111" data-placement="floating" data-theme="yellow" data-side="right">
  <a href="https://theboringcanary.com/messenger?to=0x1111111111111111111111111111111111111111" target="_blank" rel="noopener noreferrer">Message us</a>
</div>
<script defer src="https://theboringcanary.com/sdk/v2/canary-connect.js"></script>
```

Replace the sample wallet with the intended recipient. A plain link is the safest option for partners who do not wish to load external JavaScript. The v2 launcher never calls the wallet, stores credentials, performs fetches, or sends postMessage events. It uses a shadow DOM for appearance, not as a security boundary. The script runs with the host page's privileges; partners should review the script, pin an independently verified version/hash (SRI requires suitable CORS headers), or use the plain link. The origin is derived from the script URL; only load it from the official deployment. Strict CSP may block the inline styling; the HTML link still provides the basic integration. Use only one floating launcher on a page. For SPA mounts dispatch `canary:connect:mount` after inserting a new root. v1 remains unchanged.

## Registered sites

1. Sign in with MetaMask on `/developers/connect`, enter an ASCII DNS domain and a label. The authenticated wallet is the immutable recipient. No arbitrary redirect URLs are accepted.
2. Publish the exact TXT record `_canary-connect.<domain>` with value `canary-connect=<challenge>` displayed in the dashboard. The administrator must independently confirm the record through a trusted DNS resolver, compare the exact challenge and record a reason before approving. Do not fetch a user-provided URL from the API server. This version does not automatically resolve DNS.
3. Copy the generated `data-integration` widget or WordPress shortcode. It links to `/messenger?integration=<id>`, which resolves the recipient server-side. Do not combine `data-recipient` and `data-integration`.
4. Disable a pending or active integration in the partner dashboard, or revoke an active one in the admin dashboard. New visits using the registered ID fail closed after revocation. An already opened page, direct recipient link, or previously copied address is not revoked. This is not a messaging blocklist. Use the existing mailbox block feature if necessary.

Domain approval is **manual**, not attestation of the origin of a browser request. Integration IDs are public and can be copied to another site. A host site can always replace its own links or spoof the design; users should check the official domain and independently verify the recipient before signing or sending. The messenger shows the registered domain and recipient but never claims to authenticate the referring site. No DNS revalidation, automatic domain renewal, exclusivity, or paid quotas per partner yet. Current limit: ten registrations per wallet (including closed records); ordinary mailbox quotas remain wallet-based. Registry review fields record the most recent administrative decision, not an immutable audit trail.

## WordPress

Upload `canary-connect-wordpress-v0.22.zip` using Plugins > Add New > Upload Plugin, activate, then Settings > Canary Connect. Enter an approved integration ID, enable site-wide floating link, choose theme and position. Alternatively add a shortcode in a Shortcode block:

```
[canary_connect integration="YOUR_APPROVED_ID" placement="floating" theme="yellow" side="right"]
```

Direct wallet and inbox shortcodes are also supported. The plugin uses locally served CSS and a plain external link, no third-party JS, wallet handling, message storage or WordPress identity federation. Official production origin is hardcoded; the service must be deployed there before use. Uses WordPress Settings API and Shortcode API; PHP lint and isolated helper checks were run, not a live WordPress installation. Plugin is not published to the WordPress directory.

## API and deployment

- `GET/POST /me/integrations`: authenticated wallet registry.
- `POST /me/integrations/{id}/disable`: owner-only.
- `GET /admin/integrations?offset=0`: administrator only, 50 per page.
- `POST /admin/integrations/{id}/review`: administrator only, approve/reject/revoke with reason.
- `GET /public/integrations/{id}`: active-only public recipient/domain/label, no-store. No private challenge or reviewer information returned.
- Alembic `0005_connect` is additive. Run the existing migration procedure before deployment, after coordinated backup. Tested on SQLite.

No new wallet permission, key exchange or iframe is introduced. Existing client-side message encryption remains unchanged; experimental offline encryption retains its distinct trust model. The partner never obtains a session token or message through the launcher. New tab navigation may require another MetaMask signature, and local encryption keys are available only on devices with the key or restored backup. No automatic push/webhooks, white-label plans, subscriptions or embedded authenticated chat are implemented. Keep mainnet payments disabled until release checks pass.

## Local validation

See `VALIDATION-v0.22.json`. Chromium SDK tests simulate the source URL; no real cross-origin navigation. The standalone HTML demo simulates registration and review; no actual site is registered and no real wallet is used. SvelteKit build, full HTTP suite, live WordPress, actual MetaMask, Docker and external service tests remain blocked/not run. See existing staging docs.
