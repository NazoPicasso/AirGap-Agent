#!/usr/bin/env bash
# Generate an SBOM and run vulnerability/secret/misconfiguration scans BEFORE carrying anything
# across the boundary. Run on the connected staging machine. Uses whichever tools are installed:
#   syft (SBOM), trivy (vulns, secrets, misconfig, images), pip-audit (Python deps).
# usage: bash deploy/hardening/scan.sh [output-dir] [image ...]
set -uo pipefail
OUT="${1:-security-reports}"; shift || true
mkdir -p "$OUT"
RAN=0

if command -v syft >/dev/null; then
  syft dir:. -o cyclonedx-json > "$OUT/sbom-source.cdx.json" && echo "wrote $OUT/sbom-source.cdx.json"; RAN=1
fi
if command -v trivy >/dev/null; then
  trivy fs --scanners vuln,secret,misconfig . > "$OUT/trivy-fs.txt" && echo "wrote $OUT/trivy-fs.txt"; RAN=1
  for img in "$@"; do
    safe="${img//[^A-Za-z0-9_.-]/_}"
    trivy image "$img" > "$OUT/trivy-image-$safe.txt" && echo "wrote $OUT/trivy-image-$safe.txt"
  done
fi
if command -v pip-audit >/dev/null; then
  pip-audit . > "$OUT/pip-audit.txt" 2>&1 && echo "wrote $OUT/pip-audit.txt"; RAN=1
fi

if [[ "$RAN" -eq 0 ]]; then
  echo "none of syft, trivy, pip-audit are installed; nothing was scanned" >&2; exit 2
fi
echo "Review the reports. A clean scan is not proof of safety; record what you accepted and why."
