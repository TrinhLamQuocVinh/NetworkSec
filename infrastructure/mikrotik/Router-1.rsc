# Exported from live RouterOS 7.24.6 with hide-sensitive
# Scope: network and logging configuration
/interface ethernet set [ find default-name=ether1 ] disable-running-check=no
/interface ethernet set [ find default-name=ether2 ] disable-running-check=no
/interface ethernet set [ find default-name=ether3 ] disable-running-check=no
/interface ethernet set [ find default-name=ether4 ] disable-running-check=no
/interface ethernet set [ find default-name=ether5 ] disable-running-check=no
/interface ethernet set [ find default-name=ether6 ] disable-running-check=no
/interface ethernet set [ find default-name=ether7 ] disable-running-check=no
/interface ethernet set [ find default-name=ether8 ] disable-running-check=no
/routing ospf instance add name=ospf-v2 router-id=1.1.1.1
/routing ospf area add instance=ospf-v2 name=backbone
/ip address add address=10.0.1.2/30 interface=ether1 network=10.0.1.0
/ip address add address=10.0.12.1/30 interface=ether2 network=10.0.12.0
/ip address add address=192.168.10.1/24 interface=ether3 network=192.168.10.0
/ip route add dst-address=0.0.0.0/0 gateway=10.0.1.1
/routing ospf interface-template add area=backbone interfaces=ether2 type=ptp
/routing ospf interface-template add area=backbone interfaces=ether3 networks=192.168.10.0/24 passive
/system identity set name=Router-1
