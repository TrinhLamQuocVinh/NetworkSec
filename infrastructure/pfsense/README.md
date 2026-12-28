# pfSense CE 2.9.2-RELEASE

[`config.sanitized.xml`](config.sanitized.xml) ghi các phần mạng đã đọc từ cấu hình live schema `24.6`: assignment WAN/LAN/OPT1, gateway, route `/32`, rule LAN, outbound NAT và Syslog. Bản này được chép theo các section đã đối chiếu qua console. Metadata rule, account, hash, private key, chứng chỉ, SSH/VPN và các phần hệ thống không liên quan bị loại bỏ. Dùng làm dữ liệu merge có review hoặc đối chiếu GUI trên firewall mới. Chưa thử restore toàn bộ từ XML này.

## Dựng lại trên appliance độc lập

1. Cài đúng phiên bản và tạo credentials mới qua console. Gán `em0` cho WAN DHCP, `em1` cho LAN `10.0.1.1/30` và `em2` cho OPT1 `10.0.2.1/30`. Nếu tên interface khác, đối chiếu NIC dựa trên link GNS3 trước khi gán.
2. Giữ WAN DHCP làm default gateway. Thêm gateway LAN `ROUTER1_GW` tại `10.0.1.2` với monitoring tắt như nguồn. Lưu route duy nhất `192.168.10.100/32` qua gateway này. Kiểm tra `route -n get 192.168.10.100` trả `em1` và `10.0.1.2`. [Static routes](https://docs.netgate.com/pfsense/en/latest/routing/static.html).
3. Đối chiếu hai rule LAN và outbound NAT tự động. Rule anti-lockout HTTPS là rule runtime pfSense tự tạo trên LAN khi bật mặc định. OPT1 thiếu user rule cho phép trong snapshot. Giữ WebGUI HTTPS và tạo chứng chỉ mới hoặc nhập chứng chỉ được operator cấp. Không đưa WebGUI lên WAN. [Admin Access](https://docs.netgate.com/pfsense/en/latest/config/advanced-admin.html).
4. Chỉ cấu hình remote Syslog sau khi collector UDP `5514` thực sự chạy trên `192.168.10.100`. Snapshot có `filterdescriptions` nhưng không có đích remote. Dùng source LAN đã xác minh, gửi một sự kiện test lành tính và đối chiếu ở collector.
5. Nếu operator có bản backup đầy đủ và cần khôi phục nguyên trạng, dùng **Diagnostics → Backup & Restore** trên firewall xác định. Restore có thể reboot appliance; thực hiện trong lab độc lập hoặc cửa sổ đã được duyệt. Tạo lại hoặc quay vòng credentials và chứng chỉ trước khi cho phép quản trị trên môi trường mới. [Khôi phục pfSense](https://docs.netgate.com/pfsense/en/latest/backup/restore.html).

Backup gốc chứa dữ liệu nhạy cảm và cần được giữ ngoài Git. Khi rollback một route thử nghiệm, xóa đúng route đã tạo trong **System → Routing → Static Routes** hoặc khôi phục revision trước từ Config History khi phù hợp với phạm vi thay đổi.

## Remote Syslog trong lab

1. Dùng phiên WebGUI đã xác thực và kiểm tra chứng chỉ theo thông tin được đối chiếu qua kênh quản trị tin cậy. Kiểm tra route hiện có tới `192.168.10.100` qua LAN. Ubuntu đã xác nhận collector nghe UDP `192.168.10.100:5514`.
2. Mở **Status → System Logs → Settings**. Bật gửi log từ xa, chọn địa chỉ nguồn **LAN** và ưu tiên **IPv4**. Thêm `192.168.10.100:5514`, giữ các đích đã có. Chọn **System Events** cho phép thử và lưu.
3. Trong shell pfSense đã xác thực, chạy `logger -p daemon.notice -t networksec N42-DEVICE-PFSENSE-20261228`. Đối chiếu marker và nguồn `10.0.1.1` trong raw spool và processor spool trên Ubuntu. Đây là log thử do thiết bị tạo. Nghiệm thu parser và cảnh báo dùng ca thử riêng.
4. Nếu cần rollback, bỏ đúng đích vừa thêm và khôi phục các tùy chọn remote logging đã ghi trước khi thử. Giữ nguyên route, firewall rule và các đích khác.

Ngày 2026-12-28, operator xác nhận cấu hình đã lưu với nguồn LAN IPv4, System Events và
Firewall Events, gửi tới `192.168.10.100:5514`. Bản ghi `filterlog` IPv4 thật đã được nghiệm thu
trên deployment nguồn. Bản XML trong repository vẫn là snapshot đã lọc của cấu hình trước đó.
Cần kiểm tra bản export đầy đủ sau khi lưu Syslog trong kho backup bảo vệ.
[Bằng chứng live](../../docs/evidence/gns3-validation/2026-12-28-live-acceptance.md#pfsense-parser-deployment-and-live-e2e-acceptance) ·
[Netgate Remote Logging with Syslog](https://docs.netgate.com/pfsense/en/latest/monitoring/logs/remote.html)

Để nghiệm thu chuẩn hóa, chọn thêm **Firewall Events** trong phiên WebGUI được phép và quan sát một bản ghi IPv4 `filterlog` từ rule block đang có log. Xác nhận địa chỉ gửi tại collector, kiểu `acl_deny` và ID sự kiện trong PostgreSQL và Loki. Marker từ `logger` chỉ xác nhận đường truyền. [Định dạng raw filterlog](https://docs.netgate.com/pfsense/en/latest/monitoring/logs/raw-filter-format.html)
