#!/usr/bin/env bash
# Run on the CONNECTED staging machine. Downloads Python wheels and writes a SHA-256 manifest.
# Model weights: copy them into bundle/models/ yourself, then re-run this script to hash them.
set -euo pipefail
OUT="${1:-bundle}"
mkdir -p "$OUT/wheels" "$OUT/models"

if command -v sha256sum >/dev/null; then HASH=(sha256sum); else HASH=(shasum -a 256); fi

pip download --dest "$OUT/wheels" . >/dev/null
( cd "$OUT" && find . -type f ! -name MANIFEST.sha256 -print0 | xargs -0 "${HASH[@]}" | sort -k2 > MANIFEST.sha256 )
echo "Wrote $OUT/MANIFEST.sha256 ($(wc -l < "$OUT/MANIFEST.sha256" | tr -d ' ') files)."
echo "Scan the bundle (e.g. trivy fs, pip-audit) BEFORE carrying it across the boundary."
