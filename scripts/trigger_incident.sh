#!/usr/bin/env bash
set -euo pipefail

ACTION=""
MODE="${TRIGGER_MODE:-syslog}"
HOST="${SYSLOG_TARGET_HOST:-127.0.0.1}"
PORT="${SYSLOG_TARGET_PORT:-5514}"
PROTO="${SYSLOG_PROTOCOL:-udp}"
DRY_RUN="false"

usage() {
  cat <<'EOF'
Usage: trigger_incident.sh <ospf-down|ospf-up|unauthorized-scan> [options]

Options:
  --mode <syslog|lab>   Delivery path: syslog (default) sends live RFC/BSD/RouterOS
                        events into rsyslog; lab drives live GNS3 devices via SSH/TCP
  --host <ip>           Syslog target host (default: 127.0.0.1)
  --port <port>         Syslog target port (default: 5514)
  --proto <udp|tcp>     Syslog transport protocol (default: udp)
  --dry-run             Print payloads or lab commands without sending
  -h, --help            Show this help message
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    -h|--help)
      usage
      exit 0
      ;;
    --mode)
      [[ $# -ge 2 ]] || { echo "Missing value for --mode" >&2; exit 2; }
      MODE="$2"
      shift 2
      ;;
    --host)
      [[ $# -ge 2 ]] || { echo "Missing value for --host" >&2; exit 2; }
      HOST="$2"
      shift 2
      ;;
    --port)
      [[ $# -ge 2 ]] || { echo "Missing value for --port" >&2; exit 2; }
      PORT="$2"
      shift 2
      ;;
    --proto)
      [[ $# -ge 2 ]] || { echo "Missing value for --proto" >&2; exit 2; }
      PROTO="$2"
      shift 2
      ;;
    --dry-run)
      DRY_RUN="true"
      shift
      ;;
    -*)
      echo "Unknown argument: $1" >&2
      usage >&2
      exit 2
      ;;
    *)
      if [[ -z "${ACTION}" ]]; then
        ACTION="$1"
        shift
      else
        echo "Unexpected positional argument: $1" >&2
        usage >&2
        exit 2
      fi
      ;;
  esac
done

if [[ -z "${ACTION}" ]]; then
  usage >&2
  exit 2
fi

case "${MODE}" in
  syslog|lab) ;;
  *) echo "Unsupported --mode: ${MODE}. Use syslog or lab." >&2; exit 2 ;;
esac

case "${PROTO}" in
  udp|tcp) ;;
  *) echo "Unsupported --proto: ${PROTO}. Use udp or tcp." >&2; exit 2 ;;
esac

if [[ -t 1 && -z "${NO_COLOR:-}" ]]; then
  C_GREEN=$'\033[0;32m'
  C_YELLOW=$'\033[0;33m'
  C_RED=$'\033[0;31m'
  C_RESET=$'\033[0m'
else
  C_GREEN=""
  C_YELLOW=""
  C_RED=""
  C_RESET=""
fi

resolve_python_bin() {
  if [[ -n "${PYTHON_BIN:-}" ]]; then
    echo "${PYTHON_BIN}"
    return 0
  fi
  local cand
  for cand in python3 python; do
    if command -v "${cand}" >/dev/null 2>&1 && "${cand}" -c "import sys" >/dev/null 2>&1; then
      echo "${cand}"
      return 0
    fi
  done
  echo ""
}

PYTHON_BIN="$(resolve_python_bin)"

require_python() {
  if [[ -z "${PYTHON_BIN}" ]]; then
    echo "${C_RED}[FAIL]${C_RESET} python3/python is required for socket transmission" >&2
    exit 1
  fi
}

send_syslog() {
  local payload="$1"
  if [[ "${DRY_RUN}" == "true" ]]; then
    echo "${C_YELLOW}[DRY-RUN]${C_RESET} ${PROTO}://${HOST}:${PORT} <- ${payload}"
    return 0
  fi
  require_python
  "${PYTHON_BIN}" - "$HOST" "$PORT" "$PROTO" "$payload" <<'PY'
import socket, sys
host, port, proto, msg = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]
data = msg.encode("utf-8")
if proto == "tcp":
    with socket.create_connection((host, port), timeout=5) as sock:
        sock.sendall(data + b"\n")
else:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.sendto(data, (host, port))
PY
}

ISO_TS="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
BSD_TS="$(date -u '+%b %e %H:%M:%S')"
SCAN_PORTS=(22 23 80 443 3389 8080 21 25 53 110 143 445 587 993 995 1433 3306 5432 5900 6379 8443 9200)

run_syslog_mode() {
  case "${ACTION}" in
    ospf-down)
      send_syslog "<134>${ISO_TS} R1 route,ospf,error edge-v2 { version: 2 router-id: 192.0.2.1 } backbone { 0.0.0.0 } interface { p2p 198.51.100.1%ether3 } neighbor { router-id: 192.0.2.2 state: Full } state change to Down"
      [[ "${DRY_RUN}" == "true" ]] || sleep 0.2
      send_syslog "<134>${ISO_TS} R2 route,ospf,error edge-v2 { version: 2 router-id: 192.0.2.2 } backbone { 0.0.0.0 } interface { p2p 198.51.100.2%ether4 } neighbor { router-id: 192.0.2.1 state: Full } state change to Down"
      echo "${C_GREEN}[PASS]${C_RESET} Sent dual-CHR OSPFv2 Full -> Down events (R1 & R2) via ${PROTO} to ${HOST}:${PORT}"
      ;;
    ospf-up)
      send_syslog "<134>${ISO_TS} R1 route,ospf,info edge-v2 { version: 2 router-id: 192.0.2.1 } backbone { 0.0.0.0 } interface { p2p 198.51.100.1%ether3 } neighbor { router-id: 192.0.2.2 state: Loading } state change to Full"
      [[ "${DRY_RUN}" == "true" ]] || sleep 0.2
      send_syslog "<134>${ISO_TS} R2 route,ospf,info edge-v2 { version: 2 router-id: 192.0.2.2 } backbone { 0.0.0.0 } interface { p2p 198.51.100.2%ether4 } neighbor { router-id: 192.0.2.1 state: Loading } state change to Full"
      echo "${C_GREEN}[PASS]${C_RESET} Sent dual-CHR OSPFv2 Loading -> Full recovery events (R1 & R2) via ${PROTO} to ${HOST}:${PORT}"
      ;;
    unauthorized-scan)
      local idx=0
      for dport in "${SCAN_PORTS[@]}"; do
        idx=$((idx + 1))
        local sport=$((49200 + idx))
        send_syslog "${BSD_TS} FW1-pfSense filterlog[1082]: 100200,,,9001,em0,match,block,in,4,0x0,,64,${idx},0,none,6,tcp,60,203.0.113.45,10.10.10.10,${sport},${dport},0"
      done
      for _ in 1 2 3 4 5 6; do
        send_syslog "<131>${ISO_TS} R1 system,error,critical login failure for user admin from 203.0.113.45 via ssh"
      done
      echo "${C_GREEN}[PASS]${C_RESET} Sent 22 FW1-pfSense filterlog blocks + 6 R1 SSH login failures via ${PROTO} to ${HOST}:${PORT}"
      ;;
    *)
      echo "${C_RED}[FAIL]${C_RESET} Unsupported action: ${ACTION}. Use ospf-down, ospf-up, or unauthorized-scan." >&2
      exit 2
      ;;
  esac
}

run_lab_mode() {
  local r1_user="${LAB_R1_USER:-admin}"
  local r1_host="${LAB_R1_HOST:-10.10.99.1}"
  local r1_iface="${LAB_R1_OSPF_IFACE:-ether3}"
  local scan_target="${LAB_SCAN_TARGET:-10.10.10.10}"

  case "${ACTION}" in
    ospf-down)
      local cmd="/interface/disable [find name=\"${r1_iface}\"]"
      if [[ "${DRY_RUN}" == "true" ]]; then
        echo "${C_YELLOW}[DRY-RUN]${C_RESET} ssh -o BatchMode=yes -o ConnectTimeout=5 ${r1_user}@${r1_host} '${cmd}'"
        return 0
      fi
      ssh -o BatchMode=yes -o ConnectTimeout=5 "${r1_user}@${r1_host}" "${cmd}"
      echo "${C_GREEN}[PASS]${C_RESET} Disabled ${r1_iface} on GNS3 ${r1_host} to drop OSPF adjacency"
      ;;
    ospf-up)
      local cmd="/interface/enable [find name=\"${r1_iface}\"]"
      if [[ "${DRY_RUN}" == "true" ]]; then
        echo "${C_YELLOW}[DRY-RUN]${C_RESET} ssh -o BatchMode=yes -o ConnectTimeout=5 ${r1_user}@${r1_host} '${cmd}'"
        return 0
      fi
      ssh -o BatchMode=yes -o ConnectTimeout=5 "${r1_user}@${r1_host}" "${cmd}"
      echo "${C_GREEN}[PASS]${C_RESET} Re-enabled ${r1_iface} on GNS3 ${r1_host} to restore OSPF adjacency"
      ;;
    unauthorized-scan)
      if [[ "${DRY_RUN}" == "true" ]]; then
        echo "${C_YELLOW}[DRY-RUN]${C_RESET} TCP connect sweep ${scan_target} ports [${SCAN_PORTS[*]}] + 6x SSH probes to ${r1_host}:22"
        return 0
      fi
      require_python
      "${PYTHON_BIN}" - "$scan_target" "$r1_host" "${SCAN_PORTS[@]}" <<'PY'
import socket, sys
target = sys.argv[1]
r1_host = sys.argv[2]
ports = [int(p) for p in sys.argv[3:]]
for dport in ports:
    try:
        with socket.create_connection((target, dport), timeout=0.3):
            pass
    except OSError:
        pass
for _ in range(6):
    try:
        with socket.create_connection((r1_host, 22), timeout=0.3):
            pass
    except OSError:
        pass
PY
      echo "${C_GREEN}[PASS]${C_RESET} Completed GNS3 TCP scan against ${scan_target} (${#SCAN_PORTS[@]} ports) + 6x SSH probes to ${r1_host}:22"
      ;;
    *)
      echo "${C_RED}[FAIL]${C_RESET} Unsupported action: ${ACTION}. Use ospf-down, ospf-up, or unauthorized-scan." >&2
      exit 2
      ;;
  esac
}

if [[ "${MODE}" == "lab" ]]; then
  run_lab_mode
else
  run_syslog_mode
fi
