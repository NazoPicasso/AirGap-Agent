#!/usr/bin/env bash
# Run INSIDE the isolated environment after transfer. Fails if any file differs from the manifest.
set -euo pipefail
cd "${1:-bundle}"
if command -v sha256sum >/dev/null; then
  sha256sum --check --strict MANIFEST.sha256
else
  shasum -a 256 -c MANIFEST.sha256
fi
echo "Bundle verified."
