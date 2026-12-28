# Hạ tầng lab NetworkSec-N4.2

Snapshot cấu hình lấy ngày 2026-12-24 từ project `NetworkSec-N4.2`, hai console RouterOS và API GNS3.
[Phase 7](../gns3/README.md) giữ topology riêng. [Quy hoạch IP và link thực tế](addressing.md) ·
[Launcher cho project Windows đã đăng ký](vmware/README.md#khởi-động-networksec-n42-theo-trạng-thái-gns3)

| Thư mục | Nội dung |
| --- | --- |
| `gns3/` | Project JSON, chuẩn bị bản mở trên máy khác và manifest appliance |
| `mikrotik/` | Network export RouterOS của từng CHR, theo menu và trạng thái thực tế |
| `pfsense/` | Cấu hình mạng đã lọc và thủ tục phục hồi trên firewall mới |
| `ubuntu/`, `vmware/` | Network guest, VMnet, và các bước bring-up |
| `vpcs/` | Ba `startup.vpc` lấy từ thư mục node trên compute GNS3 VM |

## Chuẩn bị trên máy mới

1. Clone repository. Cài GNS3 2.2.61, GNS3 VM tương thích và VMware Workstation. Chuẩn bị các image có quyền sử dụng theo [manifest appliance](gns3/appliances.md).
2. Cài Ubuntu trong một VM riêng và chuẩn bị hai NIC theo [mô hình VMware](vmware/README.md). Trên project mới dùng VMX của máy mới. Giữ Ubuntu ở trạng thái tắt trong lúc GNS3 gắn node VMware.
3. Tạo thư mục project mới từ snapshot. Script không kết nối API live. Nó gắn VMX cục bộ, cấp project UUID mới, giữ node ID để đặt đúng file startup VPCS và giữ tự động khởi động ở trạng thái tắt.

```powershell
.\infrastructure\gns3\New-LabProject.ps1 -Destination 'D:\Labs\NetworkSec-Rebuild' -UbuntuVmx 'D:\VMs\NetworkSec-Ubuntu\NetworkSec-Ubuntu.vmx'
```

4. Trong GNS3, mở `.gns3` mà script trả về. Kiểm tra compute `vm` là GNS3 VM và `local` là Windows. Nếu QEMU trên compute có đường dẫn khác, truyền `-QemuPath`. Nếu cài pfSense trên image riêng, dùng `-PfSenseDiskImage` và `-PfSenseDiskMd5` với tên/checksum của image hợp lệ trên compute. Tham số này tháo tham chiếu ISO installer khỏi node trong bản dựng mới.
5. Trên hai CHR mới, đưa các file `.rsc` vào máy bằng phương thức đã xác thực. Dùng `/import file-name=Router-1.rsc verbose=yes dry-run` hoặc tên file Router-2 tương ứng trước khi import thật. Dùng bản CHR sạch, đúng phiên bản và kiểm tra xung đột tên/IP trước khi áp dụng. User, mật khẩu và license được thiết lập riêng. [RouterOS import và export](https://manual.mikrotik.com/docs/getting-started/configuration-management/).
6. Thiết lập pfSense theo [hướng dẫn restore](pfsense/README.md). Cấu hình NIC và SSH Ubuntu theo [hướng dẫn Ubuntu](ubuntu/README.md). VPCS tự đọc file startup đã chép vào project; xác nhận bằng `show ip`.

## Nghiệm thu sau khi dựng

| Kiểm tra | Trạng thái lab nguồn |
| --- | --- |
| Router-1 ↔ Router-2, OSPF transit và hai LAN | Cấu hình từ console. OSPF Full và ping giữa các LAN đã được quan sát. |
| Ubuntu ↔ Router-1, Router-2, PC1, PC3, pfSense | Đã có phản hồi ICMP theo các lần nghiệm thu lab. |
| Windows → Ubuntu qua SSH trên VMnet8 | Đăng nhập IPv4 thành công, kể cả sau restart riêng Ubuntu. DHCP có thể cấp lease khác trên máy mới. |
| Windows → pfSense qua SSH tunnel | `HTTP 200 OK` trên TLS 1.3 sau đối chiếu chứng chỉ với console pfSense. |
| Static route pfSense | Đã đọc thấy route `/32` trong cấu hình lưu và trong bảng route đang chạy. Chưa restart pfSense để nghiệm thu. |
| Syslog đầu cuối | Ngày 2026-12-28, deployment Ubuntu nguồn đã ghi nhận sự kiện từ hai CHR và pfSense qua processor, PostgreSQL, Loki và Grafana. Việc restore snapshot trên máy độc lập hoặc triển khai bản tích hợp mới cần nghiệm thu riêng. [Bằng chứng live](../docs/evidence/gns3-validation/2026-12-28-live-acceptance.md#account-transfer-checkpoint) |
| Restore toàn lab trên máy độc lập | Chưa thực hiện. Các kiểm tra tĩnh và tạo project staging không xác nhận kết quả restore. |

Để nghiệm thu máy mới, kiểm tra `/routing/ospf/neighbor/print`, ping hai router và PC3 từ Ubuntu, rồi chạy `Test-NetConnection <IP-DHCP-Ubuntu> -Port 22` và đăng nhập thật. Kiểm tra HTTPS tới pfSense qua tunnel và đối chiếu fingerprint. Sau khi bật collector theo [hướng dẫn triển khai](../docs/deployment.md), xác nhận UDP `5514` trên IP lab và một sự kiện từ từng nguồn vào spool. Giữ các phép thử restart trong cửa sổ bảo trì.

## Backup và rollback

Giữ bản project gốc, VMX và backup pfSense đầy đủ ở thư mục riêng ngoài Git. Các cấu hình có thể dựng lại máy được lưu cùng manifest trong repository; disk, snapshot và log không được đóng gói. Khôi phục theo từng thiết bị trong project độc lập trước. Báo cáo lỗi import dựa trên tên image, checksum, compute, VMX, adapter và trạng thái OSPF. Với lỗi truy cập pfSense, kiểm tra route trả về `192.168.10.100/32` qua LAN và thử TLS qua tunnel trước khi đụng đến firewall. [Runbook VMware](vmware/README.md) · [Kiểm tra Netplan](ubuntu/README.md#kiểm-tra-mạng-và-truy-cập)
