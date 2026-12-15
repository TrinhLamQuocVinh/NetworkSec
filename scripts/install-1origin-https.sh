#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${PROJECT_DIR}"

DOMAIN="${NEM_DOMAIN:-nem.vnpt-lab.local}"
LAN_IP=""
ALLOW_UFW="false"

detect_lan_ip() {
  local ip
  ip="$(ip -4 route get 1.1.1.1 2>/dev/null | awk '{for (i=1; i<=NF; i++) if ($i=="src") {print $(i+1); exit}}' || true)"
  if [[ -z "${ip}" ]] && command -v hostname >/dev/null 2>&1; then
    ip="$(hostname -I 2>/dev/null | awk '{print $1}' || true)"
  fi
  printf '%s\n' "${ip}"
}

usage() {
  cat <<'EOF'
Usage: ./scripts/install-1origin-https.sh [options]

Installs Caddy + mkcert certificates, configures /etc/caddy/Caddyfile and /etc/hosts,
starts caddy.service for 1-Origin HTTPS (https://nem.vnpt-lab.local), and verifies Gate 8.

IMPORTANT: Run as your normal Ubuntu user (do NOT prefix the command with sudo) so that
`mkcert -install` installs the root CA into both the system store and your browser NSS DB.

Options:
  --lan-ip <IP>   LAN IPv4 address added as a TLS SAN (default: auto-detected primary IPv4)
  --allow-ufw     If UFW is active, allow 80/tcp and 443/tcp for LAN demo clients
  -h, --help      Show this help message
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --lan-ip)
      if [[ $# -lt 2 || -z "${2:-}" ]]; then
        echo "[FAIL] --lan-ip requires an IPv4 address argument." >&2
        exit 2
      fi
      LAN_IP="$2"
      shift 2
      ;;
    --allow-ufw)
      ALLOW_UFW="true"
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

if [[ "${EUID}" -eq 0 ]]; then
  echo "[FAIL] Do not run this script with sudo or as root." >&2
  echo "Run as your normal user so mkcert updates both the system store and ~/.pki/nssdb:" >&2
  echo "  cd ${PROJECT_DIR} && ./scripts/install-1origin-https.sh" >&2
  exit 1
fi

if [[ -z "${LAN_IP}" ]]; then
  LAN_IP="$(detect_lan_ip)"
fi

if [[ -z "${LAN_IP}" ]]; then
  echo "[FAIL] Could not auto-detect LAN IPv4 address. Pass --lan-ip <IP>." >&2
  exit 2
fi

if ! [[ "${LAN_IP}" =~ ^([0-9]{1,3}\.){3}[0-9]{1,3}$ ]]; then
  echo "[FAIL] Invalid IPv4 address for --lan-ip: ${LAN_IP}" >&2
  exit 2
fi

echo "[INFO] Target domain: https://${DOMAIN} (LAN SAN IP: ${LAN_IP})"
echo "[INFO] Requesting sudo credentials..."
sudo -v

if ! command -v caddy >/dev/null 2>&1 || ! command -v mkcert >/dev/null 2>&1 || ! command -v certutil >/dev/null 2>&1; then
  echo "[INFO] Installing caddy, mkcert, and libnss3-tools..."
  sudo apt-get update
  sudo apt-get install -y caddy mkcert libnss3-tools
else
  echo "[PASS] caddy, mkcert, and certutil already installed"
fi

echo "[INFO] Generating and trusting mkcert certificate for ${DOMAIN}..."
"${PROJECT_DIR}/infra/caddy/setup_mkcert_ubuntu.sh" --install-system "${LAN_IP}"

if getent group caddy >/dev/null 2>&1; then
  sudo chown root:caddy /etc/caddy/certs "/etc/caddy/certs/${DOMAIN}.pem" "/etc/caddy/certs/${DOMAIN}-key.pem"
  sudo chmod 755 /etc/caddy/certs
  sudo chmod 644 "/etc/caddy/certs/${DOMAIN}.pem"
  sudo chmod 640 "/etc/caddy/certs/${DOMAIN}-key.pem"
  if id caddy >/dev/null 2>&1; then
    sudo -u caddy test -r "/etc/caddy/certs/${DOMAIN}-key.pem"
  fi
  echo "[PASS] Set /etc/caddy/certs permissions for caddy service account"
fi

SRC_CADDYFILE="${PROJECT_DIR}/infra/caddy/Caddyfile"
DST_CADDYFILE="/etc/caddy/Caddyfile"
if sudo test -f "${DST_CADDYFILE}" && ! sudo cmp -s "${SRC_CADDYFILE}" "${DST_CADDYFILE}"; then
  BACKUP_CADDYFILE="/etc/caddy/Caddyfile.bak.$(date +%Y%m%d%H%M%S)"
  sudo cp -a "${DST_CADDYFILE}" "${BACKUP_CADDYFILE}"
  echo "[INFO] Backed up existing Caddyfile to ${BACKUP_CADDYFILE}"
fi

sudo install -m 644 "${SRC_CADDYFILE}" "${DST_CADDYFILE}"
sudo caddy validate --config "${DST_CADDYFILE}" --adapter caddyfile
echo "[PASS] Validated /etc/caddy/Caddyfile"

if ! grep -Eq "^[[:space:]]*[^#[:space:]].*[[:space:]]${DOMAIN//./\\.}([[:space:]]|$)" /etc/hosts; then
  printf '127.0.0.1 %s\n' "${DOMAIN}" | sudo tee -a /etc/hosts >/dev/null
  echo "[PASS] Added '127.0.0.1 ${DOMAIN}' to /etc/hosts"
else
  echo "[PASS] /etc/hosts already contains ${DOMAIN}"
fi

if [[ "${ALLOW_UFW}" == "true" ]]; then
  if command -v ufw >/dev/null 2>&1 && sudo ufw status 2>/dev/null | grep -q '^Status: active'; then
    sudo ufw allow 80/tcp >/dev/null
    sudo ufw allow 443/tcp >/dev/null
    echo "[PASS] Allowed 80/tcp and 443/tcp in UFW"
  else
    echo "[INFO] UFW is not active; skipped UFW rule updates"
  fi
fi

sudo systemctl enable --now caddy.service
sudo systemctl restart caddy.service
sleep 1
systemctl is-active --quiet caddy.service
echo "[PASS] caddy.service is active"

echo "[INFO] Verifying live 1-Origin HTTPS endpoints without -k..."
curl -fsS --max-time 5 "https://${DOMAIN}/manifest.webmanifest" >/dev/null
curl -fsS --max-time 5 "https://${DOMAIN}/sw.js" >/dev/null
curl -fsS --max-time 5 "https://${DOMAIN}/grafana/api/health" >/dev/null
curl -fsS --max-time 5 "https://${DOMAIN}/login" >/dev/null

API_TOKEN=""
if [[ -f "${PROJECT_DIR}/.env" ]]; then
  API_TOKEN="$(
    set -a
    # shellcheck disable=SC1091
    source "${PROJECT_DIR}/.env"
    set +a
    printf '%s' "${API_BEARER_TOKEN:-}"
  )"
fi

if [[ -n "${API_TOKEN}" ]]; then
  curl -fsS --max-time 5 -H "Authorization: Bearer ${API_TOKEN}" "https://${DOMAIN}/api/v1/storage/health" >/dev/null
  unset API_TOKEN
else
  API_CODE="$(curl -sS -o /dev/null -w '%{http_code}' --max-time 5 "https://${DOMAIN}/api/v1/storage/health")"
  if [[ "${API_CODE}" != "200" && "${API_CODE}" != "401" ]]; then
    echo "[FAIL] Unexpected status ${API_CODE} from https://${DOMAIN}/api/v1/storage/health" >&2
    exit 1
  fi
fi
echo "[PASS] Verified HTTPS endpoints (login, manifest, sw.js, Grafana, and /api/v1)"

echo ""
"${PROJECT_DIR}/scripts/preflight_check.sh"

echo ""
echo "=== 1-Origin HTTPS Ready ==="
echo "Local Ubuntu URL: https://${DOMAIN}/login"
echo "For LAN presenter laptops/phones (optional):"
echo "  - Trust Root CA: ${PROJECT_DIR}/infra/caddy/certs/rootCA.crt"
echo "  - Map DNS/hosts: ${LAN_IP} ${DOMAIN}"
