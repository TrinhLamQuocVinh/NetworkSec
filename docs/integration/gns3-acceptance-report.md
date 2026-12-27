# GNS3 and Telegram acceptance

**Live result — BLOCKED.** Read-only topology and mapping checks succeeded. This session had no
locally running GNS3/VMware process or confirmed operator-approved route to a running collector.
The topology file does not establish live node state, a RouterOS logging action, or delivery to a
Telegram chat.

## Read-only inventory

| Source | Observation | What it verifies |
| --- | --- | --- |
| Checked-in `gns3/topology/Network-Security-Monitoring-Lab.gns3` | Historical design with one MikroTik CHR, an eight-node inventory and seven links | Fixture topology and cabling tests |
| Local `NetworkSec-N4.2.gns3` project metadata | Two QEMU routers labeled `Router-1` and `Router-2`. The direct transit connects adapter 1, port 0 on both routers. Router-1 adapter 2 and Ubuntu adapter 0 connect to separate Switch1 ports. | Saved dual-router topology. Collector reachability and the RouterOS interface names require live confirmation. |
| `config/topology.yaml` and `config/correlation_rules.yaml` | The checked-in inventory and `ospf.links` list are empty. | A release operator must verify the target registry and matching endpoint tuples before claiming a merged two-reporter incident. |
| Local process and listener inventory | No running `gns3`, `gns3server` or `vmware-vmx` process and no local GNS3 port 3080 listener were observed. | No local live console or controller was available during the read-only check. |

The read-only check used `Get-Content -Raw -LiteralPath <project.gns3> | ConvertFrom-Json`
and only reported node labels, node types and link endpoints. The saved project SHA-256 is
`c96d266ecbffff78b7c9195e0b6e37b980b44c9c639452391e74ccfa639dbad2`. The checked-in lab, router
configurations and operational data were kept out of the rehearsal.

## Live release gates

| Acceptance item | Status | Operator evidence required |
| --- | --- | --- |
| RouterOS OSPF Down and Full recovery | BLOCKED | An approved observation window or existing recorded lifecycle, both router IDs, the area, actual interfaces and UTC times for each reporter |
| Real-device Syslog delivery and device identification | BLOCKED | An approved collector endpoint, the configured Syslog protocol and the sender peer address from both devices. Confirm catalog attribution by registry UUID and reported name. |
| PostgreSQL/Loki persistence and Grafana incident | BLOCKED | One shared incident ID with both DOWN observations, preserved lifecycle/evidence and a provisioned Grafana view for that incident. Confirm the incident resolves only after the required Full reports. |
| Telegram delivery and duplicate prevention | BLOCKED | Explicit approval for a private test chat and configured test bot. Verify one notification for a qualifying incident and an update on recovery. Record delivery and deduplication outcomes without chat IDs or tokens. |

## Operator procedure

1. Confirm the project, collector IP and bind address with the operator. Compare the saved transit
   link with the live RouterOS adjacency. Record the actual RouterOS version, scope, area, router IDs,
   advertised device names, interfaces, collector peer addresses and registry UUIDs. Use the
   read-only checks in the [Ubuntu and GNS3 checklist](../ubuntu-deployment-checklist.md).
2. Observe ordinary device logging first. Check collector file size and checkpoint progress, then
   query the operational catalog in the same UTC window using the observed device names. Verify
   both PostgreSQL catalog attribution and Loki payload availability through the API.
3. During the approved window, observe an existing Down/Full lifecycle or ask the operator to
   arrange the controlled interruption. Check both observations, one incident and one evidence
   history in PostgreSQL and Grafana. Verify the recovery behavior against the actual endpoint mapping.
4. Use an approved Telegram test chat only. Verify the incident notification and recovery update
   alongside the outbox/delivery status. Do duplicate replay on the isolated test stack.

The regression suite exercises synthetic OSPF fixtures, TCP/UDP input, cross-reporter incident
linking, evidence, replay and fake Telegram delivery in the isolated pipeline. The real-device and
live Telegram gates remain blocked.
