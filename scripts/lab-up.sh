#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${PROJECT_DIR}"

ONE_ORIGIN="false"
WITH_BOT="false"
WITH_TAP="false"
NO_BUILD="false"
SKIP_PREFLIGHT="false"
STRICT_GNS3="false"

usage() {
  cat <<'EOF'
Usage: ./scripts/lab-up.sh [options]

Starts the NetworkSec lab stack safely after verifying SYSLOG_BIND_HOST is active
(optionally bringing up gns3-tap on Native KVM hosts), then runs scripts/preflight_check.sh.

Options:
  --1origin          Include compose.1origin.yaml overlay
  --with-bot         Also start the Telegram bot (--profile notifications)
  --with-tap         Attempt to start gns3-tap when SYSLOG_BIND_HOST is missing (Native KVM)
  --no-build         Skip Docker image build (passes no --build flag)
  --skip-preflight   Do not run scripts/preflight_check.sh after startup
  --strict-gns3      Pass --strict-gns3 to preflight_check.sh
  -h, --help         Show this help message
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --1origin) ONE_ORIGIN="true"; shift ;;
    --with-bot) WITH_BOT="true"; shift ;;
    --with-tap) WITH_TAP="true"; shift ;;
    --no-build) NO_BUILD="true"; shift ;;
    --skip-preflight) SKIP_PREFLIGHT="true"; shift ;;
    --strict-gns3) STRICT_GNS3="true"; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
done

if [[ ! -f ".env" ]]; then
  echo "[FAIL] Missing .env in ${PROJECT_DIR}. Copy .env.example or infra/caddy/ubuntu-1origin.env.example first." >&2
  exit 1
fi

ENV_MODE="$(stat -c '%a' .env 2>/dev/null || echo "")"
if [[ -n "${ENV_MODE}" && "${ENV_MODE}" != "600" ]]; then
  echo "[WARN] .env permissions are ${ENV_MODE}; recommended mode is 0600 (chmod 600 .env)." >&2
fi

set -a
# shellcheck disable=SC1091
source .env
set +a

SYSLOG_BIND_HOST="${SYSLOG_BIND_HOST:-127.0.0.1}"

TAP_CIDR_CFG="192.168.100.1/24"
if [[ -r /etc/default/gns3-tap ]]; then
  TAP_CIDR_FROM_CFG="$(
    set -a
    # shellcheck disable=SC1091
    source /etc/default/gns3-tap
    set +a
    printf '%s' "${TAP_CIDR:-}"
  )"
  if [[ -n "${TAP_CIDR_FROM_CFG}" ]]; then
    TAP_CIDR_CFG="${TAP_CIDR_FROM_CFG}"
  fi
fi
TAP_IP="${TAP_CIDR_CFG%%/*}"

has_bind_ip() {
  ip -o -4 addr show 2>/dev/null | awk '{print $4}' | cut -d/ -f1 | grep -Fxq "${SYSLOG_BIND_HOST}"
}

has_gns3_tap_service() {
  systemctl list-unit-files gns3-tap.service 2>/dev/null | grep -q '^gns3-tap\.service'
}

case "${SYSLOG_BIND_HOST}" in
  127.0.0.1|0.0.0.0|::1|::)
    ;;
  *)
    if ! has_bind_ip; then
      if [[ "${WITH_TAP}" == "true" || "${SYSLOG_BIND_HOST}" == "${TAP_IP}" ]] || has_gns3_tap_service; then
        echo "[INFO] SYSLOG_BIND_HOST=${SYSLOG_BIND_HOST} is not active yet; attempting to bring up gns3-tap..."
        if [[ "${EUID}" -eq 0 ]]; then
          if has_gns3_tap_service; then
            systemctl start gns3-tap.service
          else
            "${PROJECT_DIR}/infra/systemd/gns3-tap-setup.sh" up
          fi
        elif sudo -n true 2>/dev/null || [[ -t 0 ]]; then
          if has_gns3_tap_service; then
            sudo systemctl start gns3-tap.service
          else
            sudo "${PROJECT_DIR}/infra/systemd/gns3-tap-setup.sh" up
          fi
        else
          echo "[FAIL] SYSLOG_BIND_HOST=${SYSLOG_BIND_HOST} is missing and non-interactive sudo is unavailable." >&2
          echo "Run once in your terminal: sudo ./scripts/install-gns3-tap-systemd.sh" >&2
          exit 1
        fi
      fi
    fi

    if ! has_bind_ip; then
      echo "[FAIL] SYSLOG_BIND_HOST=${SYSLOG_BIND_HOST} is not assigned on any host interface." >&2
      if command -v ip >/dev/null 2>&1; then
        echo "Active host IPv4 addresses:" >&2
        ip -br -4 addr show >&2 || true
      fi
      echo "On VMware/VirtualBox VMs: ensure your virtual lab NIC has ${SYSLOG_BIND_HOST} assigned or update SYSLOG_BIND_HOST in .env." >&2
      echo "On Native KVM hosts using gns3-tap: run 'sudo ./scripts/install-gns3-tap-systemd.sh' or pass '--with-tap'." >&2
      exit 1
    fi
    ;;
esac

COMPOSE_ARGS=(-f compose.yaml)
if [[ "${ONE_ORIGIN}" == "true" ]]; then
  COMPOSE_ARGS+=(-f compose.1origin.yaml)
fi

docker compose "${COMPOSE_ARGS[@]}" config --quiet

SERVICES=(postgres loki rsyslog processor dashboard grafana)
PROFILE_ARGS=()
if [[ "${WITH_BOT}" == "true" ]]; then
  PROFILE_ARGS=(--profile notifications)
  SERVICES+=(bot)
fi

UP_ARGS=(up -d --wait --wait-timeout 180)
if [[ "${NO_BUILD}" != "true" ]]; then
  UP_ARGS+=(--build)
fi

docker compose "${COMPOSE_ARGS[@]}" "${PROFILE_ARGS[@]}" "${UP_ARGS[@]}" "${SERVICES[@]}"
docker compose "${COMPOSE_ARGS[@]}" ps

if command -v ss >/dev/null 2>&1; then
  echo "=== Syslog Socket Status ==="
  ss -lntu | grep -E ":(${SYSLOG_TCP_PORT:-5514}|${SYSLOG_UDP_PORT:-5514})\b" || true
fi

if [[ "${SKIP_PREFLIGHT}" != "true" ]]; then
  PREFLIGHT_ARGS=()
  if [[ "${STRICT_GNS3}" == "true" ]]; then
    PREFLIGHT_ARGS+=(--strict-gns3)
  fi
  "${SCRIPT_DIR}/preflight_check.sh" "${PREFLIGHT_ARGS[@]}"
fi
