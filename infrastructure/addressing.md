# Địa chỉ và liên kết đang chạy

Nguồn đối chiếu gồm project JSON, `/export hide-sensitive` của RouterOS, `show ip` và startup VPCS, console pfSense, VMX và nghiệm thu Ubuntu. Các subnet VMnet là cấu hình của máy audit và có thể khác khi dựng máy mới.

| Thiết bị | Cổng | IPv4 hoặc vai trò | Gateway |
| --- | --- | --- | --- |
| pfSense | `e0` → `em0` WAN | DHCP từ NAT1 | `192.168.42.1` quan sát trong lab |
| pfSense | `e1` → `em1` LAN | `10.0.1.1/30` | `ROUTER1_GW=10.0.1.2` cho `192.168.10.100/32` |
| pfSense | `e2` → `em2` OPT1 | `10.0.2.1/30` | |
| Router-1 | `ether1` | `10.0.1.2/30` | `10.0.1.1` mặc định |
| Router-1 | `ether2` | `10.0.12.1/30` | OSPF point-to-point |
| Router-1 | `ether3` | `192.168.10.1/24` | OSPF passive |
| Router-2 | `ether1` | `10.0.2.2/30` | `10.0.2.1` mặc định |
| Router-2 | `ether2` | `10.0.12.2/30` | OSPF point-to-point |
| Router-2 | `ether3` | `192.168.20.1/24` | OSPF passive |
| Ubuntu | `ens33` | `192.168.10.100/24`, thu Syslog | `192.168.10.1` cho route lab |
| Ubuntu | `ens37` | DHCP; lease kiểm thử `192.168.3.133/24` | `192.168.3.2` mặc định |
| PC1 | `e0` | `192.168.10.11/24` | `192.168.10.1` |
| PC2 | `e0` | `192.168.10.12/24` | `192.168.10.1` |
| PC3 | `e0` | `192.168.20.13/24` | `192.168.20.1` |

OSPFv2 dùng area backbone `0.0.0.0`, Router ID `1.1.1.1` cho Router-1 và `2.2.2.2` cho Router-2. Bốn route tĩnh Ubuntu qua `192.168.10.1` lần lượt là `10.0.1.0/30`, `10.0.2.0/30`, `10.0.12.0/30` và `192.168.20.0/24`.

```mermaid
flowchart TD
  NAT[NAT1 nat0] ---|e0| PF[pfSense]
  PF ---|e1 ↔ ether1| R1[Router-1]
  PF ---|e2 ↔ ether1| R2[Router-2]
  R1 ---|ether2 ↔ ether2| R2
  R1 ---|ether3 ↔ e0| SW[Switch1]
  SW ---|e1 ↔ e0| PC1[PC1]
  SW ---|e2 ↔ e0| PC2[PC2]
  SW ---|e3 ↔ e0| UB[Ubuntu]
  SW ---|e4 ↔ eth0| WEB[webterm-1]
  R2 ---|ether3 ↔ e0| PC3[PC3]
```

Sơ đồ được dựng lại từ mười link trong snapshot GNS3. Switch1 dùng port access VLAN 1, các mapping cụ thể nằm trong thuộc tính `ports_mapping` của node.
