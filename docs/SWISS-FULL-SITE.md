# v0.15 — Swiss Canary / full-site interface

The approved yellow (#FFE000), ink (#111111) and warm paper (#FAFAF5) system now extends to the entire SvelteKit site. No additional dependencies, API changes or database migration.

## Navigation

- Main header, footer, keyboard skip link and responsive layout. Native links remain usable without a client-side hamburger menu.
- Public landing (EN/IT), wall and checkout, public artwork details, history, content safety, branded errors.
- AI Studio: loads paid spaces on mount, selects a single paid space automatically, groups composition and queue, shows gallery and actionable empty state.
- Inbox: Messages (inbox/sent/filter/decrypt/delete), New message, Address book, Pending delivery, Security & backup. Composer state survives changing section. A wallet deep link opens the composer directly. Actual byte count and 4096-byte limit displayed; server validations unchanged.
- Admin: Overview, Operations, Finance, Moderation, Wallets & quotas, Storage, Growth, Payments. Subsections retain their existing APIs and admin authentication. Admin subcomponents mount only when opened; unsaved form changes in those subcomponents can be lost when navigating away. Refresh loads original core admin data.
- Reusable components: PageHeading, SectionNav and EmptyState. All buttons use semantic controls and visible focus.

## Demo

Open `demo/index.html` offline. Swiss Canary is default; old themes are collapsed in Design archive. All records, images, payment and message actions are simulations, not connected services. Extra history frames are illustrative. Admin finance, storage and growth metrics derive from the current demo session only. Operations includes a simulated new-reservation pause. The demo is separate from the SvelteKit app.

## Release limitations

No actual deployment or audit. Full SvelteKit compilation, real HTTP tests, application Playwright, provider services, external payments and legal readiness remain release gates. UI currently English-first except localized landing; translations for all screens are not included. No new credit purchase/refund mechanism or offline-sender encryption. Real payments remain disabled by default. No changes to backend or database.
