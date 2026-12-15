#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${PROJECT_DIR}"

ONE_ORIGIN="false"
WITH_TAP="false"

usage() {
  cat <<'EOF'
Usage: ./scripts/lab-down.sh [options]

Stops the NetworkSec Docker Compose stack without deleting persistent data volumes.
Keeps gns3-tap up by default so GNS3 topologies remain intact.

Options:
  --1origin    Include compose.1origin.yaml overlay
  --with-tap   Also tear down gns3-tap (stops gns3-tap.service or runs gns3-tap-setup.sh down)
  -h, --help   Show this help message
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --1origin) ONE_ORIGIN="true"; shift ;;
    --with-tap) WITH_TAP="true"; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown argument: $1" >&2; usage >&2; exit 2 ;;
  esac
done

COMPOSE_ARGS=(-f compose.yaml)
if [[ "${ONE_ORIGIN}" == "true" ]]; then
  COMPOSE_ARGS+=(-f compose.1origin.yaml)
fi

docker compose "${COMPOSE_ARGS[@]}" --profile notifications --profile mock --profile syslog-tools down

if [[ "${WITH_TAP}" == "true" ]]; then
  if [[ "${EUID}" -eq 0 ]]; then
    if systemctl list-unit-files gns3-tap.service 2>/dev/null | grep -q '^gns3-tap\.service'; then
      systemctl stop gns3-tap.service
    else
      "${PROJECT_DIR}/infra/systemd/gns3-tap-setup.sh" down
    fi
  elif sudo -n true 2>/dev/null || [[ -t 0 ]]; then
    if systemctl list-unit-files gns3-tap.service 2>/dev/null | grep -q '^gns3-tap\.service'; then
      sudo systemctl stop gns3-tap.service
    else
      sudo "${PROJECT_DIR}/infra/systemd/gns3-tap-setup.sh" down
    fi
  else
    echo "[WARN] Could not stop gns3-tap without sudo privileges." >&2
    exit 1
  fi
fi
