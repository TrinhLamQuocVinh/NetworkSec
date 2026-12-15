#!/usr/bin/env bash
# Optional helper for Ubuntu hosts running GNS3 Native KVM (not needed for VMware/VirtualBox/GNS3 VM).
set -euo pipefail

if [[ -r /etc/default/gns3-tap ]]; then
  # shellcheck disable=SC1091
  source /etc/default/gns3-tap
fi

TAP_DEV="${TAP_DEV:-gns3-tap}"
TAP_USER="${TAP_USER:-${SUDO_USER:-}}"
TAP_CIDR="${TAP_CIDR:-192.168.100.1/24}"
LAB_SUBNET="${LAB_SUBNET:-10.10.0.0/16}"
LAB_GATEWAY="${LAB_GATEWAY:-192.168.100.2}"

ACTION="${1:-status}"

require_root() {
  if [[ "${EUID}" -ne 0 ]]; then
    echo "Error: '${ACTION}' requires root privileges (use sudo)." >&2
    exit 1
  fi
}

case "${ACTION}" in
  up)
    require_root
    if [[ -z "${TAP_USER}" ]]; then
      echo "Error: TAP_USER is not set. Configure TAP_USER=<linux-user> in /etc/default/gns3-tap or pass TAP_USER=<user>." >&2
      exit 1
    fi
    if ! id "${TAP_USER}" >/dev/null 2>&1; then
      echo "Error: Linux user '${TAP_USER}' does not exist." >&2
      exit 1
    fi
    if ! ip link show "${TAP_DEV}" >/dev/null 2>&1; then
      ip tuntap add dev "${TAP_DEV}" mode tap user "${TAP_USER}"
    fi
    ip addr replace "${TAP_CIDR}" dev "${TAP_DEV}"
    ip link set dev "${TAP_DEV}" up
    ip route replace "${LAB_SUBNET}" via "${LAB_GATEWAY}" dev "${TAP_DEV}" onlink
    ;;
  down)
    require_root
    ip route del "${LAB_SUBNET}" via "${LAB_GATEWAY}" dev "${TAP_DEV}" 2>/dev/null || true
    ip link set dev "${TAP_DEV}" down 2>/dev/null || true
    ip tuntap del dev "${TAP_DEV}" mode tap 2>/dev/null || true
    ;;
  status)
    if ! ip link show "${TAP_DEV}" >/dev/null 2>&1; then
      echo "${TAP_DEV}: missing" >&2
      exit 1
    fi
    ip -br addr show "${TAP_DEV}"
    ip route show "${LAB_SUBNET}" || true
    ;;
  *)
    echo "Usage: $0 <up|down|status>" >&2
    exit 2
    ;;
esac
