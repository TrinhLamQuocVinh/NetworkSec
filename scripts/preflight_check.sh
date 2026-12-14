#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${PROJECT_DIR}"

STRICT_GNS3="false"

usage() {
  cat <<'EOF'
Usage: preflight_check.sh [--strict-gns3] [-h|--help]

Runs the T-15m pre-demo health checks across 7 infrastructure gates + 1-Origin HTTPS:
  1. PostgreSQL reachability & migrations (006_backend_operations.sql + 010_telegram_control_plane.sql)
  2. Loki /ready
  3. Grafana /api/health & NetworkSec /health
  4. Syslog port 5514 TCP/UDP listening & processor heartbeat
  5. GNS3 lab IP reachability (8 IPs; WARN by default, FAIL with --strict-gns3)
  6. Telegram Bot API getMe (token strictly redacted)
  7. Host RAM & Swap headroom (/proc/meminfo)
  8. 1-Origin HTTPS TLS/PWA/Grafana sub-path (when APP_URL starts with https://)
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --strict-gns3) STRICT_GNS3="true"; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
done

if [[ -f ".env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi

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

PASS_COUNT=0
FAIL_COUNT=0
WARN_COUNT=0

pass() { echo "${C_GREEN}[PASS]${C_RESET} $1"; PASS_COUNT=$((PASS_COUNT + 1)); }
fail() { echo "${C_RED}[FAIL]${C_RESET} $1"; FAIL_COUNT=$((FAIL_COUNT + 1)); }
warn() { echo "${C_YELLOW}[WARN]${C_RESET} $1"; WARN_COUNT=$((WARN_COUNT + 1)); }

normalize_probe_host() {
  local host="${1:-127.0.0.1}"
  case "${host}" in
    0.0.0.0|::|"[::]"|"") echo "127.0.0.1" ;;
    *) echo "${host}" ;;
  esac
}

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

echo "=== NetworkSec T-15m Preflight Check ==="

# Gate 1: PostgreSQL reachable, migrations 006 & 010 recorded, and core + Telegram tables present
MIGRATION_FOUND="$(docker compose exec -T postgres sh -c \
  'psql -X -v ON_ERROR_STOP=1 -U "${POSTGRES_USER:-networksec}" -d "${POSTGRES_DB:-networksec}" -tAc "SELECT version FROM schema_migrations WHERE version IN ('\''006_backend_operations.sql'\'','\''010_telegram_control_plane.sql'\'') ORDER BY version"' 2>/dev/null || echo "__PG_ERR__")"

if [[ "${MIGRATION_FOUND}" == "__PG_ERR__" ]]; then
  fail "PostgreSQL unreachable or schema_migrations unreadable"
else
  MISSING_MIGRATIONS=""
  grep -qx "006_backend_operations.sql" <<< "${MIGRATION_FOUND}" || MISSING_MIGRATIONS="006_backend_operations.sql"
  grep -qx "010_telegram_control_plane.sql" <<< "${MIGRATION_FOUND}" || MISSING_MIGRATIONS="${MISSING_MIGRATIONS:+${MISSING_MIGRATIONS}, }010_telegram_control_plane.sql"

  if [[ -n "${MISSING_MIGRATIONS}" ]]; then
    fail "PostgreSQL missing required migration(s): ${MISSING_MIGRATIONS}"
  else
    CORE_TABLES="$(docker compose exec -T postgres sh -c \
      'psql -X -tAc "SELECT count(*) FROM information_schema.tables WHERE table_schema = '\''public'\'' AND table_name IN ('\''devices'\'','\''event_catalog'\'','\''api_users'\'','\''application_audit'\'')" -U "${POSTGRES_USER:-networksec}" -d "${POSTGRES_DB:-networksec}"' 2>/dev/null | tr -d '[:space:]' || echo "0")"
    TG_TABLES="$(docker compose exec -T postgres sh -c \
      'psql -X -tAc "SELECT count(*) FROM information_schema.tables WHERE table_schema = '\''public'\'' AND table_name IN ('\''telegram_settings'\'','\''telegram_rule_mutes'\'','\''telegram_delivery_logs'\'','\''telegram_alert_sync_outbox'\'')" -U "${POSTGRES_USER:-networksec}" -d "${POSTGRES_DB:-networksec}"' 2>/dev/null | tr -d '[:space:]' || echo "0")"
    if [[ "${CORE_TABLES}" == "4" && "${TG_TABLES}" == "4" ]]; then
      pass "PostgreSQL healthy; migrations 006 & 010 + 4 core & 4 Telegram tables verified"
    else
      fail "PostgreSQL migrations 006 & 010 recorded but tables incomplete (core=${CORE_TABLES}/4, telegram=${TG_TABLES}/4)"
    fi
  fi
fi

# Gate 2: Loki /ready
LOKI_HOST="$(normalize_probe_host "${LOKI_BIND_HOST:-127.0.0.1}")"
LOKI_URL="http://${LOKI_HOST}:${LOKI_PORT:-3100}/ready"
if curl -fsS --max-time 3 "${LOKI_URL}" 2>/dev/null | grep -qi "ready"; then
  pass "Loki /ready OK (${LOKI_URL})"
else
  fail "Loki /ready failed (${LOKI_URL})"
fi

# Gate 3: Grafana /api/health & NetworkSec /health (checked independently)
GRAFANA_HOST="$(normalize_probe_host "${GRAFANA_BIND_HOST:-127.0.0.1}")"
DASH_HOST="$(normalize_probe_host "${BIND_HOST:-127.0.0.1}")"
GRAFANA_URL="http://${GRAFANA_HOST}:${GRAFANA_PORT:-3000}/api/health"
GRAFANA_SUBPATH_URL="http://${GRAFANA_HOST}:${GRAFANA_PORT:-3000}/grafana/api/health"
DASH_URL="http://${DASH_HOST}:${DASHBOARD_PORT:-8000}/health"

GRAFANA_OK="false"
DASH_OK="false"
if curl -fsS --max-time 3 "${GRAFANA_SUBPATH_URL}" >/dev/null 2>&1 || curl -fsS --max-time 3 "${GRAFANA_URL}" >/dev/null 2>&1; then
  GRAFANA_OK="true"
fi
if curl -fsS --max-time 3 "${DASH_URL}" >/dev/null 2>&1; then
  DASH_OK="true"
fi

if [[ "${GRAFANA_OK}" == "true" && "${DASH_OK}" == "true" ]]; then
  pass "Grafana (/api/health) & NetworkSec (${DASH_URL}) healthy"
else
  [[ "${GRAFANA_OK}" == "true" ]] || fail "Grafana /api/health unreachable (${GRAFANA_SUBPATH_URL} / ${GRAFANA_URL})"
  [[ "${DASH_OK}" == "true" ]] || fail "NetworkSec /health unreachable (${DASH_URL})"
fi

# Gate 4: Port 5514 TCP & UDP listening & processor heartbeat
SYSLOG_TCP="${SYSLOG_TCP_PORT:-5514}"
SYSLOG_UDP="${SYSLOG_UDP_PORT:-5514}"
TCP_OK="false"
UDP_OK="false"
PROC_OK="false"

if command -v ss >/dev/null 2>&1; then
  ss -lnt 2>/dev/null | grep -Eq "[:.]${SYSLOG_TCP}([[:space:]]|$)" && TCP_OK="true"
  ss -lnu 2>/dev/null | grep -Eq "[:.]${SYSLOG_UDP}([[:space:]]|$)" && UDP_OK="true"
else
  docker compose port --protocol tcp rsyslog 5514 >/dev/null 2>&1 && TCP_OK="true"
  docker compose port --protocol udp rsyslog 5514 >/dev/null 2>&1 && UDP_OK="true"
fi
docker compose exec -T processor python -m app.processor.healthcheck >/dev/null 2>&1 && PROC_OK="true"

if [[ "${TCP_OK}" == "true" && "${UDP_OK}" == "true" && "${PROC_OK}" == "true" ]]; then
  pass "Syslog port ${SYSLOG_TCP}/tcp & ${SYSLOG_UDP}/udp listening & processor heartbeat healthy"
else
  GATE4_MISSING=""
  [[ "${TCP_OK}" == "true" ]] || GATE4_MISSING="tcp/${SYSLOG_TCP} not listening"
  [[ "${UDP_OK}" == "true" ]] || GATE4_MISSING="${GATE4_MISSING:+${GATE4_MISSING}; }udp/${SYSLOG_UDP} not listening"
  [[ "${PROC_OK}" == "true" ]] || GATE4_MISSING="${GATE4_MISSING:+${GATE4_MISSING}; }processor healthcheck failed"
  fail "Syslog ingest gate failed (${GATE4_MISSING})"
fi

# Gate 5: Ping 8 GNS3 lab IPs
DEFAULT_GNS3_IPS="10.10.0.1 10.10.0.2 10.10.10.1 10.10.10.10 10.10.20.1 10.10.20.10 10.10.99.1 10.10.99.2"
LAB_IPS="${GNS3_LAB_IPS:-${DEFAULT_GNS3_IPS}}"
REACHABLE=0
TOTAL_IPS=0
UNREACHABLE_LIST=""
for ip in ${LAB_IPS}; do
  TOTAL_IPS=$((TOTAL_IPS + 1))
  if ping -c 1 -W 1 "${ip}" >/dev/null 2>&1; then
    REACHABLE=$((REACHABLE + 1))
  else
    UNREACHABLE_LIST="${UNREACHABLE_LIST} ${ip}"
  fi
done
if [[ "${REACHABLE}" -eq "${TOTAL_IPS}" ]]; then
  pass "All ${TOTAL_IPS}/${TOTAL_IPS} GNS3 lab IPs reachable"
elif [[ "${STRICT_GNS3}" == "true" ]]; then
  fail "GNS3 reachability ${REACHABLE}/${TOTAL_IPS} (unreachable:${UNREACHABLE_LIST})"
else
  warn "GNS3 reachability ${REACHABLE}/${TOTAL_IPS} (unreachable:${UNREACHABLE_LIST})"
fi

# Gate 6: Telegram getMe (strictly redact TELEGRAM_BOT_TOKEN)
if [[ -n "${TELEGRAM_BOT_TOKEN:-}" ]]; then
  TG_ME="$(curl -fsS --max-time 4 "https://api.telegram.org/bot${TELEGRAM_BOT_TOKEN}/getMe" 2>/dev/null || true)"
  if grep -q '"ok":true' <<< "${TG_ME}"; then
    BOT_USER="verified"
    if [[ -n "${PYTHON_BIN}" ]]; then
      BOT_USER="$("${PYTHON_BIN}" -c 'import json,sys; d=json.load(sys.stdin); print(d.get("result",{}).get("username","verified"))' <<< "${TG_ME}" 2>/dev/null || echo "verified")"
    fi
    pass "Telegram getMe OK (@${BOT_USER})"
  else
    fail "Telegram getMe failed (check TELEGRAM_BOT_TOKEN in .env or outbound HTTPS)"
  fi
else
  warn "TELEGRAM_BOT_TOKEN empty in .env (simulated/offline mode)"
fi

# Gate 7: Host RAM & Swap headroom (/proc/meminfo)
if [[ -r /proc/meminfo ]]; then
  MEM_AVAIL_MB="$(awk '/^MemAvailable:/ {printf "%d", $2/1024}' /proc/meminfo)"
  SWAP_TOTAL_MB="$(awk '/^SwapTotal:/ {printf "%d", $2/1024}' /proc/meminfo)"
  SWAP_FREE_MB="$(awk '/^SwapFree:/ {printf "%d", $2/1024}' /proc/meminfo)"
  if [[ "${MEM_AVAIL_MB:-0}" -ge 1024 && "${SWAP_TOTAL_MB:-0}" -gt 0 ]]; then
    pass "Memory headroom OK (MemAvailable=${MEM_AVAIL_MB} MiB, SwapTotal=${SWAP_TOTAL_MB} MiB, SwapFree=${SWAP_FREE_MB:-0} MiB)"
  elif [[ "${MEM_AVAIL_MB:-0}" -lt 512 ]]; then
    fail "Critical low RAM headroom / OOM risk (MemAvailable=${MEM_AVAIL_MB:-0} MiB, SwapTotal=${SWAP_TOTAL_MB:-0} MiB, SwapFree=${SWAP_FREE_MB:-0} MiB)"
  else
    warn "Low memory/swap headroom (MemAvailable=${MEM_AVAIL_MB:-0} MiB, SwapTotal=${SWAP_TOTAL_MB:-0} MiB, SwapFree=${SWAP_FREE_MB:-0} MiB)"
  fi
else
  warn "/proc/meminfo unavailable"
fi

# Gate 8: 1-Origin HTTPS TLS, PWA manifest/SW, and Grafana sub-path (when APP_URL is https://)
if [[ "${APP_URL:-}" == https://* ]]; then
  PUBLIC_BASE="${APP_URL%/}"
  if curl -fsS --max-time 3 "${PUBLIC_BASE}/manifest.webmanifest" >/dev/null 2>&1 \
    && curl -fsS --max-time 3 "${PUBLIC_BASE}/sw.js" >/dev/null 2>&1 \
    && curl -fsS --max-time 3 "${PUBLIC_BASE}/grafana/api/health" >/dev/null 2>&1; then
    pass "1-Origin HTTPS (${PUBLIC_BASE}) TLS chain, PWA manifest/sw.js & Grafana sub-path verified"
  else
    warn "1-Origin HTTPS (${PUBLIC_BASE}) incomplete (check Caddy/redesign on 8080/mkcert trust)"
  fi
fi

echo "Summary: PASS=${PASS_COUNT} WARN=${WARN_COUNT} FAIL=${FAIL_COUNT}"
if [[ "${FAIL_COUNT}" -gt 0 ]]; then
  exit 1
fi
