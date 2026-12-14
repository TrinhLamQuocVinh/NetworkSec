#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CERT_DIR="${SCRIPT_DIR}/certs"
DOMAIN="${NEM_DOMAIN:-nem.vnpt-lab.local}"
INSTALL_SYSTEM=false
LAN_IP=""

for arg in "$@"; do
  case "${arg}" in
    --install-system)
      INSTALL_SYSTEM=true
      ;;
    *)
      if [[ -z "${LAN_IP}" ]]; then
        LAN_IP="${arg}"
      fi
      ;;
  esac
done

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
cp "${CAROOT_DIR}/rootCA.pem" "${CERT_DIR}/rootCA.crt"
chmod 644 "${CERT_DIR}/rootCA.crt"

if [[ "${INSTALL_SYSTEM}" == "true" ]]; then
  sudo install -d -m 755 /etc/caddy/certs
  sudo install -m 644 "${CERT_DIR}/${DOMAIN}.pem" "/etc/caddy/certs/${DOMAIN}.pem"
  sudo install -m 600 "${CERT_DIR}/${DOMAIN}-key.pem" "/etc/caddy/certs/${DOMAIN}-key.pem"
  echo "[PASS] Installed certificate and key to /etc/caddy/certs/"
fi

echo "[PASS] Generated certificate: ${CERT_DIR}/${DOMAIN}.pem"
echo "Root CA exported for LAN devices: ${CERT_DIR}/rootCA.crt"
echo ""
echo "Next steps:"
echo "  1. Presenter Windows laptop (Admin CMD/PowerShell):"
echo "       certutil -addstore -f \"ROOT\" rootCA.crt"
echo "       Add '<UBUNTU_LAN_IP> ${DOMAIN}' to C:\\Windows\\System32\\drivers\\etc\\hosts"
echo "  2. Mobile devices (iPhone / Android over Wi-Fi):"
echo "       - Install ${CERT_DIR}/rootCA.crt; on iOS also enable Settings > General > About > Certificate Trust Settings."
echo "       - Use router DNS or dnsmasq on Ubuntu: address=/${DOMAIN}/<UBUNTU_LAN_IP>"
echo "  3. Start Caddy on port 443:"
echo "       NEM_CERT_DIR=\"${CERT_DIR}\" sudo -E caddy run --config \"${SCRIPT_DIR}/Caddyfile\""
