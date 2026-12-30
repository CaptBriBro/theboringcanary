# v0.29 — Deployment & Security (not production-approved)

## Session control

`POST /auth/logout-all` requires the existing bearer session and derives the wallet from it; callers cannot supply a different wallet. It rechecks the token under the shared write lock, deletes all that wallet's sessions and outstanding login challenges, and commits atomically. Login challenge creation and consumption use that same lock. Exact expiry is invalid. The endpoint returns the number of deleted token rows (including expired rows awaiting cleanup). A revoked request that was already authorized and in flight may still complete. There is no remote deletion of local keys, decrypted content, or wallet approvals. A stolen bearer can revoke that wallet's sessions, so protect the session token. The frontend keeps the bearer in memory; account-change/disconnect events invalidate outstanding sign-in attempts even if the account switches back. Before and after application message signing, the client checks the authenticated wallet/session. The new `/security` page requires confirmation and is not indexable or frameable. No full HTTP or live MetaMask test was possible locally.

## Dependency locks

This release does not contain resolved lockfiles. The attempted npm resolution did not complete in the available environment. No dependency versions or hashes were fabricated. Production `compose.yml` sets `REQUIRE_LOCKS=1` for the backend and frontend images; new builds fail if the required locks are missing. Staging permits the existing development resolver fallback. If present, both images use the locks (`pip --require-hashes`, `npm ci`). A cached prebuilt image is not a new build and is not certified by this guard.

Generate candidate locks on a trusted Linux build host matching Python 3.12 and Node 22, or run the manual GitHub workflow **Generate candidate dependency locks** and inspect its artifacts. The workflow is not run here. Review changes and audit vulnerabilities before committing the lockfiles.

```sh
python -m pip install pip-tools
(cd backend && python -m piptools compile --generate-hashes --output-file requirements.lock.txt requirements.txt)
(cd frontend && npm install --package-lock-only --ignore-scripts --no-audit --no-fund)
python -m pip install --require-hashes -r backend/requirements.lock.txt
(cd frontend && npm ci && npm run check && npm run build)
```

Pin build toolchain and container image digests, validate platform-specific wheels and npm optional dependencies, review generated locks against inputs and run the complete CI and staging smoke. Lockfile presence is not a security audit or production approval. The image tags and Actions references still float. Use a clean build for verification.

## Coordinated backup (local storage, production Compose layout)

Do not run on a live installation without an approved maintenance window. Stop external writers and reconcile any uncertain jobs before invoking:

```sh
bash deploy/backup.sh --writers-stopped
```

This targets the `theboringcanary` Compose project on the default Docker context, not staging. It stops proxy, frontend, worker and backend and **leaves them stopped**, even after success. It dumps PostgreSQL in custom format, excluding the rows in `public.sessions` and `public.challenges` (the tables are retained), and archives `/media`. It seals and checks a JSON manifest with SHA-256, sizes, media entry count and expansion size. It does not back up environment files, private browser keys, S3, or external provider state. A partial failed backup may remain; never use an unsealed or failed bundle. Keep the directory permissions restrictive, encrypt it at rest and in transit, store a trusted manifest/hash separately and copy off-host. Checksums only detect accidental changes relative to a trusted manifest, not an attacker who can replace both. The backup may contain confidential data and wallet metadata. Do not upload it to public services.

After reviewing the backup and checking the original state of services, resume the intended services manually using the same project and context. For an installation that was fully running, the previous command is:

```sh
docker --context default compose --project-name theboringcanary --env-file deploy/compose.env -f compose.yml up -d backend worker frontend proxy
```

Do not inadvertently build/upgrade during recovery. Use the same reviewed images and configuration; production fresh builds now need the lockfiles. Keep separate encrypted configuration/secret backups and a record of source commit, image digests, migrations, chain, treasury and provider settings. S3 requires its own coordinated backup and restore plan.

## Verify and rehearse a trusted backup

```sh
python tools/recovery.py verify backups/BACKUP_DIRECTORY
python tools/recovery.py rehearse-media backups/BACKUP_DIRECTORY /secure/fresh-media-rehearsal
python tools/recovery.py rehearse-db backups/BACKUP_DIRECTORY --trusted-backup
```

The first command checks manifest, hashes, custom-dump magic (not full database validity) and media archive structure including gzip integrity. Media restore only writes into a new directory; rejects absolute paths, traversal, links, device entries, duplicates, conflicting paths and excessive expansion (20 GiB/100,000 entries). Use a trusted directory not concurrently modified by others. Media-only output remains on disk; protect and securely dispose of it. `rehearse-db` creates a random disposable PostgreSQL 17 container with no network or published ports and no host mounts, restores in a single transaction, clears all restored sessions/challenges (also for older sealed backups), checks that the migration table exists, rehearses media extraction in a temporary directory, then removes the container and anonymous volume. It does not start the application, run migrations, compare media references, reconcile financial state or approve a production restore. A failed Docker cleanup may require removing the specific `canary-rehearsal-*` container manually. Trust the archive source: PostgreSQL dumps can contain executable SQL. Do not restore arbitrary uploaded dumps. Docker is unavailable here; this procedure has not yet been executed against PostgreSQL. Local tests use synthetic custom-dump headers, not actual dumps.

## Disaster recovery runbook (manual, not automated live restore)

1. Isolate the failed system; do not allow payments or workers to operate on an old snapshot.
2. Verify backup provenance, archive integrity and image versions. Rehearse on an isolated host, never on a live database or media volume.
3. Prepare empty DB and media volumes with the same reviewed version; restore the trusted dump and matched media. Clear sessions/challenges before exposing the service. Run schema validation and `python -m app.storage.maintenance audit` to check references; verify private and public artwork access.
4. Reconcile all on-chain payments and refunds since the snapshot against the independent treasury records and chain evidence, and reconcile queued/uncertain AI jobs. Do not blindly replay purchases or re-enable workers. A snapshot can be internally consistent yet stale relative to blockchain/provider state.
5. Verify HTTPS, login, messaging, rate limits, testnet flows, backups of browser keys, worker health and audit/legal requirements. Resume live operations only after an authorized decision. Record RPO/RTO from measured drills; no SLA is implied.

## Remaining launch blockers

No Docker engine, PostgreSQL service, real MetaMask, complete dependency install/build, real Base Sepolia, AI or object-storage recovery, performance/load test, independent security audit or legal review was performed in this environment. Experimental mail modes and mainnet payments stay disabled. This release adds controls, not production certification.
