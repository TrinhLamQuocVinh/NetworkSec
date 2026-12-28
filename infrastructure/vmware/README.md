# VMware Workstation

[Thông số đã kiểm tra trong VMX và trên Windows](windows-lab.yaml). Đây là bảng tham chiếu cấu hình dành cho máy mới. Tạo VMware VM Ubuntu Server 64-bit với 2 vCPU, 4096 MiB, disk 60 GiB và đúng hai NIC e1000. Cài VMware Tools trong guest.

- GNS3 dùng `ethernet0` qua uBridge và VMnet host-only do GNS3 cấp. Cấp VMnet host-only riêng cho lab, DHCP tắt. Trên máy nguồn GNS3 cấp VMnet2. Để GNS3 nối adapter `0/0` với `Switch1 e3`.
- Tại Workstation, chọn **NAT** cho **Network Adapter 2** và bật **Connect at power on**. Tại node VMware trong GNS3 giữ **Adapters = 2**, bỏ **Allow GNS3 to override non custom VMware adapter**, dùng **Send the shutdown signal** và giữ `e1` không nối link. Dùng VMX local của VM mới khi tạo project.
- Trên Windows, chạy `ipconfig` và kiểm tra VMnet8. Trong Ubuntu đọc `ip -br link`, đối chiếu MAC của từng adapter với VMX cục bộ rồi điều chỉnh tên NIC trong Netplan nếu khác. Các MAC trong snapshot dùng để đối chiếu máy nguồn. Tránh sao chép MAC đó sang máy mới.
- GNS3 VM trên máy nguồn dùng host-only cho management và NAT cho lưu lượng ra ngoài. Giữ các adapter của GNS3 VM riêng với NIC GNS3-controlled của Ubuntu. [Tích hợp VMware VM trong GNS3](https://docs.gns3.com/docs/emulators/adding-vmware-vms-to-gns3-topologies).

## Khởi động NetworkSec-N4.2 theo trạng thái GNS3

Chạy từ thư mục repository bằng tài khoản Windows sở hữu VMware inventory. Giữ GNS3 VM được bật trong cấu hình controller và chọn đúng VMware VM. Dùng đường dẫn project đã đăng ký trên controller. Các đường dẫn dưới đây là của máy lab ngày 2026-12-28.

```powershell
.\infrastructure\gns3\Start-LabProject.ps1 `
  -ProjectFile "$env:USERPROFILE\GNS3\projects\NetworkSec-N4.2\NetworkSec-N4.2.gns3" `
  -Gns3Vmx 'D:\Vmware\GNS3 VM\GNS3 VM.vmx' `
  -VmrunPath 'C:\Program Files (x86)\VMware\VMware Workstation\vmrun.exe' `
  -Gns3ServerPath 'D:\GNS3\gns3server.exe'
```

Launcher kiểm tra `vmrun -T ws list` và dùng cơ chế VMware của GNS3 2.2 để khởi động khi cần. Nó đối chiếu IP VMware Tools với compute `vm`, chờ HTTP `/v2/version` có cùng phiên bản controller, rồi mở đúng project ID đã đăng ký. Các lần chạy đồng thời dùng chung một khóa Windows. Chạy lại khi project đã mở chỉ kiểm tra trạng thái. Vòng chờ compute mặc định là 180 giây, với timeout riêng cho các lệnh con. Log nằm trong `%LOCALAPPDATA%\NetworkSec\gns3-startup.log`. Controller do launcher khởi động ghi vào `gns3-controller.log` cùng thư mục. Các node được khởi động theo thao tác vận hành project. [GNS3 API mở project](https://github.com/GNS3/gns3-server/blob/v2.2.61/docs/api/v2/controller/project/projectsprojectidopen.rst)

## Kết quả phục hồi ngày 2026-12-28

| Kiểm tra | Kết quả |
| --- | --- |
| Lỗi file access trước phục hồi | `vmrun start … nogui` trả mã `-1` khi runner dùng tài khoản sandbox ngoại tuyến. VMware chưa chạy VM và `vmware.log` không có phiên khởi động mới từ lần thử đó. |
| Kiểm tra từ tài khoản Windows sở hữu VM | VMX và cả hai VMDK đọc được, có quyền `Modify` kế thừa và thuộc tài khoản ADMIN. Cả ba file không có thuộc tính `ReadOnly`. Ổ D còn khoảng 590 GiB và ổ C khoảng 16 GiB. Lock VMX thuộc tiến trình `vmware.exe` đang chạy. Lock đĩa và bộ nhớ thuộc tiến trình `vmware-vmx.exe` của VM. VMware đã chạy đúng GNS3 VM khi kiểm tra lại. Dữ liệu phù hợp với hạn chế của runner trước đó. Vì lần kiểm tra sau bắt đầu khi VM đã chạy, chưa tái hiện cùng lệnh với một VM đã tắt để cô lập nguyên nhân của lỗi `-1`. |
| Mở project | Lần trước HTTP `409` xuất hiện khi compute còn từ chối TCP 80. Lần này `vmrun getGuestIPAddress` trả `192.168.121.128` và VMnet1 của Windows ở `192.168.121.1/24`. Hai API trả `2.2.61`, compute `vm` kết nối và `POST /v2/projects/{id}/open` trả `201`. Sau khi chạy từng node, API báo 10 node `started` và 10 link. |
| KVM và Windows | Intel Core i3-10105F hỗ trợ VT-x/EPT. Windows báo `HypervisorPresent=True` và VBS `2` dù mục BCD hiện đọc được là `hypervisorlaunchtype Off`. Hyper-V Role và Windows Hypervisor Platform ở trạng thái `Disabled`, Virtual Machine Platform `Enabled`. Các cờ firmware/SLAT do WMI trả `False` khi hypervisor đang chạy, vì vậy chưa kết luận trạng thái BIOS từ các cờ này. Log VMware hiện tại báo `ULM` và phát hiện Hyper-V. VMX không có `vhv.enable`; log lần bật nesting trước báo `Virtualized Intel VT-x/EPT is not supported on this platform`. [Thông số CPU Intel](https://www.intel.com/content/www/us/en/products/sku/203474/intel-core-i310105f-processor-6m-cache-up-to-4-40-ghz/specifications.html) |
| Kiểm tra launcher | PowerShell parser đạt. Hai lần chạy với VM đã sẵn sàng giữ nguyên project đang mở. Launcher từ chối VMX của Ubuntu vì không khớp VM của controller và kết thúc khi hết thời gian chờ một controller không phản hồi. Phép thử mô phỏng VM đã tắt ghi nhận đúng một yêu cầu khởi động và một yêu cầu mở project sau khi compute kết nối. Khởi động nguội trên lab thật chưa được kiểm tra. |

Lệnh đối chiếu gồm `whoami`, `Get-Acl`, `icacls`, `Get-Item`, `Get-CimInstance`, `Get-WindowsOptionalFeature`, `bcdedit /enum '{current}'`, `vmrun list`, `vmrun checkToolsState`, `vmrun getGuestIPAddress` và `Invoke-RestMethod` tới `/v2/version`, `/v2/computes` và `/v2/projects/{id}/nodes`. Log liên quan nằm ở `%APPDATA%\GNS3\2.2\gns3_server.log` và cạnh file VMX.

Hai CHR và pfSense chạy QEMU không có cờ KVM và đã mở console. Kiểm thử ping xác nhận lưu lượng giữa hai LAN và tới Ubuntu sau khi khởi động xong. Chưa xác nhận tải kéo dài hoặc `/dev/kvm` trong guest tại thời điểm kiểm tra này. Ba lựa chọn tương thích:

- Dùng QEMU software trên máy hiện tại cho bài lab nhỏ. Khởi động và xử lý gói sẽ tiêu tốn CPU hơn. Kiểm tra thêm khi tăng tải.
- Dùng compute Linux hoặc máy VMware riêng có KVM. Giữ cấu hình bảo mật Windows hiện tại và chuẩn bị đường quản trị, image và kết nối tới Ubuntu trước khi di chuyển.
- Xem xét nesting trên Windows hiện tại trong cửa sổ bảo trì riêng. Thay đổi hypervisor hoặc tính năng bảo mật có thể ảnh hưởng WSL và Docker Desktop, cần đánh giá trước và phê duyệt riêng. Phiên phục hồi này không thực hiện thay đổi host hay khởi động lại Windows.

### Sao lưu và rollback

Bản sao có SHA-256 đối chiếu gồm hai VMX và file project, lưu tại `%LOCALAPPDATA%\NetworkSecBackups\gns3-recovery-20261228-115951`. GNS3 giữ nguyên ID node, compute và link, đồng thời lưu ID runtime mới của `webterm-1` khi chạy node. NIC lab của Ubuntu nhận VMnet2 do GNS3 quản lý khi chạy; MAC, số card và NIC NAT giữ nguyên. GNS3 VMX giữ nguyên checksum. Không chỉnh ACL, xóa lock hoặc sửa đĩa/snapshot. Thay đổi repository gồm launcher, tài liệu VMware này và mục triển khai liên quan.

Dừng dùng launcher để quay lại luồng mở project của GNS3. Nếu cần phục hồi một file cấu hình, đóng project hoặc tắt đúng VM bằng shutdown bình thường trước khi dùng bản sao đã kiểm chứng. Xác nhận file cần khôi phục và tránh chép lại metadata runtime đang được controller sử dụng. [Checklist Ubuntu và GNS3](../../docs/ubuntu-deployment-checklist.md) · [Nguyên tắc rollback](../../docs/deployment.md#rollback-principle)

### Nghiệm thu khởi động nguội trong cửa sổ bảo trì

1. Xin phê duyệt riêng cho việc dừng lab. Ghi trạng thái compute, UUID project, trạng thái node và dịch vụ backend. Xác minh bản sao cấu hình và phương án khôi phục đã được duyệt trước cửa sổ bảo trì.
2. Đóng project và dừng GNS3 theo quy trình shutdown bình thường. Xác nhận bằng `vmrun -T ws list` rằng GNS3 VM đã tắt. Giữ các VM ngoài phạm vi nguyên trạng. Nếu shutdown không hoàn tất, dừng phép thử và giữ log.
3. Chạy launcher một lần từ tài khoản sở hữu VMware inventory. Đối chiếu log để thấy controller yêu cầu khởi động một lần, có đúng một GNS3 VM chạy, VMware Tools và compute báo cùng IP, HTTP API có cùng phiên bản, rồi project mới được mở. Ghi thời gian từng bước và lỗi nếu có.
4. Kiểm tra lại UUID, 10 node và 10 link. Khởi động các node theo trạng thái đã ghi, rồi kiểm tra console, đường truyền qua hai LAN và sức khỏe backend. Chạy lại launcher và xác nhận nó dùng VM đang chạy cùng project đã mở.
5. Nếu có lỗi, giữ log launcher, controller và VMware. Quay về luồng khởi động native, chờ compute kết nối rồi mở project hiện có. Chỉ phục hồi file cấu hình cụ thể từ bản sao đã xác minh nếu nguyên nhân đã được xác định và thao tác đã được phê duyệt.
