#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${PROJECT_DIR}"

DOMAIN="${NEM_DOMAIN:-nem.vnpt-lab.local}"
LAN_IP=""
SUBNET=""
CA_PORT="8888"
ACTION="install"
SERVICE_NAME="nem-lan-dns.service"
SERVICE_FILE="/etc/systemd/system/${SERVICE_NAME}"
DNSMASQ_BIN="/usr/sbin/dnsmasq"

run_root() {
  if [[ "${EUID}" -eq 0 ]]; then
    "$@"
  else
    sudo "$@"
  fi
}

detect_lan_ip() {
  local ip
  ip="$(ip -4 route get 1.1.1.1 2>/dev/null | awk '{for (i=1; i<=NF; i++) if ($i=="src") {print $(i+1); exit}}' || true)"
  if [[ -z "${ip}" ]] && command -v hostname >/dev/null 2>&1; then
    ip="$(hostname -I 2>/dev/null | awk '{print $1}' || true)"
  fi
  printf '%s\n' "${ip}"
}

detect_subnet_for_ip() {
  local target_ip="$1"
  local cidr=""
  cidr="$(ip -4 -o addr show 2>/dev/null | awk -v ip="${target_ip}" '$4 ~ ("^" ip "/") {print $4; exit}' || true)"
  if [[ -z "${cidr}" ]]; then
    cidr="${target_ip}/24"
  fi
  python3 -c 'import ipaddress, sys; print(str(ipaddress.ip_interface(sys.argv[1]).network))' "${cidr}"
}

usage() {
  cat <<'EOF'
Usage: ./scripts/setup-lan-dns.sh [options]

Sets up a lightweight LAN DNS server (`nem-lan-dns.service` via `/usr/sbin/dnsmasq`)
bound exclusively to the Ubuntu LAN IP so mobile/LAN clients resolve `nem.vnpt-lab.local`,
without conflicting with `systemd-resolved` (127.0.0.53:53).

Also provides `--serve-ca` to temporarily serve ONLY `infra/caddy/certs/rootCA.crt`
over HTTP for easy download on iPhone/Android (never exposes private keys).

Options:
  --lan-ip <IP>     Ubuntu LAN IPv4 address (default: auto-detected primary IPv4)
  --domain <HOST>   Domain to resolve to LAN IP (default: nem.vnpt-lab.local)
  --subnet <CIDR>   LAN subnet allowed in UFW (default: auto-detected, e.g. 192.168.1.0/24)
  --port <PORT>     TCP port for --serve-ca (default: 8888)
  --serve-ca        Serve ONLY rootCA.crt until Ctrl+C (auto-cleans temporary UFW rule)
  --stop            Stop and disable nem-lan-dns.service
  -h, --help        Show this help message
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --lan-ip)
      [[ $# -ge 2 && -n "${2:-}" ]] || { echo "[FAIL] --lan-ip requires a value." >&2; exit 2; }
      LAN_IP="$2"
      shift 2
      ;;
    --domain)
      [[ $# -ge 2 && -n "${2:-}" ]] || { echo "[FAIL] --domain requires a value." >&2; exit 2; }
      DOMAIN="$2"
      shift 2
      ;;
    --subnet)
      [[ $# -ge 2 && -n "${2:-}" ]] || { echo "[FAIL] --subnet requires a value." >&2; exit 2; }
      SUBNET="$2"
      shift 2
      ;;
    --port)
      [[ $# -ge 2 && -n "${2:-}" ]] || { echo "[FAIL] --port requires a port number." >&2; exit 2; }
      CA_PORT="$2"
      shift 2
      ;;
    --serve-ca)
      ACTION="serve-ca"
      shift
      ;;
    --stop)
      ACTION="stop"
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

if [[ -z "${LAN_IP}" ]]; then
  LAN_IP="$(detect_lan_ip)"
fi
if [[ -z "${LAN_IP}" ]]; then
  echo "[FAIL] Could not auto-detect LAN IPv4 address. Pass --lan-ip <IP>." >&2
  exit 2
fi
if ! [[ "${LAN_IP}" =~ ^([0-9]{1,3}\.){3}[0-9]{1,3}$ ]]; then
  echo "[FAIL] Invalid IPv4 address: ${LAN_IP}" >&2
  exit 2
fi

if [[ -z "${SUBNET}" ]]; then
  SUBNET="$(detect_subnet_for_ip "${LAN_IP}")"
fi

if ! [[ "${CA_PORT}" =~ ^[0-9]+$ ]] || [[ "${CA_PORT}" -lt 1 || "${CA_PORT}" -gt 65535 ]]; then
  echo "[FAIL] Invalid port number: ${CA_PORT}" >&2
  exit 2
fi

if [[ "${ACTION}" == "stop" ]]; then
  if [[ "${EUID}" -ne 0 ]]; then sudo -v; fi
  if systemctl list-unit-files "${SERVICE_NAME}" 2>/dev/null | grep -q "^${SERVICE_NAME}"; then
    run_root systemctl disable --now "${SERVICE_NAME}" || true
    echo "[PASS] Stopped and disabled ${SERVICE_NAME}"
  else
    echo "[INFO] ${SERVICE_NAME} is not installed."
  fi
  exit 0
fi

if [[ "${ACTION}" == "serve-ca" ]]; then
  CA_FILE="${PROJECT_DIR}/infra/caddy/certs/rootCA.crt"
  if [[ ! -r "${CA_FILE}" ]]; then
    echo "[FAIL] Missing Root CA file: ${CA_FILE}" >&2
    echo "Run ./scripts/install-1origin-https.sh --allow-ufw first." >&2
    exit 1
  fi

  UFW_RULE_ADDED="false"
  cleanup_serve_ca() {
    if [[ "${UFW_RULE_ADDED}" == "true" ]]; then
      echo ""
      echo "[INFO] Removing temporary UFW rule (${CA_PORT}/tcp from ${SUBNET})..."
      run_root ufw delete allow from "${SUBNET}" to any port "${CA_PORT}" proto tcp >/dev/null 2>&1 || true
    fi
  }
  trap cleanup_serve_ca EXIT INT TERM

  if command -v ufw >/dev/null 2>&1; then
    if [[ "${EUID}" -ne 0 ]]; then sudo -v; fi
    if run_root ufw status 2>/dev/null | grep -q '^Status: active'; then
      run_root ufw allow from "${SUBNET}" to any port "${CA_PORT}" proto tcp >/dev/null
      UFW_RULE_ADDED="true"
      echo "[PASS] Temporarily allowed ${CA_PORT}/tcp from ${SUBNET} in UFW"
    fi
  fi

  echo "=== Serving ONLY rootCA.crt / .mobileconfig for LAN devices ==="
  echo "Open in Safari on iPhone: http://${LAN_IP}:${CA_PORT}/ (or /rootCA.mobileconfig)"
  echo "Press Ctrl+C when finished to stop and close port ${CA_PORT}."
  python3 - "${LAN_IP}" "${CA_PORT}" "${CA_FILE}" "${DOMAIN}" <<'PY'
import html
import pathlib
import plistlib
import ssl
import sys
import uuid
from http.server import BaseHTTPRequestHandler, HTTPServer

bind_ip = sys.argv[1]
port = int(sys.argv[2])
ca_pem = pathlib.Path(sys.argv[3]).read_text(encoding="utf-8")
domain = sys.argv[4]
ca_bytes = ca_pem.encode("utf-8")
ca_der = ssl.PEM_cert_to_DER_cert(ca_pem)

root_uuid = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"root-ca.{domain}")).upper()
profile_uuid = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"profile.{domain}")).upper()
mobileconfig_bytes = plistlib.dumps(
    {
        "PayloadContent": [
            {
                "PayloadCertificateFileName": "nem-rootCA.cer",
                "PayloadContent": ca_der,
                "PayloadDescription": f"Root CA for {domain}",
                "PayloadDisplayName": "NEM Lab Root CA (mkcert)",
                "PayloadIdentifier": f"local.vnpt-lab.nem.ca.{root_uuid}",
                "PayloadType": "com.apple.security.root",
                "PayloadUUID": root_uuid,
                "PayloadVersion": 1,
            }
        ],
        "PayloadDescription": f"Cai dat chung chi goc noi bo de truy cap https://{domain}",
        "PayloadDisplayName": "Network Event Management Root CA",
        "PayloadIdentifier": "local.vnpt-lab.nem.profile",
        "PayloadOrganization": "VNPT Lab - Network Event Management",
        "PayloadRemovalDisallowed": False,
        "PayloadType": "Configuration",
        "PayloadUUID": profile_uuid,
        "PayloadVersion": 1,
    },
    fmt=plistlib.FMT_XML,
)

safe_domain = html.escape(domain)
index_html = f"""<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Cai dat Root CA - {safe_domain}</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, sans-serif; max-width: 520px; margin: 24px auto; padding: 0 16px; line-height: 1.5; color: #111827; }}
    .card {{ border: 1px solid #d1d5db; border-radius: 12px; padding: 18px; background: #f9fafb; }}
    .btn {{ display: block; text-align: center; text-decoration: none; padding: 14px 16px; border-radius: 10px; font-weight: 600; margin: 12px 0; }}
    .btn-primary {{ background: #2563eb; color: #fff; }}
    .btn-secondary {{ background: #e5e7eb; color: #111827; }}
    ol {{ padding-left: 20px; }}
    li {{ margin-bottom: 8px; }}
    code {{ background: #e5e7eb; padding: 2px 5px; border-radius: 4px; }}
  </style>
</head>
<body>
  <div class="card">
    <h2>Network Event Management</h2>
    <p>Cai chung chi goc de mo <code>https://{safe_domain}</code> tren iPhone:</p>
    <a class="btn btn-primary" href="/rootCA.mobileconfig">Tai Ho so cho iPhone (Safari)</a>
    <a class="btn btn-secondary" href="/rootCA.crt">Tai rootCA.crt (Android / Windows)</a>
    <ol>
      <li>Bam <b>Tai Ho so cho iPhone (Safari)</b> va chon <b>Cho phep (Allow)</b>.</li>
      <li>Mo <b>Cai dat</b> &rarr; <b>Da tai ve ho so</b> (Profile Downloaded) &rarr; bam <b>Cai dat (Install)</b>.</li>
      <li>Vao <b>Cai dat &rarr; Cai dat chung &rarr; Gioi thieu &rarr; Cai dat tin cay chung chi</b> (About &rarr; Certificate Trust Settings) &rarr; bat tin cay hoan toan.</li>
      <li>Mo lai Safari: <a href="https://{safe_domain}/login">https://{safe_domain}/login</a></li>
    </ol>
  </div>
</body>
</html>
""".encode("utf-8")


class RootCAHandler(BaseHTTPRequestHandler):
    def _send_bytes(self, content_type: str, body: bytes) -> None:
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0]
        if path == "/":
            self._send_bytes("text/html; charset=utf-8", index_html)
            return
        if path == "/rootCA.mobileconfig":
            self._send_bytes("application/x-apple-aspen-config", mobileconfig_bytes)
            return
        if path == "/rootCA.cer":
            self._send_bytes("application/x-x509-ca-cert", ca_der)
            return
        if path == "/rootCA.crt":
            self._send_bytes("application/x-x509-ca-cert", ca_bytes)
            return
        self.send_error(404, "Not Found")

    def log_message(self, format: str, *args: object) -> None:
        print(f"[CA-HTTP] {self.address_string()} - {format % args}", flush=True)


server = HTTPServer((bind_ip, port), RootCAHandler)
try:
    server.serve_forever()
except KeyboardInterrupt:
    pass
finally:
    server.server_close()
PY
  exit 0
fi

# Default action: install/enable/start nem-lan-dns.service
if [[ ! -x "${DNSMASQ_BIN}" ]]; then
  echo "[FAIL] ${DNSMASQ_BIN} not found." >&2
  exit 1
fi

if [[ "${EUID}" -ne 0 ]]; then
  echo "[INFO] Requesting sudo credentials..."
  sudo -v
fi

DNSMASQ_ARGS=(
  --conf-file=/dev/null
  --bind-interfaces
  --listen-address="${LAN_IP}"
  --port=53
  --no-hosts
  --no-resolv
  --server=1.1.1.1
  --server=8.8.8.8
  --address="/${DOMAIN}/${LAN_IP}"
)

"${DNSMASQ_BIN}" --test "${DNSMASQ_ARGS[@]}"

UNIT_CONTENT="[Unit]
Description=Network Event Management LAN DNS (dnsmasq on ${LAN_IP}:53)
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
ExecStart=${DNSMASQ_BIN} --keep-in-foreground ${DNSMASQ_ARGS[*]}
Restart=on-failure
RestartSec=3

[Install]
WantedBy=multi-user.target
"

printf '%s' "${UNIT_CONTENT}" | run_root tee "${SERVICE_FILE}" >/dev/null
run_root chmod 644 "${SERVICE_FILE}"
run_root systemctl daemon-reload
run_root systemctl enable --now "${SERVICE_NAME}"
run_root systemctl restart "${SERVICE_NAME}"
sleep 1

if ! systemctl is-active --quiet "${SERVICE_NAME}"; then
  echo "[FAIL] ${SERVICE_NAME} failed to start. Check: sudo journalctl -u ${SERVICE_NAME} -n 30" >&2
  exit 1
fi
echo "[PASS] ${SERVICE_NAME} is active (${LAN_IP}:53 -> ${DOMAIN})"

if command -v ufw >/dev/null 2>&1 && run_root ufw status 2>/dev/null | grep -q '^Status: active'; then
  run_root ufw allow from "${SUBNET}" to any port 53 proto udp >/dev/null
  run_root ufw allow from "${SUBNET}" to any port 53 proto tcp >/dev/null
  echo "[PASS] Allowed DNS 53/udp and 53/tcp from ${SUBNET} in UFW"
fi

RESOLVED_IP=""
if command -v dig >/dev/null 2>&1; then
  RESOLVED_IP="$(dig +short +time=2 +tries=1 "@${LAN_IP}" "${DOMAIN}" | tail -n 1 || true)"
elif command -v nslookup >/dev/null 2>&1; then
  RESOLVED_IP="$(nslookup "${DOMAIN}" "${LAN_IP}" 2>/dev/null | awk '/^Address: / {print $2}' | tail -n 1 || true)"
fi

if [[ "${RESOLVED_IP}" == "${LAN_IP}" ]]; then
  echo "[PASS] Verified live DNS query: ${DOMAIN} @${LAN_IP} -> ${RESOLVED_IP}"
else
  echo "[FAIL] DNS query check returned '${RESOLVED_IP:-empty}' (expected '${LAN_IP}')" >&2
  exit 1
fi

echo ""
echo "=== iPhone Setup Steps ==="
echo "1. Wi-Fi -> tap (i) -> Configure DNS -> Manual -> remove old entries, add ONLY: ${LAN_IP} -> Save"
echo "2. Run on Ubuntu: ./scripts/setup-lan-dns.sh --serve-ca"
echo "3. Open Safari on iPhone: http://${LAN_IP}:${CA_PORT}/ -> tap 'Tai Ho so cho iPhone' -> Allow"
echo "4. Settings -> Profile Downloaded -> Install; then General -> About -> Certificate Trust Settings -> enable mkcert"
echo "5. Open in Safari: https://${DOMAIN}/login"
