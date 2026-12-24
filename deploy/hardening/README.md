# Hardening notes

Applied in `deploy/compose/docker-compose.yml` (and checked by `tests/test_deploy_config.py`):

- `internal: true` network for model, gateway and Prometheus (no route out)
- only the nginx proxy joins the edge network, published on `127.0.0.1` only
- `read_only` root filesystems for gateway and proxy, `tmpfs` for scratch
- `cap_drop: ALL` and `no-new-privileges` on every service
- gateway runs as a non-root user, one worker (single-writer audit chain), persistent audit volume
- `/metrics` disabled unless a token is set; Prometheus has no edge network

Tooling:

- `scan.sh`: SBOM (syft), vulnerability/secret/misconfig scan (trivy), Python dependency audit (pip-audit)
- `../offline-bundle/`: hash manifest creation and verification

Still to do for a production deployment (not done here):

- host firewall egress-deny rules (nftables/iptables) as a second layer under the Docker network
- seccomp profile for the gateway, optional gVisor runtime
- pin every image by digest and record the digests in the deployment record
- run tool execution in a separate network-less container (today tools run in-process with timeouts)
- external anchoring of the audit-log head hash
- TLS between the client and the edge proxy (nginx currently listens on plain HTTP on localhost)
- per-role rate limits and key rotation tooling
