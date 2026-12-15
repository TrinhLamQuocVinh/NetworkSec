# Bộ hướng dẫn vận hành & triển khai Network Event Management trên Ubuntu

Tài liệu này tổng hợp quy trình vận hành hằng ngày, cài đặt lại từ đầu (5 bước chuẩn), kiểm thử sự cố End-to-End (E2E) và xử lý sự cố thường gặp cho hệ thống **Network Event Management** (tích hợp GNS3, MikroTik/pfSense Syslog, FastAPI Backend, giao diện `redesign`, 1-Origin HTTPS, Grafana/Loki và Telegram ChatOps).

---

## 1. Tổng quan kiến trúc & thông số mặc định

### Kho mã nguồn
- **Backend / Collector / Bot / Monitoring:** `<NETWORKSEC_DIR>` (ví dụ `~/Projects/NetworkSec`)
- **Frontend UI (`redesign`):** `<REDESIGN_DIR>` (ví dụ `~/Projects/redesign`)

### Hai mô hình hạ tầng Ubuntu & GNS3 được hỗ trợ

| Thành phần | Ubuntu Bare-Metal (GNS3 Native KVM) | Ubuntu VM (VMware / VirtualBox + GNS3 VM) |
| :--- | :--- | :--- |
| **Giao diện kết nối Lab** | Interface ảo `gns3-tap` (`192.168.100.1/24`), route `10.10.0.0/16 via 192.168.100.2` | NIC ảo VMnet / Host-Only (ví dụ `10.10.99.10/24` theo `gns3/docs/ip-addressing.md`) |
| **Unit `gns3-tap.service`** | **Cài đặt (tùy chọn):** `sudo ./scripts/install-gns3-tap-systemd.sh` | **Không cài** (dùng trực tiếp NIC ảo của máy ảo) |
| **`SYSLOG_BIND_HOST` trong `.env`** | `192.168.100.1` | IP NIC lab của VM (ví dụ `10.10.99.10` theo `infra/caddy/ubuntu-1origin.env.example`) |
| **Kiểm tra thông mạch lab** | `.venv/bin/python scripts/test_lab_connectivity.py --profile native-kvm` | `.venv/bin/python scripts/test_lab_connectivity.py --profile vmware` |

### Các dịch vụ `systemd` trên máy chủ Ubuntu
- **System units (chạy nền mức hệ thống):**
  - `gns3-tap.service` *(chỉ dùng trên Ubuntu Native KVM)*: giữ interface `gns3-tap` (`192.168.100.1/24`) và static route `10.10.0.0/16 via 192.168.100.2`.
  - `caddy.service`: reverse proxy 1-Origin HTTPS (`*:80`, `*:443` → `https://nem.vnpt-lab.local`).
  - `nem-lan-dns.service`: DNS LAN nhẹ qua `/usr/sbin/dnsmasq`, bind **riêng** vào `<LAN_IP>:53` để phân giải `nem.vnpt-lab.local` cho điện thoại/laptop cùng Wi-Fi mà không xung đột với `systemd-resolved` (`127.0.0.53:53`).
- **User unit (chạy nền theo user):**
  - `nem-redesign.service` (`~/.config/systemd/user/nem-redesign.service`): nạp `EnvironmentFile=<REDESIGN_DIR>/.env` và chạy `.venv/bin/python run.py` tại `127.0.0.1:8080` (sau reverse proxy Caddy).

### 7 Docker containers (`compose.yaml` + `compose.1origin.yaml` + `--profile notifications`)
- `postgres`: PostgreSQL 17 (`127.0.0.1:5432`)
- `loki`: Grafana Loki (`127.0.0.1:3100`)
- `rsyslog`: nhận syslog TCP/UDP tại `${SYSLOG_BIND_HOST}:5514`
- `processor`: phân tích, tương quan theo `config/correlation_rules.ubuntu-demo.yaml`, ghi PostgreSQL & Loki
- `dashboard`: Backend API & control plane (`127.0.0.1:8000`)
- `grafana`: Grafana 13 (`127.0.0.1:3000/grafana/`)
- `bot`: Telegram Bot `@<BOT_USERNAME>` (tiến trình duy nhất được phép poll `getUpdates`)

### Địa chỉ truy cập (1-Origin HTTPS)
- **Giao diện chính (`redesign`):** `https://nem.vnpt-lab.local` (đăng nhập: `https://nem.vnpt-lab.local/login`)
- **Grafana:** `https://nem.vnpt-lab.local/grafana/`
- **Backend API:** `https://nem.vnpt-lab.local/api/v1/...`

---

## Phần A — Vận hành hằng ngày (khi máy đã cài đặt sẵn)

### 1. Khởi động toàn bộ hệ thống (Start)

**Bước A1 — Kiểm tra các dịch vụ nền trên Ubuntu:**
```bash
systemctl status caddy.service nem-lan-dns.service --no-pager
# Nếu chạy GNS3 Native KVM:
systemctl status gns3-tap.service --no-pager
systemctl --user status nem-redesign.service --no-pager
```
Nếu có dịch vụ nào chưa `active`:
```bash
sudo systemctl start caddy.service nem-lan-dns.service
# Nếu chạy GNS3 Native KVM:
sudo systemctl start gns3-tap.service
systemctl --user start nem-redesign.service
```

**Bước A2 — Bật lab GNS3:**
Mở GNS3 GUI → mở project `.gns3` của bạn → bấm **Start all nodes**, đợi các router MikroTik và pfSense khởi động hoàn tất (~30–60 giây).

**Bước A3 — Dựng Docker stack (1-Origin + Telegram Bot):**
```bash
cd <NETWORKSEC_DIR>
./scripts/lab-up.sh --1origin --with-bot --no-build
```

**Bước A4 — Kiểm tra sức khỏe 8 cổng (bắt buộc thông GNS3):**
```bash
./scripts/preflight_check.sh --strict-gns3
```
*(Ghi chú: nếu dải IP lab của bạn khác mặc định 8 IP trong `preflight_check.sh`, truyền `GNS3_LAB_IPS="..." ./scripts/preflight_check.sh --strict-gns3`.)*

Kết quả đạt chuẩn: **`Summary: PASS=8 WARN=0 FAIL=0`** và 7/7 container đều `Up (healthy)`.

---

### 2. Tắt hệ thống an toàn (Stop)

Tùy vào nhu cầu (tạm nghỉ cuối ngày hay giải phóng toàn bộ RAM/cổng mạng trước khi tắt máy hoặc VM), chọn một trong 3 cách dưới đây:

#### Cách 1 — Tắt nhanh hằng ngày (giữ dịch vụ nền `systemd` để lần sau bật lại nhanh)

1. **Bước S1 — Dừng toàn bộ Docker containers (giữ nguyên dữ liệu volume):**
   ```bash
   cd <NETWORKSEC_DIR>
   # Nếu đang chạy 1-Origin HTTPS (compose.1origin.yaml):
   ./scripts/lab-down.sh --1origin

   # Nếu chỉ chạy compose.yaml mặc định (không 1-Origin):
   ./scripts/lab-down.sh
   ```
2. **Bước S2 — Dừng các node trong GNS3:**
   Trong GNS3 GUI, bấm **Stop all nodes** và đợi pfSense, MikroTik dừng hoàn toàn trước khi đóng GNS3 (tránh tắt nóng gây lỗi filesystem của đĩa ảo).
3. **Bước S3 — Xác nhận không còn container chạy ngầm:**
   ```bash
   docker compose -f compose.yaml -f compose.1origin.yaml ps
   ```

#### Cách 2 — Tắt toàn bộ hệ thống (giải phóng hết RAM, cổng `80/443/53/8080` hoặc trước khi tắt máy/VM)

1. **Dừng Docker stack:**
   ```bash
   cd <NETWORKSEC_DIR>
   ./scripts/lab-down.sh --1origin
   ```
2. **Dừng toàn bộ lab GNS3:**
   Trong GNS3 GUI chọn **Stop all nodes** rồi đóng GNS3. Nếu dùng **GNS3 VM** trên VMware/VirtualBox, shut down GNS3 VM sau khi các node đã dừng hẳn.
3. **Dừng các dịch vụ `systemd` trên Ubuntu:**
   ```bash
   # Dừng giao diện web redesign (nhả cổng 8080)
   systemctl --user stop nem-redesign.service

   # Dừng Caddy (cổng 80/443) và LAN DNS (cổng 53)
   sudo systemctl stop caddy.service nem-lan-dns.service

   # CHỈ dành cho Ubuntu Bare-Metal + GNS3 Native KVM (bỏ qua trên VMware/VirtualBox VM):
   sudo systemctl stop gns3-tap.service
   # (Hoặc gộp bước 1 + hạ gns3-tap sau khi đã tắt GNS3: ./scripts/lab-down.sh --1origin --with-tap)
   ```
   *(Tùy chọn: nếu muốn tắt luôn chế độ tự khởi động khi boot Ubuntu, thay `stop` bằng `disable --now` cho `caddy.service`, `gns3-tap.service`, `nem-redesign.service`, và chạy `sudo ./scripts/setup-lan-dns.sh --stop`.)*
4. **Kiểm tra xác nhận hệ thống đã tắt sạch:**
   ```bash
   docker compose -f compose.yaml -f compose.1origin.yaml ps
   systemctl is-active caddy.service nem-lan-dns.service gns3-tap.service || true
   systemctl --user is-active nem-redesign.service || true
   ```

#### Cách 3 — Tắt riêng từng thành phần khi cần

- **Chỉ tắt Telegram Bot** (dừng container `bot` và đưa `redesign` về chế độ mô phỏng):
  ```bash
  cd <NETWORKSEC_DIR>
  ./scripts/configure-telegram.sh --disable
  ```
- **Chỉ tắt LAN DNS** (dừng & vô hiệu hóa `nem-lan-dns.service`, nhả cổng `53`):
  ```bash
  cd <NETWORKSEC_DIR>
  sudo ./scripts/setup-lan-dns.sh --stop
  ```
- **Chỉ tắt giao diện web `redesign`** (giữ backend & collector chạy nền):
  ```bash
  systemctl --user stop nem-redesign.service
  ```

> **Cảnh báo an toàn dữ liệu:**
> - **Tuyệt đối không** dùng `docker compose down -v` vì tùy chọn `-v` sẽ xóa toàn bộ dữ liệu PostgreSQL, Loki, Grafana và hàng đợi spool `rsyslog`.
> - Luôn bấm **Stop all nodes** trong GNS3 **trước** khi dừng `gns3-tap.service` (hoặc chạy `./scripts/lab-down.sh --1origin --with-tap`) để tránh mất kết nối đột ngột hoặc hỏng trạng thái guest.
> - Trên môi trường VM ảo hóa (VMware/VirtualBox + GNS3 VM), không cần thao tác `gns3-tap`.

---

## Phần B — Cài đặt lại từ đầu trên máy Ubuntu mới (5 bước chuẩn)

### Bước 1 — Mạng GNS3 + `.env` Backend + Docker Stack
1. **Chọn đúng cấu hình mạng theo môi trường:**
   - **Nếu chạy Ubuntu Bare-Metal + GNS3 Native KVM:** cài `gns3-tap.service` tự động khởi tạo interface & route:
     ```bash
     cd <NETWORKSEC_DIR>
     sudo ./scripts/install-gns3-tap-systemd.sh
     ```
     Và đặt `SYSLOG_BIND_HOST=192.168.100.1` trong `.env`.
   - **Nếu chạy Ubuntu VM (VMware / VirtualBox + GNS3 VM):** **bỏ qua** `install-gns3-tap-systemd.sh`; kiểm tra IP NIC lab của VM bằng `ip -br -4 addr` và đặt `SYSLOG_BIND_HOST` trong `.env` bằng IP đó (ví dụ `10.10.99.10` theo `infra/caddy/ubuntu-1origin.env.example`).
2. Chuẩn hóa file `.env` từ `.env.example` (hoặc `infra/caddy/ubuntu-1origin.env.example` nếu dùng 1-Origin HTTPS):
   - Đặt quyền bảo mật `chmod 600 .env`.
   - Tạo mật khẩu/secret mạnh và duy nhất cho `POSTGRES_PASSWORD`, `GRAFANA_ADMIN_PASSWORD`, `SESSION_SECRET`, `API_BEARER_TOKEN`, `ADMIN_PASSWORD_HASH` (tuyệt đối không hardcode secret vào code hoặc repo).
3. Dựng stack lần đầu (build image) và chạy preflight cơ bản:
   ```bash
   ./scripts/lab-up.sh
   ./scripts/preflight_check.sh
   ```

### Bước 2 — Dựng giao diện `redesign` (`nem-redesign.service`)
1. Tạo virtualenv và cài dependencies:
   ```bash
   cd <REDESIGN_DIR>
   python3 -m venv .venv
   .venv/bin/pip install -r requirements.txt
   ```
2. Cấu hình `<REDESIGN_DIR>/.env` (`chmod 600 .env`). Vì `redesign` không tự đọc `.env` qua `python-dotenv` và chế độ `ENV=production` kiểm tra fail-closed ngay lúc khởi động, hãy khai báo đầy đủ các biến sau (sinh `AUTH_SECRET_KEY` tối thiểu 32 ký tự bằng `python3 -c 'import secrets; print(secrets.token_urlsafe(48))'`):
   ```dotenv
   ENV=production
   DEMO_MODE=false
   HOST=127.0.0.1
   PORT=8080
   FORWARDED_ALLOW_IPS=127.0.0.1

   AUTH_SECRET_KEY=<chuoi-ngau-nhien-toi-thieu-32-ky-tu>
   AUTH_COOKIE_SECURE=true
   WEBAUTHN_RP_ID=nem.vnpt-lab.local
   WEBAUTHN_ORIGINS=https://nem.vnpt-lab.local

   FIXTURE_PROFILE=gns3
   API_BASE_URL=https://nem.vnpt-lab.local/api/v1
   UPSTREAM_API_URL=http://127.0.0.1:8000/api/v1
   UPSTREAM_API_TOKEN=<khop-voi-API_BEARER_TOKEN-ben-NetworkSec>

   TELEGRAM_MODE=live
   TELEGRAM_POLLING_ENABLED=false
   TELEGRAM_APP_URL=https://nem.vnpt-lab.local
   ```
   *(Lưu ý: `TELEGRAM_POLLING_ENABLED=false` là bắt buộc để không tranh `getUpdates` với container `bot`.)*
3. Tạo ít nhất một tài khoản quản trị bền vững (vì `DEMO_MODE=false` tắt tài khoản demo):
   ```bash
   cd <REDESIGN_DIR>
   .venv/bin/python scripts/manage_auth.py create admin --role admin
   ```
4. Tạo file user unit `~/.config/systemd/user/nem-redesign.service` (thay `<REDESIGN_DIR>` bằng đường dẫn tuyệt đối thực tế, ví dụ `/home/<USER>/Projects/redesign`). Bắt buộc chạy qua `run.py` (không gọi `uvicorn app.main:app` trực tiếp) để giữ `HOST`, `PORT`, `proxy_headers=True`, `forwarded_allow_ips` và tự tắt `reload` khi `ENV=production`:
   ```ini
   [Unit]
   Description=Network Event Management Redesign UI (127.0.0.1:8080)
   After=network-online.target
   Wants=network-online.target

   [Service]
   Type=simple
   WorkingDirectory=<REDESIGN_DIR>
   EnvironmentFile=<REDESIGN_DIR>/.env
   ExecStart=<REDESIGN_DIR>/.venv/bin/python run.py
   Restart=on-failure
   RestartSec=3

   [Install]
   WantedBy=default.target
   ```
5. Bật `linger` cho user (để service không bị tắt khi khóa màn hình hoặc đóng SSH lúc demo qua LAN/iPhone) và kích hoạt systemd user service:
   ```bash
   chmod 600 <REDESIGN_DIR>/.env
   sudo loginctl enable-linger "$USER"
   systemctl --user daemon-reload
   systemctl --user enable --now nem-redesign.service
   systemctl --user status nem-redesign.service --no-pager
   ```

### Bước 3 — Bật 1-Origin HTTPS (`https://nem.vnpt-lab.local`) & truy cập từ iPhone/LAN
1. Chạy script cài đặt Caddy + `mkcert` bằng **user thường** (**KHÔNG** thêm `sudo` ở đầu lệnh để `mkcert -install` tin cậy CA vào cả hệ thống và trình duyệt):
   ```bash
   cd <NETWORKSEC_DIR>
   ./scripts/install-1origin-https.sh --allow-ufw
   # Hoặc chỉ định rõ IP LAN nếu cần:
   # ./scripts/install-1origin-https.sh --lan-ip <UBUNTU_LAN_IP> --allow-ufw
   ```
2. Bật LAN DNS để các thiết bị cùng Wi-Fi phân giải được `nem.vnpt-lab.local`:
   ```bash
   sudo ./scripts/setup-lan-dns.sh
   # Hoặc chỉ định rõ IP LAN:
   # sudo ./scripts/setup-lan-dns.sh --lan-ip <UBUNTU_LAN_IP>
   ```
3. Cài đặt & tin cậy Root CA trên iPhone (chỉ cần làm 1 lần cho mỗi điện thoại):
   - Chạy máy chủ phân phối chứng chỉ tạm thời (tự mở cổng `8888/tcp` cho LAN và tự đóng khi thoát):
     ```bash
     sudo ./scripts/setup-lan-dns.sh --serve-ca
     ```
   - Trên iPhone:
     1. Vào **Cài đặt → Wi-Fi → (i) → Định cấu hình DNS → Thủ công** → đặt DNS thành `<UBUNTU_LAN_IP>` (ví dụ `192.168.1.50`).
     2. Mở Safari truy cập `http://<UBUNTU_LAN_IP>:8888`, tải hồ sơ `/rootCA.mobileconfig`.
     3. Vào **Cài đặt → Đã tải về hồ sơ** (hoặc **Cài đặt chung → Quản lý VPN & Thiết bị**) → chọn hồ sơ `mkcert` → **Cài đặt**.
     4. Vào **Cài đặt → Cài đặt chung → Giới thiệu → Cài đặt tin cậy chứng chỉ** → gạt **Bật tin cậy hoàn toàn** cho `mkcert`.
   - Quay lại terminal Ubuntu bấm `Ctrl+C` để dừng HTTP server và tự xóa rule UFW cổng `8888`.
   - Kiểm tra mở `https://nem.vnpt-lab.local` trên Ubuntu và iPhone.

### Bước 4 — Cấu hình Telegram ChatOps thật (`@<BOT_USERNAME>`)
1. Lấy `<BOT_TOKEN>` từ `@BotFather` trên Telegram và tự mở khung chat với bot vừa tạo, bấm **Start** (hoặc gửi `/start`).
2. Chạy script cấu hình (nhập token ẩn, không hiện ra màn hình):
   ```bash
   cd <NETWORKSEC_DIR>
   ./scripts/configure-telegram.sh --min-severity medium
   # Nếu không dùng redesign hoặc đặt redesign ở đường dẫn khác:
   # ./scripts/configure-telegram.sh --min-severity medium --no-redesign-sync
   # ./scripts/configure-telegram.sh --min-severity medium --redesign-env /path/to/redesign/.env
   ```
   - Khi được hỏi `BOT_TOKEN`: dán token và bấm `Enter`.
   - Khi hiện dòng `Enter ALLOWED_CHAT_IDS ...`: **nhấn phím `Enter` để trống** (không gõ `/start` vào terminal!) — script sẽ tự dò Chat ID từ lệnh `/start` bạn vừa gửi trên Telegram.
3. Script tự động:
   - Ghi cấu hình vào `<NETWORKSEC_DIR>/.env` (`chmod 600`).
   - Đồng bộ `<REDESIGN_DIR>/.env` (nếu tồn tại) sang `TELEGRAM_MODE=live` và giữ `TELEGRAM_POLLING_ENABLED=false` để tránh lỗi `409 Conflict`.
   - Khởi động lại `nem-redesign.service`, dựng stack với `--with-bot --no-build` (tự động kèm `--1origin` khi `APP_URL` dùng `https://`) và kiểm tra Gate 6 + `/api/v1/telegram/status`.
4. Nếu muốn tạm tắt bot về chế độ mô phỏng:
   ```bash
   ./scripts/configure-telegram.sh --disable
   ```

---

## Phần C — Quy trình kiểm thử E2E sự cố thực tế (Bước 5)

> **Lưu ý quan trọng:** `rsyslog` chỉ lắng nghe trên `${SYSLOG_BIND_HOST}:5514` (không mở trên `127.0.0.1:5514` nếu bạn đang bind vào `192.168.100.1` hoặc `10.10.99.10`). Khi chạy `scripts/trigger_incident.sh --mode syslog`, luôn truyền đúng `--host <SYSLOG_BIND_HOST> --port 5514 --proto udp` (ví dụ `192.168.100.1` trên Native KVM hoặc `10.10.99.10` trên VMware VM).

### 1. Đồng bộ ngưỡng `min_severity = medium` trước khi test
Đảm bảo cả cảnh báo mức `medium` (như `acl_deny`, `ospf-adjacency`) cũng được đẩy sang Telegram:
```bash
cd <NETWORKSEC_DIR>
(
  set -a && source .env && set +a
  curl -fsS -X PATCH https://nem.vnpt-lab.local/api/v1/telegram/settings \
    -H "Authorization: Bearer ${API_BEARER_TOKEN}" \
    -H "Content-Type: application/json" \
    -d '{"min_severity":"medium"}' | python3 -c "import json,sys; d=json.load(sys.stdin); print({k:d.get(k) for k in ('enabled','min_severity')})"
)
```

### 2. Kịch bản A — OSPF Adjacency Down → Recovery
1. Kích hoạt mất kết nối OSPF từ cả 2 đầu (`R1 192.0.2.1 ether3` và `R2 192.0.2.2 ether4`):
   ```bash
   (set -a && source .env && set +a && ./scripts/trigger_incident.sh ospf-down --mode syslog --host "${SYSLOG_BIND_HOST:-127.0.0.1}" --port "${SYSLOG_UDP_PORT:-5514}" --proto udp)
   sleep 6
   ```
   *Kỳ vọng:* Tạo 1 sự cố `ospf-adjacency` (`status=new`) với 2 reporter (`192.0.2.1`, `192.0.2.2`); Web UI/Topology hiện `DOWN`; Telegram nhận thẻ OSPF Down.
2. Kích hoạt khôi phục OSPF (đợi tối thiểu 2 giây sau bước 1 để timestamp chuẩn giây tiến lên):
   ```bash
   sleep 2
   (set -a && source .env && set +a && ./scripts/trigger_incident.sh ospf-up --mode syslog --host "${SYSLOG_BIND_HOST:-127.0.0.1}" --port "${SYSLOG_UDP_PORT:-5514}" --proto udp)
   sleep 6
   ```
   *Kỳ vọng:* Trên **cùng `aggregate_id`**, `status` chuyển thành `resolved` (`status_change_source='ospf_recovery'`), `technical_recovered_at` được điền và thẻ Telegram tự động cập nhật (`edit`) sang trạng thái Recovered.

### 3. Kịch bản B — Firewall `acl_deny` + SSH Brute Force + Quét cổng GNS3
```bash
# Bơm burst syslog firewall filterlog (22 acl_deny) + SSH brute-force (6 login_failure)
(set -a && source .env && set +a && ./scripts/trigger_incident.sh unauthorized-scan --mode syslog --host "${SYSLOG_BIND_HOST:-127.0.0.1}" --port "${SYSLOG_UDP_PORT:-5514}" --proto udp)

# (Tùy chọn) Chạy quét TCP thực tế vào đích GNS3 đang sống
LAB_R1_HOST=10.10.0.1 LAB_SCAN_TARGET=10.10.10.10 ./scripts/trigger_incident.sh unauthorized-scan --mode lab
sleep 6
```
*Kỳ vọng:* Xuất hiện 2 alert mới `repeated-firewall-denies` (`FW1-pfSense`, `medium`, `count=22`) và `repeated-login-failures` (`R1`, `critical`); cả 2 đều gửi thẻ về `@<BOT_USERNAME>`.

### 4. Kịch bản C — Kiểm tra đồng bộ 2 chiều Telegram ↔ Web UI
1. Mở Telegram `@<BOT_USERNAME>`:
   - Bấm **`✅ Acknowledge`** trên thẻ SSH brute-force của `R1`.
   - Bấm **`🔕 Mute rule 1h`** trên thẻ `FW1-pfSense` (`repeated-firewall-denies`).
   - Gõ thử `/status` hoặc `/mutes` để kiểm tra phản hồi của bot.
2. Tải lại `https://nem.vnpt-lab.local` (trên Ubuntu hoặc iPhone) và `https://nem.vnpt-lab.local/grafana/` để thấy trạng thái cảnh báo `R1` đã đổi sang `acknowledged` và rule `FW1-pfSense` đang được mute.

### 5. Lệnh đối chiếu nhanh trên PostgreSQL, Loki, Grafana & Logs
```bash
# Kiểm tra kích thước spool rsyslog và heartbeat processor
docker compose exec -T rsyslog sh -c 'wc -c /var/log/networksec/processor.jsonl'
docker compose exec -T processor python -m app.processor.healthcheck

# Kiểm tra alert, OSPF, mute và trạng thái gửi Telegram trong PostgreSQL (không in chat_id)
docker compose exec -T postgres sh -c 'psql -X -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "
  SELECT left(aggregate_id,12) AS id, rule_id, severity, status, status_change_source, device_name, event_count, last_seen
  FROM aggregated_alerts ORDER BY last_seen DESC LIMIT 10;
  SELECT left(aggregate_id,12) AS id, technical_recovered_at FROM ospf_incidents ORDER BY technical_recovered_at DESC NULLS FIRST LIMIT 5;
  SELECT id, rule_id, device_name, expires_at, created_by FROM telegram_rule_mutes ORDER BY id DESC LIMIT 5;
  SELECT left(alert_id,12) AS id, direction, action, status, count(*) FROM telegram_delivery_logs GROUP BY 1,2,3,4 ORDER BY 1 DESC LIMIT 10;
  SELECT e.notification_id, left(e.aggregate_id,12) AS id, e.kind, d.operation, d.state
  FROM ospf_notification_events e LEFT JOIN ospf_telegram_deliveries d ON e.notification_id = d.notification_id
  ORDER BY e.notification_id DESC LIMIT 10;
"'

# Kiểm tra Loki, Grafana và Web UI
curl -fsS http://127.0.0.1:3100/loki/api/v1/labels && echo ""
curl -fsS https://nem.vnpt-lab.local/grafana/api/health && echo ""
curl -fsS -o /dev/null -w "redesign /login HTTP %{http_code}\n" https://nem.vnpt-lab.local/login

# Kiểm tra log bot & processor (lọc tránh lộ token/chat_id)
docker compose -f compose.yaml -f compose.1origin.yaml --profile notifications logs --tail=30 bot processor 2>&1 | grep -Ev "bot[0-9]{6,}:|chat_id=[0-9-]+" || true
```

---

## Phần D — Xử lý sự cố thường gặp & nguyên tắc bảo mật

### 1. Quên mật khẩu user `admin` của Backend NetworkSec
Chạy lệnh sau tại `<NETWORKSEC_DIR>` (lưu ý **không** có `&&` ở đầu dòng) để đặt lại `ADMIN_PASSWORD_HASH` trong `.env` và recreate container `dashboard`:
```bash
cd <NETWORKSEC_DIR>
.venv/bin/python - <<'PY'
import getpass
from pathlib import Path
from app.web.auth import hash_password

pw = getpass.getpass("Mat khau admin moi cho Backend NetworkSec: ")
cf = getpass.getpass("Nhap lai mat khau: ")
if not pw or pw != cf:
    raise SystemExit("Mat khau rong hoac khong khop.")

hashed = hash_password(pw)
env_path = Path(".env")
lines = env_path.read_text(encoding="utf-8").splitlines()
out = [
    f"ADMIN_PASSWORD_HASH='{hashed}'" if l.strip().startswith("ADMIN_PASSWORD_HASH=") else l
    for l in lines
]
env_path.write_text("\n".join(out) + "\n", encoding="utf-8")
env_path.chmod(0o600)
print("Da cap nhat ADMIN_PASSWORD_HASH trong .env (mode 0600).")
PY
docker compose -f compose.yaml -f compose.1origin.yaml up -d --force-recreate dashboard
```

### 2. Đổi mạng Wi-Fi / Ubuntu đổi địa chỉ IP LAN
Khi đổi sang Wi-Fi khác và Ubuntu nhận IP LAN mới:
```bash
cd <NETWORKSEC_DIR>
./scripts/install-1origin-https.sh --allow-ufw
sudo ./scripts/setup-lan-dns.sh
```
Sau đó cập nhật lại DNS Wi-Fi trên iPhone trỏ về IP LAN mới của Ubuntu (không cần cài lại chứng chỉ Root CA nếu vẫn dùng cùng máy Ubuntu).

### 3. iPhone mở trang bị màn hình trắng tinh
- **Nguyên nhân:** Truy cập trực tiếp bằng địa chỉ IP (`https://<LAN_IP>`) thay vì tên miền `https://nem.vnpt-lab.local` (Caddy chỉ định tuyến cho hostname `nem.vnpt-lab.local`).
- **Cách sửa:** Kiểm tra `nem-lan-dns.service` đang `active`, đặt DNS Wi-Fi trên iPhone thành `<LAN_IP>` của Ubuntu, rồi truy cập đúng `https://nem.vnpt-lab.local`.

### 4. Telegram báo lỗi `409 Conflict`
- **Nguyên nhân:** Có hơn 1 tiến trình cùng gọi `getUpdates` với cùng token bot.
- **Cách sửa:** Kiểm tra `<REDESIGN_DIR>/.env` phải đặt `TELEGRAM_POLLING_ENABLED=false` và restart `systemctl --user restart nem-redesign.service`. Chỉ container `bot` trong `NetworkSec` được phép poll Telegram.

### 5. `acl_deny` hoặc `ospf-adjacency` có trong DB nhưng không gửi về Telegram
- **Nguyên nhân:** `telegram_settings.min_severity` trong PostgreSQL đang là `high`, trong khi `acl_deny` và `ospf-adjacency` có mức `medium`.
- **Cách sửa:** Chạy lệnh `PATCH /api/v1/telegram/settings` với `{"min_severity":"medium"}` ở Phần C Mục 1 (hoặc chỉnh trong giao diện Telegram Control Plane).

### 6. Nguyên tắc bảo mật & Git
- **Tuyệt đối không commit** các file `.env`, `.env.*`, `infra/caddy/certs/*` hoặc bất kỳ token/mật khẩu/Chat ID nào lên Git.
- Luôn giữ quyền `chmod 600` cho mọi file `.env` và bản sao lưu `.env.bak.*`.
- Không in biến môi trường nhạy cảm (`TELEGRAM_BOT_TOKEN`, `API_BEARER_TOKEN`, `POSTGRES_DSN`, `ALLOWED_CHAT_IDS`, `SESSION_SECRET`) ra terminal công khai hoặc log.
