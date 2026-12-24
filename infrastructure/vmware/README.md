# VMware Workstation

[Thông số đã kiểm tra trong VMX và trên Windows](windows-lab.yaml). Đây là bảng tham chiếu cấu hình dành cho máy mới. Tạo VMware VM Ubuntu Server 64-bit với 2 vCPU, 4096 MiB, disk 60 GiB và đúng hai NIC e1000. Cài VMware Tools trong guest.

- GNS3 dùng `ethernet0` qua uBridge và VMnet host-only do GNS3 cấp. Cấp VMnet host-only riêng cho lab, DHCP tắt. Trên máy nguồn GNS3 cấp VMnet2. Để GNS3 nối adapter `0/0` với `Switch1 e3`.
- Tại Workstation, chọn **NAT** cho **Network Adapter 2** và bật **Connect at power on**. Tại node VMware trong GNS3 giữ **Adapters = 2**, bỏ **Allow GNS3 to override non custom VMware adapter**, dùng **Send the shutdown signal** và giữ `e1` không nối link. Dùng VMX local của VM mới khi tạo project.
- Trên Windows, chạy `ipconfig` và kiểm tra VMnet8. Trong Ubuntu đọc `ip -br link`, đối chiếu MAC của từng adapter với VMX cục bộ rồi điều chỉnh tên NIC trong Netplan nếu khác. Các MAC trong snapshot dùng để đối chiếu máy nguồn. Tránh sao chép MAC đó sang máy mới.
- GNS3 VM trên máy nguồn dùng host-only cho management và NAT cho lưu lượng ra ngoài. Giữ các adapter của GNS3 VM riêng với NIC GNS3-controlled của Ubuntu. [Tích hợp VMware VM trong GNS3](https://docs.gns3.com/docs/emulators/adding-vmware-vms-to-gns3-topologies).
