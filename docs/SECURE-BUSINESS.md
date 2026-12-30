# Canary Secure Business — v0.26

**Experimental, development only. Disabled by default. Not audited.** The new shared mailbox is independent of personal inboxes, tickets and the offline two-authority experiment. It does not import historical personal messages. It is not a full group messaging protocol such as MLS.

## Setup

1. Run the existing database bootstrap/migrations (`python -m app.deploy` from `backend/`). Revision `0009_secure_business` adds three tables. Back up first.
2. In a separate local development instance, set `BUSINESS_MAIL_EXPERIMENTAL=true`. The configuration validator rejects the flag in production. Leave payments disabled.
3. Sign in as the workspace owner and invite operators in Business. Each operator accepts using their own wallet and activates their existing personal encryption identity (a signed X25519 public key, private key kept on the browser). All active members must have registered keys before the owner can publish a roster.
4. Open **Secure shared inbox (experimental)** from the Business workspace. Prepare and review the roster, then sign it with MetaMask. The signed roster binds the workspace ID, owner address, version and public keys. Verify the addresses before signing.
5. Send the workspace link to a customer; it includes the expected owner address. They log in on the official Canary origin, activate their encryption identity and load the signed roster. All active team members can read new messages in that workspace (not only the operator assigned a ticket). Members send replies using their own verified wallet identity.

The partner site may add a simple link (replace both placeholders):

```html
<a href="https://theboringcanary.com/business/mail/WORKSPACE_ID?owner=PUBLIC_OWNER_WALLET"
   target="_blank" rel="noopener noreferrer">Contact our team securely ↗</a>
```

This is a new direct link, not automatic routing from the previous Connect widgets or WordPress plugin. The link presupposes a deployed service. A customer needs the registered personal encryption key for this feature; no deferred/offline delivery for unregistered recipients in organization mail. The endpoint exposes the signed roster to authenticated customers; team wallet addresses and public encryption keys are visible to them. No site partner receives sessions, message content or keys through the link.

## Protocol

A fresh 256-bit random content key is generated in the browser for each message. AES-256-GCM encrypts the plain-text body with a random 96-bit IV, binding workspace, roster version, message ID, peer and author as associated data. For each member of the signed roster and the customer, the sender wraps the content key using TweetNaCl box with a fresh 24-byte nonce, the recipient's signed public key and the sender's private encryption key. The 72-byte wrap consists of nonce + authenticated box. The envelope contains the SHA-256 key commitment, ciphertext, wraps and context. An EIP-191 wallet signature on a domain-separated digest of the canonical ASCII JSON binds the envelope to its author. The owner signs the roster in the same manner with a different context prefix. The server verifies signatures and the exact recipient set but cannot validate whether ciphertext actually decrypts. A malformed message from an authorized malicious sender can be undecryptable. The client verifies the author signature and key commitment before decrypting locally. Each message requires a separate wallet signature. No gas or token transfer is involved.

## Membership changes

Acceptance, removal and departure invalidate the current roster in the same transaction. New sends fail closed until the owner signs a new roster. A revoked wallet's access rows are removed; re-inviting it does not restore its previous server-side access. New messages have new random keys and exclude the revoked wallet. Historical keys are not rotated or re-encrypted. There is no ability to recall previously downloaded ciphertext or plaintext; an authorized member may retain or disclose content. Existing participants can still read historical messages addressed to them. There is no cryptographic forward secrecy or post-compromise security because the underlying personal key pairs are long-lived. A malicious server can withhold data, present stale signed rosters, or serve modified client code; rollback transparency and independent audit are still required. There is no shared company private key or server key escrow. Wallet/address changes and personal key backups retain the existing limitations.

## Limits and safety

Outgoing messages count against existing per-wallet daily/monthly send limits; organization storage is separate (10 MiB per workspace, 1 GiB global, 5,000 message IDs per workspace, including deletion tombstones, and 1,000 roster versions). Plain text only, 4,096 UTF-8 bytes. The owner can delete a message for everyone on the server, leaving a non-content tombstone against replay; downloaded copies are unaffected. There is no automatic expiration yet. Existing membership caps apply. Owner block rules and customer blocks against the owner or actual sender apply. Team access is workspace-wide, not per-ticket. Organization notifications, tenant-specific retention, billing enforcement, device key rotation, iframe and white label remain future work.

## Validation

`pytest -q --ignore=tests/test_api.py` in backend (test fixtures use synthetic ciphertext and a test signature verifier). `npm run test:business-mail` tests canonical encoding and actual WebCrypto AES-GCM. The frontend TweetNaCl wrapping and actual Ethereum signatures require installed npm and Python dependencies and browser integration tests. `pytest -q demo/test_demo.py -k secure_business` tests a standalone UI simulation only. Do not equate any of these with a cryptographic audit.
