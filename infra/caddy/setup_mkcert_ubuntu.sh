#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CERT_DIR="${SCRIPT_DIR}/certs"
DOMAIN="${SOC_DOMAIN:-soc.vnpt-lab.local}"
LAN_IP="${1:-}"

if ! command -v mkcert >/dev/null 2>&1; then
  echo "[FAIL] mkcert not found. Install on Ubuntu: sudo apt install -y libnss3-tools mkcert" >&2
  exit 1
fi

mkdir -p "${CERT_DIR}"
mkcert -install

SAN_ARGS=("${DOMAIN}" "localhost" "127.0.0.1" "::1")
if [[ -n "${LAN_IP}" ]]; then
  SAN_ARGS+=("${LAN_IP}")
fi

mkcert \
  -cert-file "${CERT_DIR}/${DOMAIN}.pem" \
  -key-file "${CERT_DIR}/${DOMAIN}-key.pem" \
  "${SAN_ARGS[@]}"

chmod 600 "${CERT_DIR}/${DOMAIN}-key.pem"
chmod 644 "${CERT_DIR}/${DOMAIN}.pem"

CAROOT_DIR="$(mkcert -CAROOT)"
echo "[PASS] Generated certificate: ${CERT_DIR}/${DOMAIN}.pem"
echo "Root CA location: ${CAROOT_DIR}/rootCA.pem"
echo "Next on presenter laptop & mobile:"
echo "  1. Copy ${CAROOT_DIR}/rootCA.pem and trust it in OS/browser CA store."
echo "  2. Map '<UBUNTU_LAN_IP> ${DOMAIN}' in /etc/hosts (or C:\\Windows\\System32\\drivers\\etc\\hosts)."
echo "  3. Start Caddy: caddy run --config ${SCRIPT_DIR}/Caddyfile"
