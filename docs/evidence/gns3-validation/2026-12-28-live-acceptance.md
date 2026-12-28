# NetworkSec-N4.2 live acceptance, 2026-12-28

This is live evidence for the separate Ubuntu deployment that ran the scoped December 28 images and
Grafana provisioning. The main-based integration candidate requires its own live deployment approval
and acceptance. [Integration results](../../integration/live-e2e-to-main.md) ·
[Current handoff](../../handoff/CODEX_HANDOFF.md#main-integration-checkpoint-2026-12-28)

The latest [Ubuntu validation attempt](../../integration/live-e2e-to-main.md#ubuntu-validation-checkpoint)
prepared an isolated transfer and stopped at SSH authentication. This checkpoint adds no candidate
live acceptance to the previously recorded three-device result.

The [account transfer checkpoint](#account-transfer-checkpoint) supersedes the older live snapshots
below where their status differs.

The opening results describe the pre-rollout baseline. The [processor-only rollout and controlled device acceptance](#processor-only-rollout-and-controlled-device-acceptance) section records the current deployment and its remaining acceptance checks.

The lab is ready to demonstrate routing, Compose health, receipt of actual RouterOS logging-audit traffic, and synthetic Syslog normalization and persistence. Both RouterOS OSPF adjacencies are Full per operator evidence. Six Compose services are healthy. Distinct synthetic TCP and lab-facing UDP records are in rsyslog, Loki, PostgreSQL and the Grafana data view. Eight RouterOS logging-rule audit notices reached the collector and its deployed parser classified them as unknown. A local parser change passed regression and read-only replay checks. It was not deployed. pfSense Syslog, rendered Grafana panels and external alert delivery remain outside the verified demo scope.

## Results

| Area | Status | Evidence |
| --- | --- | --- |
| VMware and host-only network | PASS | VMware listed GNS3 VM and Ubuntu. VMware Tools reported GNS3 VM at 192.168.121.128. TCP 80 and the guest version endpoint responded from Windows. |
| Controller and topology | PASS | Both controller and guest returned HTTP 200 for v2/version and reported 2.2.61. Compute vm reported connected=True. The existing project reported 10 started nodes and 10 links. |
| Console transport | PASS | Router-1 and Router-2 TCP 5000 and 5002, VPCS TCP 5007, 5009 and 5011, and both VNC ports opened. pfSense and webterm sent RFB 003.008. |
| RouterOS authentication, OSPF and routes | PASS | The operator authenticated on both routers and verified reciprocal Full adjacency, active remote LAN routes and both default gateways. See operator-provided evidence below. |
| RouterOS remote Syslog configuration | PASS | Authenticated console output supplied by the operator shows both routers use the built-in remote action. It targets 192.168.10.100:5514/UDP with the expected source address, default wire format and four topic rules. No networksecudp action exists. |
| Persistent disk attachment | PASS | Both routers are running with separate per-node hda_disk.qcow2 attachments under the original project and node IDs. No temporary snapshot flag appeared in either launch command. |
| Overlay continuity and backing chains | NOT TESTED | The saved project, archive and repository agree on node IDs and image reference. This update did not inspect the disk chains or compare live overlay contents. |
| GNS3 guest KVM and QEMU mode | PASS | The guest has no vmx or svm flag, no /dev/kvm and no loaded KVM modules. Its GNS3 configuration explicitly sets enable_kvm=false. The QEMU nodes are running with default TCG software emulation. |
| SSH master and local forwards | PASS | Both authenticated masters responded to OpenSSH's control check. The Ubuntu master accepted loopback-only port forwards. |
| SSH remote-command channels | PASS | Standard multiplexed command sessions failed with a connection reset. OpenSSH's supported control proxy mode opened remote command sessions on the two already-authenticated masters. [OpenSSH multiplexing protocol](https://github.com/openssh/openssh-portable/blob/master/PROTOCOL.mux) |
| pfSense WebGUI from the lab | PASS / BLOCKED | Ubuntu reached the TLS endpoint at 10.0.1.1:443 and observed the self-signed WebGUI certificate. Its SAN is pfSense-6b2d0c0e27cb5. Using this name removed the name mismatch, but strict HTTPS still exited 60 because the certificate is untrusted. |
| Backend service endpoints | PASS | Dashboard /health and Grafana /api/health returned HTTP 200. Grafana reported database ok. Loki /ready and its query endpoint returned HTTP 200. PostgreSQL replied to an SSL negotiation request at the forwarded Ubuntu loopback port. |
| Ubuntu interfaces, route tables and Compose service health | PASS | ens33 has 192.168.10.100/24 and ens37 has 192.168.3.133/24. The default route uses ens37 and both transit subnets and the remote LAN route use 192.168.10.1 on ens33. Dashboard, Grafana, Loki, PostgreSQL, processor and rsyslog all reported healthy. The processor heartbeat check exited 0. |
| Parsing, correlation and catalog fixture tests | PASS | The targeted pytest run returned exit code 0. The repository fast suite reported 292 passed, 38 skipped and 1 deselected. Ruff lint and format checks passed, as did mypy for 71 files. These were local software checks. |
| Syslog listener and synthetic TCP/UDP | PASS | Both TCP and UDP are published on 192.168.10.100:5514. One labeled message per transport reached the rsyslog spool, was normalized and persisted in Loki and PostgreSQL. |
| UDP management-address negative check | PASS | The collector binds the lab address only. No matching record appeared after a separately labeled probe to 192.168.3.133:5514. |
| Router-generated UDP Syslog receipt | PASS | Four RouterOS logging-rule audit notices from 192.168.10.1 and four from 192.168.20.1 reached the processor spool. The earlier script markers had zero matches. |
| Synchronized marker delivery | INCONCLUSIVE | The capture window was announced and all three observers were ready. No matching UDP arrived at the GNS3 uplink, ens33 or Docker bridge. Neither marker reached rsyslog. Console emission during the window has not been confirmed. |
| Router marker processing and normalized fields | NOT APPLICABLE | Script markers validate transport. A format test confirmed they are intentionally outside the supported event types. |
| RouterOS logging-rule audit normalization | FAIL (deployed), PASS (candidate) | The deployed processor dead-lettered the eight captured audit notices as unsupported_format. A read-only replay against the candidate parser normalized all eight as configuration_change. |
| Router markers in PostgreSQL, Loki and Grafana data | BLOCKED | Exact searches returned zero catalog rows, zero Grafana view rows and zero Loki rows for each marker. These checks depend on receipt and a supported normalization format. |
| pfSense Syslog configuration and delivery | BLOCKED | The lab reaches pfSense TLS, but no trusted authenticated management session was available to apply the setting. SSH on LAN port 22 timed out. The collector has no pfSense marker. |
| Grafana provisioning and panel data | PASS | Grafana health reported database ok. Four dashboards are present in the provisioned directory. Both synthetic events are present in PostgreSQL's Grafana view and an equivalent Loki query counts two events. |
| Rendered Grafana panels | BLOCKED | The Grafana dashboard API returned HTTP 401 without application authentication. An operator session is required to verify rendering. |
| Controlled incident, recovery and notification workflows | PASS | 42 isolated tests passed on the integrated backend revision. They exercised OSPF incident opening and recovery, processor behavior, alert notification handling and a simulated Telegram gateway. |
| Actual incident and external alert delivery | NOT TESTED | The healthy live lab was left running. The Compose inventory contains six services and no notification bot. No external recipient was contacted. |
| Startup launcher | PASS | PowerShell parser check and code review passed. The existing warm and simulated startup results are recorded in the VMware runbook. |
| Real cold start | NOT TESTED | The lab stayed running. Use the separately approved [maintenance procedure](../../../infrastructure/vmware/README.md#nghiệm-thu-khởi-động-nguội-trong-cửa-sổ-bảo-trì). |

## Operator-provided routing evidence

| Router | Neighbor | Local LAN | Active OSPF route | Default gateway |
| --- | --- | --- | --- | --- |
| Router-1 | Full, router ID 2.2.2.2, address 10.0.12.2 | 192.168.10.0/24 | 192.168.20.0/24 via 10.0.12.2 | 10.0.1.1 |
| Router-2 | Full, router ID 1.1.1.1, address 10.0.12.1 | 192.168.20.0/24 | 192.168.10.0/24 via 10.0.12.1 | 10.0.2.1 |

## Supporting output

The control checks ran with Git OpenSSH using the respective socket and the -O check option.

~~~text
gns3: exit=0 Master running (pid=768)
ubuntu: exit=0 Master running (pid=769)
mux_client_request_session: read from master failed: Connection reset by peer
ordinary remote command exit=255
remote commands with OpenSSH -O proxy: exit=0 on both guests
~~~

~~~text
Dashboard /health HTTP 200, status=ok
Grafana /api/health HTTP 200, version=13.3.4, database=ok
Loki /ready HTTP 200
PostgreSQL: server answered its SSL negotiation probe
Compose: dashboard, grafana, loki, postgres, processor, rsyslog all running and healthy
Syslog: TCP LISTEN and UDP UNCONN at 192.168.10.100:5514
Processor heartbeat: exit=0
pfSense HTTPS from Ubuntu using the certificate name: self-signed certificate (curl exit 60)
pfSense presented certificate SHA256: 61E1D5E0C3E86A3BF88B78994E46FFB745181079EC8A26764771EFDD131E0480
GNS3 VM: no vmx/svm, no /dev/kvm, no KVM modules, enable_kvm = false
~~~

~~~text
Synthetic TCP marker: N42-SYNTH-TCP-20261228T053035Z
Loki event ID: 4903a9843701c9b171595aa4f0a673b02b5e30ca3dcf92eb796f7f4f633af481
Synthetic lab UDP marker: N42-SYNTH-UDP-LAB-20261228T053623Z
Loki event ID: 98b31a0c56dbb352b3c7b263971f7e1fa8c1a7e15ad2c5dd242af1fc8729e32c
Both: schema_version=1.1 vendor=mikrotik event_type=routing_neighbor_state_change current_state=2-WAY
Both: one rsyslog envelope, present in PostgreSQL event_catalog and kpi_event_facts
Grafana-compatible Loki query: 2 matching synthetic events
Loki last-hour query: 0 matching non-synthetic records for either RouterOS OSPF router ID
Synthetic UDP management marker: N42-SYNTH-UDP-MGMT-20261228T053324Z, no normalized match
~~~

### Device marker follow-up

The operator confirmed that the following two messages were emitted on RouterOS. The collector was queried through the authenticated Ubuntu SSH proxy. Both source IPs replied to a single ICMP echo from Ubuntu. The bounded header-only check on the GNS3-to-Ubuntu bridge ended with 0 packets decoded, 2 received by the filter and 0 kernel drops. A second 40-second, header-only capture on the Windows VMnet2 lab adapter recorded 0 UDP datagrams matching either router or pfSense as a source and destination 192.168.10.100 on port 514 or 5514. These windows did not identify either marker or establish where forwarding failed.

| Marker | Expected source | Raw spool | Processor input | Dead letters | PostgreSQL | Loki | Grafana view |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| N42-DEVICE-R1-20261228 | 192.168.10.1 | 0 | 0 | 0 | 0 | 0 | 0 |
| N42-DEVICE-R2-20261228 | 192.168.20.1 | 0 | 0 | 0 | 0 | 0 | 0 |

The deployed backend identified itself as commit `86a1b62`. Feeding constructed RouterOS `script,info` examples containing each marker to that processor's parser produced `unknown / unsupported_format` and no normalized event. This was a format check. The real device markers did not reach the spool. If they arrive, use raw receipt and source address to accept the device-to-collector path. Use a supported device event separately for live normalization.

The isolated suite ran with `pytest -q tests/test_ospf_correlation.py tests/test_ospf_notifications.py tests/test_aggregated_notifications.py tests/test_processor.py tests/test_ospf_observability.py` in the integrated backend worktree and returned `42 passed in 17.60s`. It used simulated notification delivery. The synthetic collector records are intermediate OSPF state changes and do not count as security incidents. A current read-only PostgreSQL check returned two synthetic KPI rows, zero OSPF incidents and zero aggregate alerts.

~~~text
http://192.168.121.128/v2/version HTTP 200, version 2.2.61
http://localhost:3080/v2/version HTTP 200, version 2.2.61
compute local: localhost:3080 connected=True
compute vm: 192.168.121.128:80 connected=True
Nodes=10 Links=10
~~~

Project UUID is 9daf8d86-4bd1-4bd0-8898-a125e3eac128. The controller node inventory and compute QEMU node details returned these attachments.

| Router | Original node UUID | Attached overlay relative to the project directory |
| --- | --- | --- |
| Router-1 | d2f09cf2-5940-46fa-ae80-9e395d2c9108 | project-files/qemu/d2f09cf2-5940-46fa-ae80-9e395d2c9108/hda_disk.qcow2 |
| Router-2 | a34c13f8-77bb-410c-8882-448b2d0eec71 | project-files/qemu/a34c13f8-77bb-410c-8882-448b2d0eec71/hda_disk.qcow2 |

Both node definitions reference chr-7.24.6.img and template MD5 d5f115c8801e855131b443cba9f2be41. That MD5 is the declared template checksum. The bytes in the live overlay were not compared. Before the follow-up annotations, each repository .rsc was SHA-256 matched to its copy in the operator's 2026-12-24 infrastructure backup.

## Next checks

Preserve the [observed RouterOS forwarding configuration](#routeros-forwarding-as-observed). Check any repeated marker capture at the uplink, ens33, Docker bridge and collector before changing configuration. Use the [pfSense Syslog procedure](../../../infrastructure/pfsense/README.md#remote-syslog-trong-lab) in an authorized session. Verify the [Network Event Operations dashboard](http://127.0.0.1:13000/d/network-event-operations) with an authenticated operator session. Live incident transitions and external alert tests need a scoped scenario and approved test recipient. [Deployment checklist](../../ubuntu-deployment-checklist.md).

## RouterOS forwarding as observed

The operator's authenticated console output shows that both routers use the built-in remote action. Both actions target 192.168.10.100:5514/UDP in the main VRF and send the RouterOS default wire format. Router-1 binds to 192.168.10.1 and Router-2 to 192.168.20.1. Each action has the same four topic rules: info, warning, error and critical, with empty prefix and regex. No networksecudp action or rule exists on either router. The provided listing did not explicitly include the disabled flag. The four older rule-add notices from each router independently name remote as the action. Preserve this configuration while testing.

The earlier instructions to create a separate networksecudp action are superseded by this verified configuration. For rechecking, print the remote action and its associated rules from the two authenticated RouterOS consoles. [RouterOS logging format](https://manual.mikrotik.com/docs/diagnostics-monitoring-and-troubleshooting/log/)

## Supported formats and parser audit

| Input | Deployed behavior |
| --- | --- |
| RouterOS console login failure | Parses the dated console form with the expected login-failure grammar. |
| RouterOS OSPFv2 neighbor state transition | Parses supported console and timestamped remote BSD/ISO records with the recognized adjacency fields. Headerless default-format transitions are outside the tested support. |
| RouterOS headerless system,info logging-rule addition | Four captured records per router reached the envelope spool and were dead-lettered as unsupported_format. The local candidate recognizes only the observed console audit record ending in a /system logging add command. |
| RouterOS script,info test marker | A transport probe. Remains unsupported for normalization. |
| pfSense firewall block | Supports the timestamped pfSense-branded IPv4 filterlog[PID] CSV block records in the fixtures, with the documented protocol, address and port positions. |
| pfSense generic system message or operator logger marker | Can prove forwarding once received. Does not match the deployed filterlog parser. |

The local candidate reclassified all eight existing RouterOS audit records in a read-only replay. It uses receipt time because these records have no event timestamp, and the collector's source host because the wire format carries no hostname. It retains schema 1.0 and classifies the record as a low-severity configuration change, with a short message independent of the actor and command arguments. It does not add a correlation rule or change existing OSPF, login, or pfSense behavior. The deployed revision and historical dead-letter rows remain intact. The fast suite reported 297 passed, 38 skipped and one deselected. Ruff lint and format and mypy passed.

The repository fixture is reconstructed from the captured structure with a fictional operator and example fields. No original device log payloads or credentials were placed in Git. [MikroTik configuration audit format](https://manual.mikrotik.com/docs/diagnostics-monitoring-and-troubleshooting/log/#find-out-who-changed-the-configuration) and [Netgate filterlog format](https://docs.netgate.com/pfsense/en/latest/monitoring/logs/raw-filter-format.html).

## Synchronized RouterOS trace

The collector's Docker UDP port is published at 192.168.10.100:5514. The running rsyslog container has a UDP socket on port 5514. The trace uses the existing GNS3 uplink and Ubuntu ens33, and observes the Docker bridge before the rsyslog spool. Coordinate any repeat with the console operator before starting. Use one unique marker per router. Record only marker IDs, headers, stage counts and sanitized parse outcomes.

The synchronized window started at approximately 05:59:40 UTC. The observer on GNS3 eth0 captured zero matching UDP frames. The ens33 and Docker bridge observers reported zero matching markers. Neither marker appeared in raw.log, processor.jsonl or the dead-letter store.

| Coordinated marker | GNS3 uplink | Ubuntu ens33 | Docker bridge | Raw spool |
| --- | ---: | ---: | ---: | ---: |
| N42-CAP-R1-20261228T055940Z | 0 | 0 | 0 | 0 |
| N42-CAP-R2-20261228T055940Z | 0 | 0 | 0 | 0 |

Console emission has not been confirmed for this window, so these zero counts do not isolate a delivery fault. Docker confirms the port publish at 192.168.10.100:5514/UDP and the rsyslog namespace socket at 0.0.0.0:5514. The eight collector-confirmed audit notices prove a working path for those datagrams. The Ubuntu observers used a temporary, read-only container with only packet-capture capability, removed after the window. No persistent capture or application data was changed.

### Synthetic UDP and PostgreSQL catalog checks

The lab-facing synthetic UDP check already passed. To repeat it in a later acceptance window, run this once inside Ubuntu after confirming the listener. It uses documentation addresses, a unique synthetic hostname and an intermediate OSPF state. Record the printed marker and look up the matching normalized Loki record.

~~~bash
python3 - <<'PY'
from datetime import datetime, timezone
import socket

now = datetime.now(timezone.utc)
marker = f"N42-SYNTH-UDP-{now:%Y%m%dT%H%M%SZ}"
stamp = now.isoformat(timespec="seconds").replace("+00:00", "Z")
message = (
    f"<134>{stamp} {marker} route,ospf,info "
    "synth { version: 2 router-id: 192.0.2.201 } area { 0.0.0.0 } "
    "interface { p2p 192.0.2.9%test0 } neighbor { router-id: 192.0.2.202 state: Init } "
    "state change to 2-Way"
)
with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as client:
    client.sendto(message.encode("ascii"), ("192.168.10.100", 5514))
print(marker)
PY
~~~

In the existing Compose project, use the configured PostgreSQL container to query only the synthetic event ID and check the processor heartbeat.

~~~bash
docker compose exec -T processor python -m app.processor.healthcheck
docker compose exec -T postgres sh -c 'exec psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' <<'SQL'
SELECT event_id, vendor, event_type
FROM event_catalog
WHERE event_id IN (
    '4903a9843701c9b171595aa4f0a673b02b5e30ca3dcf92eb796f7f4f633af481',
    '98b31a0c56dbb352b3c7b263971f7e1fa8c1a7e15ad2c5dd242af1fc8729e32c'
);
SQL
~~~

## Changes and rollback

This follow-up updated this report and the pfSense procedure, and added the local parser change, sanitized fixture and regression cases. The executable RouterOS export lines match the archived copies. The existing loopback forwards expose Dashboard API on 18000, Grafana on 13000, Loki on 13100, pfSense TLS on 18443, TCP Syslog on 15514 and PostgreSQL on 15432, all bound to 127.0.0.1. No live parser rollout or lab configuration change was made. Local rollback consists of reverting the parser branch, its fixture and tests, and the associated documentation. Cancel the temporary forwards using OpenSSH's control command or close the master after acceptance. No commits or pushes were made.

## Continuation checkpoint, 2026-12-28 06:13 UTC onwards

| Check | Result |
| --- | --- |
| Worktrees and SSH | Primary HEAD remains `66ecc78` with the same unstaged and untracked paths. The clean main worktree and Ubuntu checkout are both at `86a1b62`. Both existing SSH masters accepted `-O check` and bounded `-O proxy` commands. All six loopback forwards are still listening. |
| Running lab | VMware 17.6.3 lists both VMs. GNS3 controller and guest report 2.2.61, both computes connected, and the registered project has 10 started nodes and 10 links. The transit and collector link IDs and endpoints match. The latest authenticated RouterOS OSPF observations still come from the previous operator check. |
| Ubuntu | All six Compose services are healthy and the processor heartbeat passed. TCP and UDP still publish on `192.168.10.100:5514`. The checkpoint and spool size both read 4,422 bytes at the check. Dashboard, Grafana and Loki returned HTTP 200 on their health or readiness paths. |
| Running parser | The processor module SHA-256 matches the Git blob at `86a1b62`. The live image and its local tag point to `sha256:713086ff20a17b5eedf736400a49dd834b15f0cca4a9891356d4bbb931c927aa`. Both the dashboard and the processor use that image. |
| Current storage evidence | Four historical RouterOS audit dead letters remain for each router source. Router audit catalog rows for the acceptance date, OSPF incidents and aggregate alerts were all zero at the check. The two synthetic control IDs remain in PostgreSQL `event_catalog`, `kpi_event_facts` and Loki, with one Loki match per marker. |
| Integration prerequisites | No registered Syslog source matches the two routers or pfSense. The live configuration has zero mapped OSPF links and zero topology nodes. The currently enabled configuration-change rule has threshold 1 and medium alert severity. A newly normalized audit may create a live internal alert despite its low event severity. The bot was not running. |
| Candidate on the deployed base | A temporary source copy of `86a1b62` with only the parser, fixture and regression changes passed 80 focused tests and 307 fast tests with 46 deselected. Ruff and mypy passed. Pytest emitted one Starlette TestClient deprecation warning. The Windows Docker Desktop daemon was unavailable. No disposable Compose integration was rerun for this candidate. |
| pfSense and Grafana | pfSense presented the same certificate fingerprint and DNS SAN as the handoff. Trusted authenticated access and Syslog receipt remain pending. Grafana has four provisioned dashboards, including UID `network-event-operations`. The dashboard API returned HTTP 401 without a session, so authenticated rendering remains pending. |

The older deployment, infrastructure and Phase 7 guides include earlier topology and acceptance status. The live GNS3 and Ubuntu checks above agree with the latest handoff on topology, access paths, deployed revision and baseline service health.

The proposed rollout uses a versioned candidate image based on the verified running image and replaces only the processor. Before the change, verify the retained image and a consistent protected backup. Keep the current Compose project, volume mounts and checkpoint. After the change, check the processor module hash, heartbeat and checkpoint, then correlate a newly observed device event per approved source across the spool, processor receipt, PostgreSQL and Loki. If the processor fails health or checkpoint validation, restore the verified old image for that service. Historical dead-letter replay needs separate approval. The active configuration-change rule makes live event generation a separate acceptance decision.

The synchronized RouterOS marker window remains inconclusive until local emission is confirmed. A fresh window needs both operator consoles ready. Live incident and recovery remain pending. The existing isolated incident tests and intermediate synthetic controls cover their recorded scopes.

## Processor-only rollout and controlled device acceptance

The operator authorized the processor-only rollout, rollback on acceptance failure, and one controlled logging-rule audit event per router with internal test alerts. The processor cutover passed at 06:24:05 UTC on 2026-12-28. The existing Ubuntu checkout stayed at `86a1b6274ae053066d0333766ba811a4792905ad`.

| Check | Result |
| --- | --- |
| Verified base and rollback | The previous image and rollback tag refer to `sha256:713086ff20a17b5eedf736400a49dd834b15f0cca4a9891356d4bbb931c927aa`. The rollback tag is `network-event-management:n42-rollback-713086ff20a1`. The image archive's OCI index and reachable descriptors were verified against the running image. The rollback image also passed the isolated baseline parser smoke test. |
| Protected backup | Backup verification finished at 06:21:58 UTC. Both SQLite copies passed integrity checks. Both spool copies matched the live file prefixes. The PostgreSQL custom dump passed archive listing and extraction checks. A checksum manifest covers those files and the image archive. The protected release directory is `/home/ubuntu/.local/state/networksec/releases/n42-routeros-audit-20261228T062034Z-EdWXNk`. |
| Candidate image | `network-event-management:n42-routeros-audit-02fdb832d840` resolved to `sha256:b960e9f8a868266759267e8172262b0536bcb6ace641c71c161779783e772083`. The image adds one parser layer to the old runtime. The running parser SHA-256 is `02fdb8322d840816aec31aba19934375482e8fec3f510cd05032d646a28d5321`. An isolated, network-disabled smoke test passed for the supported audit fixture and the rejection cases. |
| Scope | Processor container `89f2a70eb612` was replaced by `619c245e2143`. Dashboard, Grafana, Loki, PostgreSQL and rsyslog kept their container IDs, images, start times and restart counts. All six services reported healthy. Syslog TCP and UDP remained published on `192.168.10.100:5514`. |
| Checkpoint and backlog | At cutover the checkpoint and complete spool position both read 4,422 bytes. The candidate preserved the inode and mount mappings, byte-for-byte spool prefixes, all eight historical dead letters and both previous processor receipts. The processor heartbeat advanced at 06:23:53 and 06:24:01 UTC. There was no backlog at cutover. The two fresh, approved device events are the follow-up processing check. |
| Rollback status | Automatic rollback was armed for the processor cutover and was not triggered. The first attempt stopped at a read-only preflight because its check used the wrong SQLite heartbeat status label. The original processor remained healthy while the check was corrected to `healthy`. |
| Grafana | Grafana remained healthy, and the two older synthetic KPI rows are in the backing PostgreSQL view. PostgreSQL has no non-superuser login with access to the KPI view, including the documented `networksec_kpi` example. Actual datasource configuration and authenticated panel rendering require operator verification. |
| pfSense | Direct lab HTTPS returned 200 with the expected public certificate and matching hostname using explicit per-request trust. The Windows loopback URL still failed native trust. Operator authentication and confirmed forwarding remain pending. |

The existing Ubuntu Compose project and the original volume names remain canonical. The release wrapper selects `NETWORKSEC_APP_IMAGE` only for the processor operation. Keep that selection for a future processor recreation until the parser is released through the normal source build. The default image tag still refers to the verified baseline shared with the dashboard.

If a rollback is authorized, the release wrapper below targets only the processor, uses the verified rollback tag, and checks health, mount identity, retained spool bytes and historical receipts. Preserve the existing volumes and current checkpoint during an image rollback. The saved databases and spool copies are recovery evidence.

```bash
bash /home/ubuntu/.local/state/networksec/releases/n42-routeros-audit-20261228T062034Z-EdWXNk/deploy.sh rollback
```

### Coordinated device acceptance

| Marker | Expected source | Scope |
| --- | --- | --- |
| `N42-AUD-R1-20261228T062405Z` | `192.168.10.1` | Approved temporary disabled logging rule, one addition notice, followed by targeted cleanup. |
| `N42-AUD-R2-20261228T062405Z` | `192.168.20.1` | Approved temporary disabled logging rule, one addition notice, followed by targeted cleanup. |
| `N42-PF-20261228T062405Z` | `10.0.1.1` | Transport marker after operator-authenticated Syslog setup. A supported IPv4 `filterlog` block is checked separately. |

The read-only trace still found zero matches for these fresh markers at 06:29:06 UTC while the console and WebGUI steps were pending. The processor was healthy and caught up at 4,422 bytes with eight retained dead letters and two retained event receipts. A locally confirmed audit and a matching source address, processor receipt, PostgreSQL catalog row, Loki event and KPI row are needed for each router. Identify the resulting configuration-change alerts explicitly as controlled test alerts. The prior synchronized script markers remain inconclusive. The bot remains off. Live OSPF incident and recovery and external notification delivery are outside the approved window.

## Real-device persistence and Grafana KPI repair

### RouterOS audit events

| Device and UTC receipt time | Controlled marker | Event ID in processor, PostgreSQL and Loki | Controlled internal alert ID |
| --- | --- | --- | --- |
| Router-1 (`192.168.10.1`), 06:30:15.311841 | `N42-AUD-R1-20261228T062405Z` | `3aa55f196399146414b01f2bbad678de260d9fc8ca511262f02c730cc255a5d6` | `2b34f9c4bde776aaeffc929790956346c16f640caf81c5cd84d8cae4662a2534` |
| Router-2 (`192.168.20.1`), 06:30:39.164125 | `N42-AUD-R2-20261228T062405Z` | `c56b97dd43103408d0f727529f872e357ddb421b7171e89ea8be21cc1f0eee05` | `6c84c73ab99167dddc13c9f8273e6a55a6f410510a5a7c4815790710f02eac51` |

Each router produced one raw spool match and one envelope from its expected collector source, one durable processor receipt, one `event_catalog` row, one `kpi_event_facts` row and one exact Loki event. Both were independently verified as `configuration_change`, schema `1.0`, severity `low`, outcome `success`, action `configured` and message `log rule added`, with the receipt timestamp and source-derived device name. The event-level origin IP stayed null. The operator reported two rendered rows in Network Event Operations and supplied explicit screenshot details for Router-1. Router-2 was independently verified in all backend stores and views.

Both matching alerts are **controlled internal test alerts** from the `configuration-change` rule. Each alert was `new`, severity `medium`, with notification count zero. No genuine OSPF incident was present. The processor heartbeat stayed healthy and reached 6,090 of 6,090 bytes with four durable event receipts and ten dead letters. The historical eight dead letters were retained. The two new dead letters were unsupported `log rule removed` notices, one per router. Their payloads did not identify the test markers or establish the final rule count. Local router audit counts and final cleanup counts remain operator checks.

### Grafana KPI diagnosis and repair

The authenticated KPI dashboard loaded its layout and displayed no data with warning icons. The configured UID `networksec-kpi-postgres` matched the references in the KPI and Incident Operations dashboards, but the live Grafana datasource registry had only `network-events-loki`. Compose provisioned only Loki and the PostgreSQL datasource existed as a manual example. PostgreSQL already had all seven reporting views and both device events, and no dedicated reader login. The missing datasource meant Grafana had no PostgreSQL identity under which to run the KPI queries. The inspected service log window contained no corresponding PostgreSQL query or authentication error; operator Query Inspector output was unavailable.

The repository now provides [`kpi-postgres.datasource.yaml`](../../../infra/grafana/kpi-postgres.datasource.yaml) and loads it from Compose when the protected `GRAFANA_KPI_POSTGRES_PASSWORD` is supplied. Existing Loki provisioning and dashboards are retained. Tests verified the existing `__networksec_all__` values, single-value SQL quoting, independent variables, UTC time bounds and reporting views. The dashboard SQL and filters required no change.

The operator approved the seven-view read-only login and a Grafana-only recreation. The live Grafana database was backed up and passed integrity checks. The approved rollout passed at 06:44:11 UTC. Grafana container `a8c17ad2e596` became `a680b76d0dd8` on the same volume. The other five containers retained their IDs, image IDs, start times and restart counts. Live Grafana has both datasource UIDs, and `networksec_kpi` authenticated over TCP, reported read-only transactions, could select all seven views and could not select `event_catalog`. Recovery evidence and the prior Compose configuration are in `/home/ubuntu/.local/state/networksec/releases/kpi-grafana-20261228-hnDtxM`.

The isolated, authenticated Grafana datasource passed its health check and all nine KPI panel queries across seven cases. The cases covered all devices and severities, exact device name and device ID, severity, category, incident and an empty quoted value with real-format RouterOS fixtures. The three Incident Operations queries also passed. In the live acceptance window, all nine KPI queries and all three Incident Operations queries passed as the actual `networksec_kpi` login. The live KPI totals were two unfiltered, one per router, two for low severity, two for configuration, one for the selected controlled alert and zero for the empty case. Time-series and grouped totals matched. The authenticated **post-fix browser rendering** still needs a refresh and visual confirmation.

Repository checks passed with 298 fast tests, 40 deselected and one existing Starlette TestClient deprecation warning. Five isolated PostgreSQL integration cases passed. Ruff lint, Ruff format and mypy passed. Independent isolated Grafana query runs used the deployed Grafana version, the new provisioning and a disposable PostgreSQL instance; the isolated containers and network were stopped afterward.

### pfSense and remaining demo acceptance

The operator reported successful shell submission of `N42-PF-20261228T062405Z`. At 06:45:35 UTC the collector still had zero matching raw or envelope records and zero pfSense `filterlog` observations in the acceptance spool. The save state, UDP delivery and firewall-event parser and persistence remain unverified. Pinned HTTPS from Ubuntu returned 200, exercising the lab return path to `192.168.10.100`, but this did not inspect the pfSense route table. Computer Use could not access the currently open Brave window because that app was not approved. The browser provider reported its access host unavailable. No pfSense setting was saved in this session. A bounded capture observer is staged as `pfsense-observer.py` in the Grafana release directory. Arm it only after the operator confirms readiness in a trusted session and the saved LAN IPv4 forwarding settings, then use one fresh marker inside the capture window.

The running demo can show both genuine RouterOS audit events, two labeled controlled internal alerts, and the working PostgreSQL report queries. Full acceptance still requires the authenticated KPI panel refresh, pfSense transport and supported IPv4 firewall event, and a separately authorized real incident and recovery. No external notification was sent.

### pfSense Edge follow-up

The operator opened the pfSense WebGUI in Microsoft Edge, then confirmed approval and manual sign-in. Computer Use continued to return `Computer Use was not approved to use Microsoft Edge`. The Edge browser provider also reported that its browser access host was unavailable. The authenticated settings page could not be inspected and no save was attempted. The operator was asked to save and reopen only the authorized settings in the native session and report when the authenticated shell is ready.

At 06:51:36 UTC, the collector still published UDP `192.168.10.100:5514`. Ubuntu reached pfSense with the verified certificate over `ens33` using source `192.168.10.100`. That confirms the HTTPS return path and does not reveal the pfSense routing table. No envelope from `10.0.1.1`, old marker, pfSense filter log, or matching catalog row was observed. The exact-source observer successfully opened and closed its `ens33` IPv4 socket without reading traffic. The next capture launcher and marker trace are staged in the protected Grafana release directory. There was no active capture at this checkpoint.

### pfSense saved settings and synchronized transport acceptance

The operator manually saved the authorized Remote Syslog settings and reopened the page to confirm that remote logging was enabled, the destination remained `192.168.10.100:5514`, the source was LAN IPv4, and System Events and Firewall Events were enabled. The operator reported that existing unrelated settings were preserved. Computer Use did not make a settings change.

| Check | Result |
| --- | --- |
| Synchronized capture | The 120-second observer on Ubuntu `ens33` started at approximately 06:55:11 UTC. It counted 83 UDP datagrams from `10.0.1.1` to `192.168.10.100:5514`, including exactly one copy of `N42-PF-20261228T065511Z`. The observer exited and its temporary container was removed. No packet payloads were saved. |
| Collector receipt | The same marker appeared once in the raw spool and once in the processor envelope stream, from `10.0.1.1` at `06:56:06.072557 UTC`, offset `34092`. It reached the expected `parse_unknown:unsupported_format` dead letter because it was a generic `logger` message. |
| Genuine pfSense firewall records | Real `block` records reached the collector. The spool check at 06:57:18 UTC found 86 filterlog envelopes since the capture baseline, including arrivals after capture ended. The default BSD header had a timestamp and `filterlog[PID]` but omitted the hostname. The deployed parser requires a pfSense-branded hostname and rejected the observed records as `parse_malformed:invalid_filterlog_header`. |
| Read-only parser diagnostic | In an isolated, non-persisting check, 61 representative IPv4 block records parsed as `acl_deny` when a diagnostic pfSense hostname was inserted into the in-memory header. The on-wire messages were unchanged. Interpreting the timestamp as UTC put those events 283 to 286 seconds before receipt. A source timestamp policy needs verification before accepting historical time filters for this stream. |
| Storage and Grafana | PostgreSQL had zero pfSense catalog rows and zero corresponding KPI view rows. Loki had zero normalized pfSense `acl_deny` rows in the Grafana-compatible query. No pfSense event could render in Grafana from this input. The processor health check passed. |

Transport acceptance passed. Live firewall normalization and persistence remain blocked by the hostname-less format. Netgate documents the omitted hostname in the default remote BSD format. Any follow-up parser change should preserve the original packet data, use verified collector provenance for vendor attribution and handle the observed timestamp difference explicitly. No parser deployment or dead-letter replay was performed for pfSense. [Netgate Raw Filter Log Format](https://docs.netgate.com/pfsense/en/latest/monitoring/logs/raw-filter-format.html)

### pfSense parser deployment and live E2E acceptance

The latest processor accepts hostname-less BSD `filterlog[PID]` only when the collector peer address matches `PROCESSOR_PFSENSE_SOURCE_ADDRESSES`. The live allowlist contains `10.0.1.1`. The worker validates that address from rsyslog `fromhost-ip` and does not use the message-derived hostname as proof of the sender. The event uses the verified peer as its device name and the CSV payload for the traffic addresses and ports. The timestamp is parsed from the BSD message using the existing UTC setting. The parser retains the input message, and the immutable raw spool retains the complete wire record including priority. Hostname-present and RouterOS parsing remain on their existing paths. Pass records, unsupported address families, malformed input and generic logger messages do not produce firewall events. The worker now checks durable receipts before pushing an already-completed event to Loki, even after another record or a restart.

| Check | Result |
| --- | --- |
| Authorized rollout | Passed at 07:12:23 UTC. The checkout remains `86a1b6274ae053066d0333766ba811a4792905ad`. The processor moved from image `sha256:b960e9f8a868266759267e8172262b0536bcb6ace641c71c161779783e772083`, container `619c245e2143`, to image `sha256:b4a5751a12b0f33a6c525adda1ef8f9b9ff5a6e867d58b349129e2b233f88b98`, container `a77c6293cbbc`. The six-file application patch was applied against the exact deployed base and layered over the existing RouterOS image. |
| Backup and rollback | The protected release directory is `/home/ubuntu/.local/state/networksec/releases/n42-pfsense-bsd-20261228T070718Z-B2eQhE`. It holds the verified OCI archive, rollback tag `network-event-management:n42-rollback-b960e9f8a868`, PostgreSQL dump, checked SQLite snapshots, immutable spool prefix copies, hashes, `deploy.sh` and deployment log. The wrapper rolls back on failed technical or live-event acceptance. It restores the previous Compose file and only the appended processor settings before verifying the old image and healthy checkpoint. No rollback was needed. |
| Checkpoint continuity | At cutover the checkpoint and complete file were both at byte `304962`, with 698 dead letters and four receipts. After the change the checkpoint advanced to `310633` and caught up with the complete spool at that observation. The heartbeat advanced twice. The mount names and inodes were preserved, as were all 698 pre-cutover dead letters. All five other containers retained their IDs, image IDs, start times and restart counts. All six services were healthy, and rsyslog continued listening on `192.168.10.100:5514`. |
| Exact live event | `5eca2b4ad01e5af6eb8bd90ebddba5aec76068190928ff6c52400df86fd7bfc6` was received from `10.0.1.1` at `07:11:58.078362 UTC`, spool offset `304962`. The firewall's wire timestamp was `07:06:32 UTC`. The event was pfSense `acl_deny`, medium severity, action `block`, outcome `denied`. The processor verified the distinct device, traffic source and traffic destination, and retained the input. There was one exact Loki event, one PostgreSQL catalog row and one Grafana KPI row. |
| Live cohort and internal alerts | At the 07:14:32 UTC check, PostgreSQL had 90 real pfSense events through receipt time `07:14:29.797687 UTC`. All 90 exact IDs were independently found in Loki's Grafana-compatible query, and all 90 matched the KPI query under `networksec_kpi`. Normalized traffic source addresses were separate from the collector IP. The matching live alert at that check was `8e18aa8d6886f1320f5f5205da908f9f5cb990096adcf19eadf7115338a045a5`, rule `repeated-firewall-denies`, status `new`, medium severity, count 85, notification count zero. The deployed rule uses threshold 20 over 300 seconds and has no recovery types. Ten new IPv6 pfSense records were still correctly routed to the unsupported-IP-version dead letter. |
| Tests | Ruff lint, Ruff format and mypy passed. The fast suite passed 305 with 41 deselected. The isolated PostgreSQL/Loki rerun passed 34 tests after an explicit Loki readiness check, and the exact deploy-base run passed 130. The original run reported two storage-readiness failures. Its traceback included a disposable database credential, which was invalidated before the isolated services were stopped. The rerun suppressed credential details. The candidate image smoke test also passed against the verified RouterOS baseline. |

The live Compose service now selects its versioned image through `NETWORKSEC_PROCESSOR_IMAGE`. The setting applies only to the processor, and the shared app image tag remains available to the dashboard. The rollback command is reserved for an authorized recovery of this rollout.

```bash
release=/home/ubuntu/.local/state/networksec/releases/n42-pfsense-bsd-20261228T070718Z-B2eQhE
cat "$release/status" "$release/live-proof.json"
docker compose exec -T processor python -m app.processor.healthcheck
docker compose ps
# Processor-only rollback when authorized
bash "$release/deploy.sh" rollback
```

### Historical replay dry-run and remaining acceptance

The read-only inventory found 685 pre-cutover pfSense DLQ entries with `invalid_filterlog_header`. The deterministic first batch uses the first 300 matching rows in spool offset order, from `6671` through `137026`, strictly below cutover offset `304962`. It produced 271 distinct IPv4 `acl_deny` events and excluded 29 unsupported IPv6 records. Deduplication found zero duplicates within the batch and zero matches in the catalog, Loki and durable processor receipts. The event-time range was `06:49:47–06:57:02 UTC`. A successful replay would add approximately 271 catalog rows, 271 KPI rows and 271 Loki events. Using the live rule revision and existing rule-window membership, the dry-run estimated five affected aggregation windows and two new internal alerts. The operator chose to keep historical replay paused. No replay or write was performed.

```bash
release=/home/ubuntu/.local/state/networksec/releases/n42-pfsense-bsd-20261228T070718Z-B2eQhE
docker compose exec -T processor python -B - 304962 < "$release/historical-replay-dry-run.py"
```

If replay is approved later, recheck this bounded batch against the current parser, receipt IDs, PostgreSQL, Loki, enabled rules and Loki's acceptance of the event-time range. Feed only the selected original envelopes through a separately tracked replay input with its own checkpoint. Leave existing dead letters and the live spool and checkpoint intact. Match event IDs and rule-window counts before and after. Keep delivery off.

### Authenticated visualization and identical-window reconciliation

The operator confirmed both authenticated Grafana dashboards as visually accepted and reported screenshots are available. Network Event Operations showed 146 events in its Last 1 hour view and rendered genuine pfSense `acl_deny` rows for `10.0.1.1` on `em1`. Network Event KPIs rendered all six visible panels without visible query errors in its Last 24 hours UTC view. The operator reported 151 total events, with 147 medium and four low. Categories were 147 firewall, two configuration and two routing events. Those relative-range counts are separate observations.

The same-window reconciliation used `2026-12-28 07:06:32` inclusive through `07:09:04 UTC` exclusive, device `10.0.1.1`, vendor `pfsense`, severity `medium` and event type `acl_deny`. It accounted for all 90 exact IDs through processor receipts, PostgreSQL, Loki and the Grafana KPI view. Loki returned 90 rows and 90 distinct IDs, with zero duplicates. Across the 90 rows, the normalized raw field matched the spool's original parse message and the collector and traffic source attributions matched. The complete set comparison is saved as `reconcile-pfsense.json` in the release directory.

```bash
release=/home/ubuntu/.local/state/networksec/releases/n42-pfsense-bsd-20261228T070718Z-B2eQhE
docker compose exec -T processor python -B - < "$release/reconcile-pfsense.py"
```

### Lifecycle, crash report, and remaining operator checks

The live pfSense alert `8e18aa8d6886f1320f5f5205da908f9f5cb990096adcf19eadf7115338a045a5` opened under `repeated-firewall-denies`. Its one status-history row records the system transition to `new` at 07:12:34.322101 UTC. It remained `new`, grew from 85 to 117 distinct events at the follow-up, and had zero notifications. The rule has no recovery types. There were zero OSPF incidents and no observed controlled recovery. A real OSPF incident or controlled recovery needs a separately authorized scenario. Final health checks found all six services healthy, all ten GNS3 nodes started and pfSense responding with HTTP 200 over the previously verified certificate.

The operator manually inspected the authenticated [pfSense Crash Reporter](#pfsense-crash-reporter-and-historical-backup-helper). Its entries concern a temporary PHP backup-transfer helper, and the report contains no FreeBSD crash data. The report was left intact.

Final local zero counts for the RouterOS test rules are still pending. Historical replay remains paused by operator direction. No external notifications, commits or pushes were made.

### pfSense Crash Reporter and historical backup helper

The operator manually inspected the authenticated report on the amd64 pfSense guest. It identified FreeBSD 16.0-CURRENT, build `RELENG_2_9_2-n256191-f78ac9bd635f`, built on 2026-11-19 at 20:24:57 UTC. It explicitly stated `No FreeBSD crash data found.`

| Report time, UTC | PHP diagnostic |
| --- | --- |
| 2026-12-24 15:09:27 | `PHP Parse error: syntax error, unexpected backslash token` in `/root/networksec-backup-20261224/render.php` on line 1. |
| 2026-12-24 15:10:09 | The same PHP parse error in `render.php` on line 1. |

The archived December 24 backup session confirms that the temporary console helper created `render.php` under `/root/networksec-backup-20261224`. A separate temporary Windows script attempted to invoke it with page indexes to render chunks of an encrypted backup on the console. A retained console capture of the historical `php -l render.php` command shows `Errors parsing render.php` in that directory. Session and device timestamps are from different clocks, so the two report entries cannot be assigned to exact host tool calls by timestamp alone.

The archived generator had double-quoted PHP strings for the ANSI escapes and filename. The console echo of the file-creation command shows those double quotes missing. That left backslash escapes outside PHP strings, consistent with the unexpected-backslash error. A read-only reproduction with a harmless synthetic argument in Windows PowerShell 5.1 showed four double quotes before passing the argument to Python and zero in Python's `argv`. This identifies the native argument boundary that can account for the observed corruption. The original appliance-side file bytes were not re-read, and the faulty script was not run during this review.

The repository and reviewed local Git history contain no PHP renderer or generator. No matching live Windows Python or PHP process or scheduled task was found. The console helpers were temporary files outside the repository. The versioned pfSense workflow uses **Diagnostics → Backup & Restore** and the separately reviewed sanitized XML snapshot. There is no repository-side generator to patch or regression-test. No current inventory of files under the appliance backup directory was taken.

The PHP failure blocked the renderer-based transfer attempt. The historical console shows the appliance-local config copy had already been created and checksummed, but the review found no completed full pfSense export in the Windows backup bundle. The versioned sanitized snapshot is a separate artifact. The PHP report does not establish a kernel panic, reboot, or present outage. The live E2E results remain valid. The crash report and backups were left intact.

At 07:30:05 UTC on December 28, all six services were healthy, pinned HTTPS to pfSense returned HTTP 200, and PostgreSQL had 111 new pfSense `acl_deny` rows over three minutes. Four live pfSense `repeated-firewall-denies` alerts were `new`, with zero notifications. The rule still had no recovery types and the OSPF incident count remained zero. No live recovery was observed. RouterOS cleanup counts remain pending manual verification. Historical replay remains paused.

## Account transfer checkpoint

**Paused by the operator on 2026-12-28 at approximately 07:34 UTC.** The handoff was prepared through local file and Git inspection. No additional live tests, deployments, device access attempts or state changes were performed. The lab and its management sessions were left running. The [self-contained handoff](../../handoff/CODEX_HANDOFF.md#account-transfer-checkpoint-2026-12-28-0734-utc) gives exact connection and rollback commands with their authorization limits.

### Source and environment snapshot

- Windows workspace `C:/Users/ADMIN/Desktop/NetworkSec`, branch `grafana-only` at `66ecc78acde202da6c3399a07222f9c23f7c0beb`, tracking `origin/grafana-only`. Local Git reported no divergence from the tracking ref. There are 21 modified tracked files, six untracked files and nothing staged. No remote update was attempted. The file inventory is preserved in the handoff and summarized below.
- GNS3 `2.2.61`, project `NetworkSec-N4.2` (`9daf8d86-4bd1-4bd0-8898-a125e3eac128`), last verified with ten started nodes and ten links. The local controller is on `localhost:3080`, and its guest compute is `192.168.121.128:80`. VMware Workstation `17.6.3` runs both the GNS3 and Ubuntu VMs. Ubuntu has the lab interface `ens33` at `192.168.10.100`, management `ens37` at `192.168.3.133`, and a separate NAT default route via `192.168.3.2`. Preserve the registered project, VM disks, adapter mappings and Windows security settings.
- Ubuntu runs Compose project `network-event-management` from `/home/ubuntu/NetworkSec` at `86a1b6274ae053066d0333766ba811a4792905ad`, with scoped Compose changes and the Grafana datasource file. The latest verified snapshot at 07:30:05 UTC had healthy `dashboard`, `grafana`, `loki`, `postgres`, `processor` and `rsyslog`, no notification worker, and live pfSense ingest. Syslog is published on TCP and UDP `192.168.10.100:5514`. Preserve the named volumes, spool, checkpoint and DLQ state. Current processor image digest is `sha256:b4a5751a12b0f33a6c525adda1ef8f9b9ff5a6e867d58b349129e2b233f88b98`, selected through `NETWORKSEC_PROCESSOR_IMAGE`.
- Existing Git for Windows OpenSSH masters were established by the operator under the Windows `ADMIN` profile. To resume on that same host and OS user, check `/c/Users/ADMIN/AppData/Local/NetworkSec/gns3-audit.sock` for `gns3@192.168.121.128` and `/c/Users/ADMIN/AppData/Local/NetworkSec/ubuntu-audit.sock` for `ubuntu@192.168.3.133`. Reuse them with `-O check` and `-O proxy` after resume. Do not terminate either. Existing Windows loopback forwards are Dashboard `18000`, Grafana `13000`, Loki `13100`, pfSense HTTPS `18443`, Syslog TCP `15514` and PostgreSQL `15432`. No credentials or browser session data are included. A new Codex account on another host or OS profile cannot reuse these local sockets.

| Status | Files |
| --- | --- |
| Modified configuration and application | `.env.example`, `.gitignore`, `compose.yaml`, `app/config.py`, `app/parsers/dispatcher.py`, `app/parsers/firewall.py`, `app/parsers/mikrotik.py`, `app/processor/__main__.py`, `app/processor/state.py`, `app/processor/worker.py` |
| Modified runbooks and infrastructure | `docs/deployment.md`, `docs/grafana-integration.md`, `infrastructure/mikrotik/Router-1.rsc`, `infrastructure/mikrotik/Router-2.rsc`, `infrastructure/pfsense/README.md`, `infrastructure/vmware/README.md` |
| Modified tests | `tests/integration/test_backend_operations.py`, `tests/test_grafana_link.py`, `tests/test_multi_vendor_parsers.py`, `tests/test_processor.py`, `tests/test_processor_infrastructure.py` |
| Untracked | `docs/evidence/gns3-validation/2026-12-28-live-acceptance.md`, `docs/handoff/CODEX_HANDOFF.md`, `fixtures/logs/mikrotik-logging-audit.log`, `fixtures/logs/pfsense-bsd-remote.log`, `infra/grafana/kpi-postgres.datasource.yaml`, `infrastructure/gns3/Start-LabProject.ps1` |

### Completed and accepted

- **Both RouterOS devices:** One genuine logging-rule addition event each made it through collector, processor receipt, PostgreSQL, Loki and the KPI view. The two low-severity events and their controlled internal alerts are identified above. The separate unconfirmed script-marker attempt remains inconclusive. The cleanup notices do not prove the final temporary-rule counts.
- **pfSense:** The operator verified persisted LAN IPv4 Syslog forwarding for System and Firewall Events. The scoped capture counted 83 UDP datagrams and the fresh marker occurred once. The hostname-less BSD parser then passed live E2E on genuine firewall `acl_deny` records attributed to collector peer `10.0.1.1`. The 90-ID fixed-window reconciliation matched processor receipts, PostgreSQL, Loki and Grafana KPI with zero duplicate Loki rows. Traffic addresses remained separate from device attribution. All 698 pre-cutover dead letters were retained.
- **Grafana:** The missing `networksec-kpi-postgres` datasource was provisioned and verified with the restricted reporting reader. The operator visually accepted Network Event Operations and all six visible KPI panels. Their relative-range totals are documented above, separately from the fixed-window reconciliation.
- **Tests and rollback:** Ruff lint, Ruff format, mypy, 305 fast tests, 34 isolated PostgreSQL/Loki tests on rerun, and 130 exact deploy-base tests passed. The candidate image smoke test passed. The previous verified processor image digest is `sha256:b960e9f8a868266759267e8172262b0536bcb6ace641c71c161779783e772083`, with rollback tag `network-event-management:n42-rollback-b960e9f8a868`. The approved processor-only rollout passed at 07:12:23 UTC and did not need rollback. Its protected artifacts and wrapper are in `/home/ubuntu/.local/state/networksec/releases/n42-pfsense-bsd-20261228T070718Z-B2eQhE`. Earlier rollback artifacts are indexed in the handoff. Use a rollback wrapper only with approval for that operation.
- **Crash Reporter:** The operator observed two historical PHP syntax errors from the December 24 backup renderer and `No FreeBSD crash data found.` Archived console evidence and a benign PowerShell 5.1 argument test established the quote-loss mechanism. The temporary renderer failed during transfer. No active generator was found, no code correction was needed, and the report and backups were left intact.

### Pending and authorized resume sequence

1. Wait for the operator to resume. Read `CODEX_HANDOFF.md`, this report and `AGENTS.md`. Verify local status, then use the existing tunnels for bounded read-only health checks if requested. Do not rerun accepted testing merely because the account changes.
2. Obtain operator read-only zero counts for the temporary RouterOS prefixes `N42-AUD-R1-20261228T062405Z` and `N42-AUD-R2-20261228T062405Z`. Preserve the rules and report any discrepancy before acting.
3. Four genuine pfSense `repeated-firewall-denies` alerts were `new` with zero notifications at 07:30 UTC. Observe any natural lifecycle change after resume. The deployed rule has no recovery types, no controlled recovery was observed, and OSPF incident count was zero. Controlled incident, recovery and external delivery testing require separate authorization.
4. Verify a current full pfSense configuration export through the trusted operator WebGUI and protected storage. An earlier on-device copy was checksummed but its transfer into the Windows bundle failed. The Git snapshot contains selected sanitized sections. Do not reuse `render.php`, run a live restore, or clear or submit the crash report.
5. Historical DLQ replay remains paused by operator decision. The bounded dry-run inspected the first 300 of 685 eligible rows. It found 271 new distinct IPv4 events, excluded 29 IPv6 records and estimated two new internal alerts. Nothing was replayed. Any later replay requires explicit renewed approval and a fresh dry-run against current deduplication, retention, ordering and rules. Preserve all original DLQ rows and the production checkpoint.
6. Remaining operational readiness work includes complete protected backup verification, offline restore verification, controlled incident recovery, live backing-chain checks if needed, and real cold-start acceptance. Cold start needs separate maintenance approval. The warm path and simulated readiness race already passed.

The pause applies to implementation, live tests, deployment, replay, notifications, SSH or service termination, project closure, reboot, commit and push. Existing approvals were scoped to the completed work. Do not change routing, NAT, firewall rules, OSPF, VM configuration, TLS, host security, credentials or any named volumes. Keep backups and logs private. No credential or secret values belong in either handoff file.
