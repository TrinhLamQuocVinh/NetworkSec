#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
SYSTEMD_SRC="${PROJECT_DIR}/infra/systemd"

FORCE_DEFAULTS="false"

usage() {
  cat <<'EOF'
Usage: sudo ./scripts/install-gns3-tap-systemd.sh [--force-defaults] [-h|--help]

Optional setup for Ubuntu hosts running GNS3 Native KVM (not needed on
VMware/VirtualBox VMs or GNS3 VM deployments).

Installs the persistent gns3-tap systemd unit, helper script, /etc/default/gns3-tap,
and NetworkManager unmanaged drop-in, then enables and starts gns3-tap.service.

Optional environment overrides:
  TAP_USER     Non-root Linux user owning the TAP interface (defaults to SUDO_USER)
  TAP_DEV      TAP interface name (default: gns3-tap)
  TAP_CIDR     TAP interface IPv4 CIDR (default: 192.168.100.1/24)
  LAB_SUBNET   Lab subnet routed via TAP (default: 10.10.0.0/16)
  LAB_GATEWAY  Lab gateway IP on the TAP segment (default: 192.168.100.2)
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --force-defaults)
      FORCE_DEFAULTS="true"
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown argument: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

if [[ "${EUID}" -ne 0 ]]; then
  echo "Please run with sudo: sudo ./scripts/install-gns3-tap-systemd.sh" >&2
  exit 1
fi

TAP_USER="${TAP_USER:-${SUDO_USER:-}}"
if [[ -z "${TAP_USER}" || "${TAP_USER}" == "root" ]]; then
  echo "Error: Could not determine a non-root TAP_USER. Run with sudo from a regular user or pass TAP_USER=<linux-user>." >&2
  exit 1
fi
if ! id "${TAP_USER}" >/dev/null 2>&1; then
  echo "Error: Linux user '${TAP_USER}' does not exist." >&2
  exit 1
fi

TAP_DEV="${TAP_DEV:-gns3-tap}"
TAP_CIDR="${TAP_CIDR:-192.168.100.1/24}"
LAB_SUBNET="${LAB_SUBNET:-10.10.0.0/16}"
LAB_GATEWAY="${LAB_GATEWAY:-192.168.100.2}"

install -d -m 0755 /usr/local/sbin
install -m 0755 "${SYSTEMD_SRC}/gns3-tap-setup.sh" /usr/local/sbin/gns3-tap-setup.sh
install -m 0644 "${SYSTEMD_SRC}/gns3-tap.service" /etc/systemd/system/gns3-tap.service

if [[ -d /etc/NetworkManager/conf.d ]]; then
  install -m 0644 "${SYSTEMD_SRC}/99-gns3-tap-unmanaged.conf" /etc/NetworkManager/conf.d/99-gns3-tap-unmanaged.conf
  systemctl reload NetworkManager 2>/dev/null || true
fi

if [[ "${FORCE_DEFAULTS}" == "true" || ! -f /etc/default/gns3-tap ]]; then
  cat > /etc/default/gns3-tap <<EOF
TAP_DEV=${TAP_DEV}
TAP_USER=${TAP_USER}
TAP_CIDR=${TAP_CIDR}
LAB_SUBNET=${LAB_SUBNET}
LAB_GATEWAY=${LAB_GATEWAY}
EOF
  chmod 0644 /etc/default/gns3-tap
fi

systemctl daemon-reload
systemctl enable --now gns3-tap.service

systemctl is-active --quiet gns3-tap.service
/usr/local/sbin/gns3-tap-setup.sh status
echo "[PASS] gns3-tap.service installed, enabled, and active."
