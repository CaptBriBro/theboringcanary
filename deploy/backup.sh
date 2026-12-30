#!/usr/bin/env bash
# Coordinated backup of production local-media deployment only. No automatic restart.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
if [[ ${1:-} != --writers-stopped ]]; then
  echo 'Stop external writers and confirm with --writers-stopped. Application services will be stopped and remain stopped.' >&2; exit 1
fi
if ! grep -Eq '^STORAGE_BACKEND=local[[:space:]]*$' deploy/backend.env; then
  echo 'Only local media is supported; coordinate an external object-storage backup.' >&2; exit 1
fi
# Explicit target and context; ignore ambient Compose override files and variables.
compose=(env -i "PATH=$PATH" "HOME=$HOME" docker --context default compose --project-name theboringcanary --project-directory "$PWD" --env-file deploy/compose.env -f compose.yml)
mkdir -p backups
out=$(mktemp -d "backups/$(date -u +%Y%m%dT%H%M%SZ).XXXXXX")
echo 'Stopping application services for a consistent backup.'
"${compose[@]}" stop proxy frontend worker backend
trap 'echo "Application remains stopped. Review backup and restart manually when safe." >&2' EXIT
"${compose[@]}" exec -T db pg_dump -U canary -d canary -Fc --exclude-table-data=public.sessions --exclude-table-data=public.challenges > "$out/database.dump"
"${compose[@]}" run --rm --no-deps -T backend tar -C /media -czf - . > "$out/media.tar.gz"
python3 tools/recovery.py seal "$out" >/dev/null
python3 tools/recovery.py verify "$out" >/dev/null
echo "Backup verified: $out. Encrypt and copy off-host. Checksums do not prove authenticity."
