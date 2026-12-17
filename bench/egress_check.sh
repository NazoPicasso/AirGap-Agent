#!/usr/bin/env bash
# Prove (not assert) that a benchmark run produces no outbound traffic.
#
# usage (run as your normal user, inside your activated venv; only tcpdump uses sudo):
#   bash bench/egress_check.sh -- python bench/run_bench.py --config bench/configs.toml
#
# Captures traffic on the default network interface (Linux: all interfaces) while the command
# runs, then counts packets whose destination is NOT loopback, link-local or private address space.
# Exit code 1 if any are found. Override the interface with EGRESS_IFACE=en0 (macOS) or eth0 (Linux).
#
# Caveat: this measures the machine's default interface during the run. Anything else on the
# machine (browser, updaters) can show up too. Close other apps first, and inspect any hits.
set -euo pipefail

usage() { echo "usage: bash $0 -- <command...>" >&2; exit 2; }
[[ "${1:-}" == "--" ]] || usage
shift
[[ $# -gt 0 ]] || usage
command -v tcpdump >/dev/null || { echo "tcpdump not found" >&2; exit 2; }

SUDO=""
if [[ $EUID -ne 0 ]]; then
  command -v sudo >/dev/null || { echo "need root or sudo for tcpdump" >&2; exit 2; }
  SUDO="sudo"
  sudo -v   # cache credentials now so the background capture does not stall on a prompt
fi

if [[ -n "${EGRESS_IFACE:-}" ]]; then
  IFACE="$EGRESS_IFACE"
elif [[ "$(uname -s)" == "Darwin" ]]; then
  IFACE="$(route -n get default 2>/dev/null | awk '/interface:/{print $2}')"
  IFACE="${IFACE:-en0}"
else
  IFACE="any"
fi

WORK="$(mktemp -d)"
PCAP="$WORK/egress.pcap"
FILTER='not (dst net 127.0.0.0/8 or dst net 10.0.0.0/8 or dst net 172.16.0.0/12 or dst net 192.168.0.0/16 or dst net 169.254.0.0/16 or dst host 255.255.255.255 or ip6 dst ::1 or ip6 dst net fe80::/10 or ip6 dst net ff00::/8)'

stop_capture() { $SUDO pkill -INT -f "tcpdump.* -w $PCAP" 2>/dev/null || true; wait 2>/dev/null || true; }
trap stop_capture EXIT

echo "capturing on interface: $IFACE"
$SUDO tcpdump -i "$IFACE" -nn -U -w "$PCAP" "$FILTER" >/dev/null 2>"$WORK/tcpdump.err" &
sleep 2
if [[ ! -e "$PCAP" ]]; then
  echo "tcpdump failed to start:" >&2; cat "$WORK/tcpdump.err" >&2; exit 2
fi

set +e
"$@"
CMD_STATUS=$?
set -e

sleep 1
stop_capture
trap - EXIT

COUNT="$($SUDO tcpdump -nn -r "$PCAP" 2>/dev/null | wc -l | tr -d ' ')"
echo "----------------------------------------"
echo "interface           : $IFACE"
echo "command exit status : $CMD_STATUS"
echo "non-private packets : $COUNT"
echo "capture file        : $PCAP  (root-owned; read with: sudo tcpdump -nn -r $PCAP)"
if [[ "$COUNT" -gt 0 ]]; then
  echo "RESULT: EGRESS DETECTED (inspect the capture)"; exit 1
fi
echo "RESULT: no egress observed"
exit "$CMD_STATUS"
