# Ubuntu Server trên VMware

Máy nguồn chạy Ubuntu Server 26.04.1 LTS theo console, dùng `systemd-networkd` và OpenSSH. VMware Tools báo `running` qua `vmrun`. Xem [mapping VMware](../vmware/windows-lab.yaml) và [quy hoạch IP](../addressing.md). Phiên bản Docker Engine/Compose trên guest chưa được thu thập ở đợt export này. Kiểm tra bằng `docker version` và `docker compose version` trên máy dựng.

Cài Docker và triển khai từ `compose.yaml` ở root repository sau khi đã chuẩn bị môi trường private theo [hướng dẫn triển khai](../../docs/deployment.md). Giữ Grafana `3000` và API `8000` trên loopback. Khi triển khai collector cho lab, dùng `SYSLOG_BIND_HOST=192.168.10.100` và UDP/TCP `5514` theo policy nguồn. Lần kiểm tra gần nhất trên guest không có service Compose đang chạy. Chưa nghiệm thu ingest Syslog, Grafana hay API trên lab này.

## Kiểm tra mạng và truy cập

Sao lưu Netplan trên Ubuntu trước lần áp dụng. Điền `ens33` và `ens37` theo tên thật của VM mới, chạy `sudo netplan generate` và `sudo netplan try` tại console. Sau khi áp dụng, xác minh `ip -br -4 address`, `ip -4 route` và chỉ một default IPv4 qua NIC quản trị DHCP. Xem [checklist Ubuntu](../../docs/ubuntu-deployment-checklist.md) và [nguyên tắc rollback](../../docs/deployment.md#rollback-principle).

```powershell
Test-NetConnection <IP-DHCP-Ubuntu> -Port 22
ssh ubuntu@<IP-DHCP-Ubuntu>
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:8443:10.0.1.1:443 ubuntu@<IP-DHCP-Ubuntu>
```

Khi đã có Grafana khỏe trên loopback của Ubuntu, dùng thêm tùy chọn `-L 127.0.0.1:3000:127.0.0.1:3000` trong lệnh tunnel. Đường WebGUI ở `https://127.0.0.1:8443` đã được nghiệm thu trên máy nguồn. Xác minh chứng chỉ pfSense qua console của máy khôi phục trước khi chấp nhận truy cập quản trị.
