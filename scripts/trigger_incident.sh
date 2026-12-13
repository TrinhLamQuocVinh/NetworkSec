#!/usr/bin/env bash
set -euo pipefail

ACTION="${1:-}"
HOST="127.0.0.1"
PORT="5514"

if [[ -z "${ACTION}" ]]; then
  echo "Usage: $0 <ospf-down|ospf-up|unauthorized-scan> [--host 127.0.0.1] [--port 5514]" >&2
  exit 2
fi
shift

while [[ $# -gt 0 ]]; do
  case "$1" in
    --host) HOST="${2:-127.0.0.1}"; shift 2 ;;
    --port) PORT="${2:-5514}"; shift 2 ;;
    *) echo "Unknown argument: $1" >&2; exit 2 ;;
  esac
done

send_udp() {
  local payload="$1"
  python3 - "$HOST" "$PORT" "$payload" <<'PY'
import socket, sys
host, port, msg = sys.argv[1], int(sys.argv[2]), sys.argv[3]
with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
    sock.sendto(msg.encode("utf-8"), (host, port))
PY
}

ISO_TS="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
BSD_TS="$(date -u '+%b %e %H:%M:%S')"
MT_TS="$(date -u '+%b/%d/%Y %H:%M:%S' | tr '[:upper:]' '[:lower:]')"

case "${ACTION}" in
  ospf-down)
    send_udp "<134>${ISO_TS} R1 route,ospf,error edge-v2 { version: 2 router-id: 192.0.2.1 } backbone { 0.0.0.0 } interface { p2p 198.51.100.1%ether3 } neighbor { router-id: 192.0.2.2 state: Full } state change to Down"
    sleep 0.2
    send_udp "<134>${ISO_TS} R2 route,ospf,error edge-v2 { version: 2 router-id: 192.0.2.2 } backbone { 0.0.0.0 } interface { p2p 198.51.100.2%ether4 } neighbor { router-id: 192.0.2.1 state: Full } state change to Down"
    echo "[PASS] Sent dual-CHR OSPFv2 Full -> Down events (R1 & R2) to ${HOST}:${PORT}"
    ;;
  ospf-up)
    send_udp "<134>${ISO_TS} R1 route,ospf,info edge-v2 { version: 2 router-id: 192.0.2.1 } backbone { 0.0.0.0 } interface { p2p 198.51.100.1%ether3 } neighbor { router-id: 192.0.2.2 state: Loading } state change to Full"
    sleep 0.2
    send_udp "<134>${ISO_TS} R2 route,ospf,info edge-v2 { version: 2 router-id: 192.0.2.2 } backbone { 0.0.0.0 } interface { p2p 198.51.100.2%ether4 } neighbor { router-id: 192.0.2.1 state: Loading } state change to Full"
    echo "[PASS] Sent dual-CHR OSPFv2 Loading -> Full recovery events (R1 & R2) to ${HOST}:${PORT}"
    ;;
  unauthorized-scan)
    PORTS=(22 23 80 443 3389 8080 21 25 53 110 143 445 587 993 995 1433 3306 5432 5900 6379 8443 9200)
    idx=0
    for dport in "${PORTS[@]}"; do
      idx=$((idx + 1))
      sport=$((49200 + idx))
      send_udp "${BSD_TS} FW1-pfSense filterlog[1082]: 100200,,,9001,em0,match,block,in,4,0x0,,64,${idx},0,none,6,tcp,60,203.0.113.45,10.10.10.10,${sport},${dport},0"
    done
    for _ in 1 2 3 4 5 6; do
      send_udp "${MT_TS} system,error,critical login failure for user admin from 203.0.113.45 via ssh"
    done
    echo "[PASS] Sent 22 FW1-pfSense filterlog blocks + 6 R1 SSH login failures to ${HOST}:${PORT}"
    ;;
  *)
    echo "Unsupported action: ${ACTION}. Use ospf-down, ospf-up, or unauthorized-scan." >&2
    exit 2
    ;;
esac
