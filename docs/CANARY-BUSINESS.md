# Canary Business — v0.24

## Scope and trust boundary

This release implements wallet-authenticated team coordination, **not a shared encrypted mailbox**. The personal inbox, signed public encryption keys and encrypted message envelopes retain their original ownership. Team endpoints return only workspace/member metadata and explicitly shared peer wallet addresses, status and assignment. They never return message bodies, ciphertext, keys, or login tokens. Operators contact the peer from their own wallet, in a separate conversation. The customer does not automatically receive the reply as the company wallet. No automatic import, routing, or impersonation is provided. A peer address is public on-chain but its association with a conversation can be sensitive; share only when authorized. Revocation prevents future access but cannot erase information already seen or copied.

## Use

1. Sign in with MetaMask on the official Canary domain and open `/business`.
2. Create a workspace; invite a wallet as manager or operator. The invitee signs in separately and accepts in Business.
3. As owner, enter an existing visible personal conversation's peer address and explicitly confirm authorization to share that address with the team.
4. Owner or manager assigns the resulting ticket to an active member. Operators see only their own assignments and can close them. Managers/owners may reopen or reassign open tickets.
5. Use “Message as my wallet” to open the existing personal inbox composer. Owner may stop sharing; personal mail is unchanged. Owner may revoke members; members may leave. Either action unassigns their tickets.

| Permission | Owner | Manager | Operator |
|---|---|---|---|
| Invite/revoke | yes | no | no |
| See member roster | yes | yes | no |
| Share/stop sharing peer | yes | no | no |
| See all tickets | yes | yes | no |
| Assign/reopen | yes | yes | no |
| Close visible ticket | yes | yes | assigned only |
| Read another person's private inbox | no | no | no |

Limits: one workspace per owner, 20 active/invited teammates excluding owner, 100 distinct invitation records per workspace, 50 active/invited memberships per wallet, 500 tickets per workspace. Limits are service constants, not paid plans. Revoked members can be reinvited and must accept again. All writes use the existing shared database lock. No workspace deletion or ownership transfer UI is provided. No new public integration or billing endpoints. Do not treat this as a helpdesk with shared message history.

## API

All routes under `/me/business` use the existing authenticated wallet and server-side authorization. GET/POST root list/create, GET/POST `/{id}/members`, DELETE `/{id}/members/{wallet}`, POST `/{id}/respond` and `/{id}/leave`, GET/POST `/{id}/tickets`, PATCH `/{id}/tickets/{tid}/assign` and `/status`, DELETE `/{id}/tickets/{tid}`. Sharing requires `confirm_share: true` at the HTTP boundary. Use `0007_business` Alembic migration (backup first); no destructive downgrade. The private page is noindex and excluded from robots. The app already applies no-store to authenticated API responses.

## Validation and next steps

Local SQLite service tests cover membership consent, role checks, assignment and revocation, cross-workspace isolation, mailbox separation, limits and migration. Two selected standalone demo tests cover role switching/assignment/revocation and consent/mobile. The demo is a simulation, not authentication or encryption. SvelteKit build, HTTP integration, PostgreSQL, MetaMask and live services remain unverified. No payments enabled. Future true shared encrypted company mailbox requires a separately defined organization identity, per-device membership keys, authenticated encryption and key rotation/revocation threat model; do not copy private wallet keys to employees. No white-label, subscriptions or per-site analytics in this release.
