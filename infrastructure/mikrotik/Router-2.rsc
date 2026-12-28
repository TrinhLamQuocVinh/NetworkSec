# Exported from live RouterOS 7.24.6 with hide-sensitive
# Scope: network and logging configuration
# 2026-12-28 operator follow-up: UDP forwarding was configured and N42-DEVICE-R2-20261228 was emitted.
# Acceptance target: 192.168.10.100:5514/UDP from 192.168.20.1. Collector receipt is unverified.
# The active logging action and rules were not re-exported. See docs/evidence/gns3-validation/2026-12-28-live-acceptance.md.
/interface ethernet set [ find default-name=ether1 ] disable-running-check=no
/interface ethernet set [ find default-name=ether2 ] disable-running-check=no
/interface ethernet set [ find default-name=ether3 ] disable-running-check=no
/interface ethernet set [ find default-name=ether4 ] disable-running-check=no
/interface ethernet set [ find default-name=ether5 ] disable-running-check=no
/interface ethernet set [ find default-name=ether6 ] disable-running-check=no
/interface ethernet set [ find default-name=ether7 ] disable-running-check=no
/interface ethernet set [ find default-name=ether8 ] disable-running-check=no
/routing ospf instance add name=ospf-v2 router-id=2.2.2.2
/routing ospf area add instance=ospf-v2 name=backbone
/ip address add address=10.0.2.2/30 interface=ether1 network=10.0.2.0
/ip address add address=10.0.12.2/30 interface=ether2 network=10.0.12.0
/ip address add address=192.168.20.1/24 interface=ether3 network=192.168.20.0
/ip route add dst-address=0.0.0.0/0 gateway=10.0.2.1
/routing ospf interface-template add area=backbone interfaces=ether2 type=ptp
/routing ospf interface-template add area=backbone interfaces=ether3 networks=192.168.20.0/24 passive
/system identity set name=Router-2
