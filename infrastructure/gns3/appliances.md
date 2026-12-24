# Appliance và image của project nguồn

Project nguồn dùng GNS3 2.2.61, lược đồ revision 9. QEMU dùng `/bin/qemu-system-x86_64` trên GNS3 VM. Ubuntu chạy trên VMware local của Windows. Project JSON giữ thông số CPU, RAM, kiểu adapter, số adapter, tên image và checksum mà GNS3 yêu cầu. Checksum MD5 ghi dưới đây để nhận diện image trong GNS3.

| Node | Loại, phiên bản | Dependency nguồn |
| --- | --- | --- |
| Router-1, Router-2 | MikroTik CHR 7.24.6, QEMU x86_64, 1 vCPU, 384 MiB, 8 `virtio-net-pci` | `chr-7.24.6.img` MD5 `d5f115c8801e855131b443cba9f2be41` |
| pfSense-Firewall-1 | pfSense CE 2.9.2-RELEASE, QEMU x86_64, 1 vCPU, 1024 MiB, 3 `e1000` | `pfSense-Firewall-hda.qcow2` MD5 `f692998d6a8ef3970a3aa833070b2a53`; snapshot còn tham chiếu `netgate-installer-v1.2-RELEASE-amd64.iso` |
| Ubuntu64-bit-1 | Ubuntu Server 26.04.1 LTS, VMware local, 2 vCPU, 4096 MiB, 2 `e1000` | VMX trên máy mới, điền bằng `New-LabProject.ps1`; VMware Tools chạy trong guest |
| NAT1, Switch1, PC1–PC3 | Appliance đi kèm GNS3/GNS3 VM | Built-in NAT, Ethernet switch, VPCS và startup riêng từng PC |
| webterm-1 | Docker trên GNS3 VM | `gns3/webterm:latest` đúng theo tag trong project nguồn. Digest runtime chưa xác minh. |

Lấy CHR từ [MikroTik](https://mikrotik.com/download) và bộ cài pfSense từ [Netgate](https://www.pfsense.org/download/). Image `pfSense-Firewall-hda.qcow2` là disk lab riêng. Khi không có bản sao image được phép sử dụng, cài cùng phiên bản vào disk mới rồi phục hồi cấu hình trên môi trường tách riêng. Image, ISO và VM disk do operator cung cấp ngoài Git. Snapshot giữ tag webterm quan sát được để người dựng lab biết chính xác dependency chưa pin.
