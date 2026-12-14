#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${PROJECT_DIR}"

if [[ -f ".env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi

PASS_COUNT=0
FAIL_COUNT=0
WARN_COUNT=0

pass() { echo "[PASS] $1"; PASS_COUNT=$((PASS_COUNT + 1)); }
fail() { echo "[FAIL] $1"; FAIL_COUNT=$((FAIL_COUNT + 1)); }
warn() { echo "[WARN] $1"; WARN_COUNT=$((WARN_COUNT + 1)); }

echo "=== NetworkSec T-15m Preflight Check ==="

# Gate 1: PostgreSQL reachable & Migration 010 + Telegram control-plane tables present
if docker compose exec -T postgres sh -c \
  'psql -X -v ON_ERROR_STOP=1 -U "${POSTGRES_USER:-networksec}" -d "${POSTGRES_DB:-networksec}" -tAc "SELECT 1 FROM schema_migrations WHERE version = '\''010_telegram_control_plane.sql'\''"' 2>/dev/null | grep -qx "1"; then
  TG_TABLES=$(docker compose exec -T postgres sh -c \
    'psql -X -tAc "SELECT count(*) FROM information_schema.tables WHERE table_schema = '\''public'\'' AND table_name IN ('\''telegram_settings'\'','\''telegram_rule_mutes'\'','\''telegram_delivery_logs'\'','\''telegram_alert_sync_outbox'\'')" -U "${POSTGRES_USER:-networksec}" -d "${POSTGRES_DB:-networksec}"' 2>/dev/null || echo "0")
  if [[ "${TG_TABLES}" == "4" ]]; then
    pass "PostgreSQL healthy; migration 010_telegram_control_plane.sql & 4 control-plane tables verified"
  else
    fail "PostgreSQL migration 010 recorded but found ${TG_TABLES}/4 Telegram tables"
  fi
else
  fail "PostgreSQL unreachable or migration 010_telegram_control_plane.sql not applied"
fi

# Gate 2: Loki /ready
LOKI_URL="http://${LOKI_BIND_HOST:-127.0.0.1}:${LOKI_PORT:-3100}/ready"
if curl -fsS --max-time 3 "${LOKI_URL}" | grep -qi "ready"; then
  pass "Loki /ready OK (${LOKI_URL})"
else
  fail "Loki /ready failed (${LOKI_URL})"
fi

# Gate 3: Grafana /api/health & NetworkSec /health
GRAFANA_URL="http://${GRAFANA_BIND_HOST:-127.0.0.1}:${GRAFANA_PORT:-3000}/api/health"
GRAFANA_SUBPATH_URL="http://${GRAFANA_BIND_HOST:-127.0.0.1}:${GRAFANA_PORT:-3000}/grafana/api/health"
DASH_URL="http://${BIND_HOST:-127.0.0.1}:${DASHBOARD_PORT:-8000}/health"
if (curl -fsS --max-time 3 "${GRAFANA_SUBPATH_URL}" >/dev/null 2>&1 || curl -fsS --max-time 3 "${GRAFANA_URL}" >/dev/null 2>&1) \
  && curl -fsS --max-time 3 "${DASH_URL}" >/dev/null 2>&1; then
  pass "Grafana & NetworkSec (${DASH_URL}) healthy"
else
  fail "Grafana or NetworkSec /health unreachable"
fi

# Gate 4: Port 5514 TCP/UDP listening & processor heartbeat
SYSLOG_PORT="${SYSLOG_UDP_PORT:-5514}"
if ss -lntu 2>/dev/null | grep -q ":${SYSLOG_PORT}\b" && docker compose exec -T processor python -m app.processor.healthcheck >/dev/null 2>&1; then
  pass "Syslog port ${SYSLOG_PORT} TCP/UDP listening & processor heartbeat healthy"
else
  fail "Syslog port ${SYSLOG_PORT} not listening or processor healthcheck failed"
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
else
  warn "GNS3 reachability ${REACHABLE}/${TOTAL_IPS} (unreachable:${UNREACHABLE_LIST})"
fi

# Gate 6: Telegram getMe (redact token strictly)
if [[ -n "${TELEGRAM_BOT_TOKEN:-}" ]]; then
  TG_ME="$(curl -fsS --max-time 4 "https://api.telegram.org/bot${TELEGRAM_BOT_TOKEN}/getMe" 2>/dev/null || true)"
  if echo "${TG_ME}" | grep -q '"ok":true'; then
    BOT_USER="$(echo "${TG_ME}" | python3 -c 'import json,sys; d=json.load(sys.stdin); print(d.get("result",{}).get("username","unknown"))' 2>/dev/null || echo "verified")"
    pass "Telegram getMe OK (@${BOT_USER})"
  else
    fail "Telegram getMe failed (check TELEGRAM_BOT_TOKEN or network)"
  fi
else
  warn "TELEGRAM_BOT_TOKEN empty in .env (simulated/offline mode)"
fi

# Gate 7: Host RAM & Swap headroom
if [[ -r /proc/meminfo ]]; then
  MEM_AVAIL_MB="$(awk '/^MemAvailable:/ {printf "%d", $2/1024}' /proc/meminfo)"
  SWAP_TOTAL_MB="$(awk '/^SwapTotal:/ {printf "%d", $2/1024}' /proc/meminfo)"
  if [[ "${MEM_AVAIL_MB:-0}" -ge 1024 && "${SWAP_TOTAL_MB:-0}" -gt 0 ]]; then
    pass "Memory headroom OK (MemAvailable=${MEM_AVAIL_MB} MiB, SwapTotal=${SWAP_TOTAL_MB} MiB)"
  else
    warn "Low memory/swap headroom (MemAvailable=${MEM_AVAIL_MB:-0} MiB, SwapTotal=${SWAP_TOTAL_MB:-0} MiB)"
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
