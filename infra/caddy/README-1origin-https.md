# 1-Origin HTTPS Deployment (`https://nem.vnpt-lab.local`)

Gom toan bo giao dien `redesign` (`/`), `NetworkSec` Operational API (`/api/v1/*`) va Grafana (`/grafana/*`) ve cung mot origin HTTPS cong 443 bang `Caddy` (hoac `Nginx`) + chung chi noi bo `mkcert`. Cau hinh nay mo khoa **WebAuthn Passkey**, **PWA Service Worker (`Install App`)**, `AUTH_COOKIE_SECURE=true`, va `SESSION_HTTPS_ONLY=true` khi trinh dien qua LAN.

## 1. So do Dinh tuyen 1-Origin

| Path tren `https://nem.vnpt-lab.local` | Upstream noi bo (`127.0.0.1`) | Vai tro |
| :--- | :--- | :--- |
| `/*` (fallback) | `127.0.0.1:8080` | Giao dien `redesign` HTMX, `/console`, `/login`, `/manifest.webmanifest`, `/sw.js` |
| `/api/v1/*` | `127.0.0.1:8000` | Operational API v1, Dual-Auth & PostgreSQL/Loki incidents |
| `/grafana/*` | `127.0.0.1:3000` | Grafana log explorer (`GF_SERVER_SERVE_FROM_SUB_PATH=true`) |

## 2. Khoi chay tren May Ubuntu Lab

1. Sinh chung chi TLS noi bo cho `nem.vnpt-lab.local` (them IP LAN cua Ubuntu neu can SAN du phong):
   ```bash
   ./infra/caddy/setup_mkcert_ubuntu.sh 192.168.1.50
   ```
   Hoac cai thang vao `/etc/caddy/certs/` neu chay Caddy qua systemd:
   ```bash
   ./infra/caddy/setup_mkcert_ubuntu.sh --install-system 192.168.1.50
   ```

2. Chuan bi `.env` tu `infra/caddy/ubuntu-1origin.env.example`, dien cac secret (`POSTGRES_PASSWORD`, `GRAFANA_ADMIN_PASSWORD`, `ADMIN_PASSWORD_HASH`, `SESSION_SECRET`, `API_BEARER_TOKEN`, `TELEGRAM_BOT_TOKEN`) va khoi chay stack NetworkSec:
   ```bash
   docker compose -f compose.yaml -f compose.1origin.yaml up -d
   ```

3. Khoi chay `redesign` o cong `8080` (chi bind `127.0.0.1` sau Caddy) voi cac bien moi truong:
   - `ENV=production`
   - `DEMO_MODE=false`
   - `AUTH_COOKIE_SECURE=true`
   - `WEBAUTHN_RP_ID=nem.vnpt-lab.local`
   - `WEBAUTHN_ORIGINS=https://nem.vnpt-lab.local`
   - `API_BASE_URL=https://nem.vnpt-lab.local/api/v1`
   - `UPSTREAM_API_URL=http://127.0.0.1:8000/api/v1`
   - `UPSTREAM_API_TOKEN=<trung API_BEARER_TOKEN cua NetworkSec>`
   - `FIXTURE_PROFILE=gns3`
   - `HOST=127.0.0.1` va `PORT=8080`

4. Bat Caddy tren cong 443:
   ```bash
   NEM_CERT_DIR="$(pwd)/infra/caddy/certs" sudo -E caddy run --config infra/caddy/Caddyfile
   ```

## 3. Tin cay Root CA & Phan giai Ten mien tren Laptop / Dien thoai

De trinh duyet khong canh bao chung chi va cho phep dang ky Passkey / cai PWA:

- **Laptop Windows thuyet trinh:**
  1. Copy `infra/caddy/certs/rootCA.crt` tu Ubuntu ve may Windows, mo CMD/PowerShell quyen Administrator:
     ```bat
     certutil -addstore -f "ROOT" rootCA.crt
     ```
  2. Them `<UBUNTU_LAN_IP> nem.vnpt-lab.local` vao `C:\Windows\System32\drivers\etc\hosts`.

- **Dien thoai iPhone / Android (khong can root):**
  1. Phan giai DNS noi bo: chay `dnsmasq` tren Ubuntu (hoac dat static DNS tren Wi-Fi router) voi dong:
     ```text
     address=/nem.vnpt-lab.local/<UBUNTU_LAN_IP>
     ```
     va tro DNS cua Wi-Fi tren dien thoai ve IP Ubuntu.
  2. Cai `rootCA.crt` len dien thoai:
     - **iOS:** AirDrop/tai `rootCA.crt` -> Settings -> General -> VPN & Device Management -> Install Profile -> bat Full Trust tai Settings -> General -> About -> Certificate Trust Settings.
     - **Android:** Settings -> Security -> Encryption & credentials -> Install a certificate -> CA certificate -> chon `rootCA.crt`.

## 4. Kiem thu Nhanh Truoc Gio Demo

1. Chay `./scripts/preflight_check.sh` tren Ubuntu (Gate 8 kiem tra `manifest.webmanifest`, `sw.js`, `/grafana/api/health` qua `https://nem.vnpt-lab.local` ma khong dung `-k`).
2. Mo `https://nem.vnpt-lab.local` tren laptop & dien thoai: o khoa xanh khong canh bao, nut **Add to Home Screen / Install app** kha dung, va dang ky + dang nhap Passkey (van tay / Face ID) hoat dong binh thuong.
