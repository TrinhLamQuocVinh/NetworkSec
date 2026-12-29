# NetworkSec next-session checkpoint

## Active Windows checkout

Use `C:\Users\ADMIN\Desktop\NetworkSec` on `main` for the demo and subsequent local work. Launch `infrastructure\gns3\Start-LabProject.ps1` from that directory and open the acceptance bundle at `artifacts\deployment-2026-12-29`.

The dated sections below preserve the commands and checkout paths used during those runs. For current Windows operation, use the [Vietnamese A–Z demo runbook](DEMO_A_Z_VI.md). For historical reproduction, work in a restored validation copy. New validation runs use their own disposable test directory.

## Current checkpoint, 2026-12-29 after deployment

**PASS for the scoped live acceptance.** The approved revision `8d55e1d6c112b1bee97e325614d9a61c6257134c` is running. The scoped rollout passed at 03:13:44 UTC. Continue from the deployed release and leave the three retained dependency containers alone.

| Item | Current state |
| --- | --- |
| Live Ubuntu release | `/home/ubuntu/.local/state/networksec/releases/run-8d55e1d6c112-erqKemSa/source`, with protected `release.env` in its parent. Dashboard and processor image `sha256:0606882595df76b0748bf2909b44e5fd13081f99252c86fd3a9909caca99ecfc`. |
| Live Compose | Project `network-event-management`, six healthy services. PostgreSQL `cf738bb4b692`, Loki `5f581bb32cc0` and rsyslog `5234bb8b9999` kept their original starts. Ten migration checksums matched. |
| Rollback baseline | The prior checkout is `86a1b6274ae053066d0333766ba811a4792905ad` with the accepted overlays and retained image IDs. The protected wrapper passed `--check`. Its exact path is in the local final report. [Verified rollback baseline](../evidence/gns3-validation/2026-12-29-deployment-acceptance.md#backup-and-rollback) |
| Windows copy | The owner-only host archive matched all 321 member hashes. Its path and archive digest are documented in the local final report and [backup evidence](../evidence/gns3-validation/2026-12-29-deployment-acceptance.md#backup-and-rollback). |
| Cold start and SSH | Both VMware guests booted and the registered GNS3 project reopened with two computes, ten started nodes and ten links. Both native masters and six forwards were verified. Reuse the operator's authenticated sessions. |
| E2E and Grafana | Controlled pfSense IPv4 deny and natural traffic accepted, independently marked synthetic TCP and UDP accepted, 303 post-cutover event IDs reconciled, both datasources healthy, and 21 queries successful across all four dashboards. Authenticated Dashboard health and catalog passed. |
| Fresh RouterOS transport | Both operator markers arrived once from the expected IPs at 03:29:40.092656 and 03:29:49.216037 UTC. Each produced one envelope and one `parse_unknown:unsupported_format` dead letter, with zero normalized receipts. [RouterOS follow-up](../evidence/gns3-validation/2026-12-29-routeros-transport.md) |
| Fresh RouterOS normalization | The approved disabled-rule audits from Router-1 and Router-2 produced `5c5df509…` and `a5500225…` at 03:50:25.302964 and 03:50:31.365345 UTC. Both rendered in the authenticated Dashboard and Grafana; exact removal commands were verified from both router sources. |
| RouterOS cleanup and forwarding | Both exact removal audits were verified. Operator-supplied native readbacks show zero matching test rules, `7.24.6 (long-term)`, and matching default UDP remote actions and four topic rules. [Native readbacks](../evidence/gns3-validation/2026-12-29-routeros-transport.md#native-cleanup-recheck) |
| Remaining scope limits | pfSense ICMP normalization, technical OSPF recovery, external delivery, and a current full pfSense backup/restore remain separate. Keep DLQ replay paused. |

Use the [deployment acceptance and evidence index](../evidence/gns3-validation/2026-12-29-deployment-acceptance.md) and [Vietnamese A–Z runbook](DEMO_A_Z_VI.md) for the 12- and 28-minute demos. The complete report and screenshots stay in local operator-controlled artifacts. The December 28 checkpoint below preserves the pre-deployment state.

## Release and deployment boundary

| Item | Verified state |
| --- | --- |
| Code release on main | `cda7ecbb44f1622e60adbe4d3a0dc849323cb22d`, merged through [PR #2](https://github.com/TrinhLamQuocVinh/NetworkSec/pull/2) on December 28, 2026. [Release PR CI](https://github.com/TrinhLamQuocVinh/NetworkSec/actions/runs/52293447608) passed `python-quality`, `compose-validation` and `compose-integration`. [Post-merge CI on main](https://github.com/TrinhLamQuocVinh/NetworkSec/actions/runs/52293982579) is the push workflow for this release. |
| Checkpoint | This documentation-only follow-up records the verified code release. Fetch `origin/main` tomorrow and record its current tip before asking for deployment approval. |
| Running Ubuntu | `/home/ubuntu/NetworkSec` was at `86a1b6274ae053066d0333766ba811a4792905ad` at 12:17 UTC. It carries a local `compose.yaml` edit and `infra/grafana/kpi-postgres.datasource.yaml`. Processor runs the accepted overlay image `sha256:b4a5751a12b0f33a6c525adda1ef8f9b9ff5a6e867d58b349129e2b233f88b98`. The release awaits deployment approval. |

Main integrates RouterOS logging-rule audit parsing, allowlisted attribution for hostname-less pfSense IPv4 BSD `filterlog` records, durable Loki receipt deduplication, optional PostgreSQL KPI datasource provisioning, and the separate N4.2 infrastructure and acceptance runbooks. The live overlay already carries accepted parser, receipt and Grafana fixes. Tomorrow?s versioned rollout should source them from main and retain the live configuration and state. The prior main?s optimizations, frontend, API and OpenAPI, database migrations and reporting views, pinned dependencies, Dockerfiles and Phase 7 topology were preserved.

## Completed validation

| Check | Outcome |
| --- | --- |
| Static, fast and browser | Ruff lint and format, mypy, 315 fast tests and six browser tests passed. App branch coverage was 72.04% against 71.92% on the base under the same scope. |
| Service integration | 42 passed across four previous disposable Loki tests and 38 tests on Ubuntu. The full Ubuntu harness stopped at its 2.75 GiB available-memory gate. All 38 passed in a four-service disposable stack with lower test-only PostgreSQL and Loki limits. |
| Grafana and database | A separate stack passed KPI datasource health, both dashboard endpoints and access to all seven reporting views. The Grafana reader lacked access to the base event catalog. Serial startup and extra disposable Grafana startup grace accommodated the guest. |
| Dependencies and evidence | `pip-audit` 2.10.1 checked 41 pinned packages and reported zero known vulnerabilities. Source and secret review were completed earlier. All 111 downloaded Ubuntu evidence files matched their SHA-256 entries. The evidence and transfer archive are local under the candidate?s ignored `artifacts/live-e2e-validation/`. |
| Isolation | Six disposable projects finished with zero test containers or networks. The live services kept their container IDs, start times and restart counts. |

[Integration history](../integration/live-e2e-to-main.md) ? [Container image assessment on the base](../integration/security-remediation-report.md)

## Running lab and live acceptance

- GNS3 2.2.61 reported the registered `NetworkSec-N4.2` project `9daf8d86-4bd1-4bd0-8898-a125e3eac128` open with ten started nodes and ten links. Preserve the existing VMware inventory, VMnet1 GNS3 management, VMnet2 lab traffic and VMnet8 Ubuntu management NAT. The collector listens at `192.168.10.100:5514` over TCP and UDP.
- Router-1 `192.168.10.1` and Router-2 `192.168.20.1` had Full OSPF adjacency, active cross-LAN routes and successful pings in operator acceptance. Their controlled audit events, IDs beginning `3aa55f19` and `c56b97dd`, each persisted once across raw/envelope spool, processor receipt, PostgreSQL, Loki and Grafana.
- pfSense `10.0.1.1` forwarded System and Firewall Events from LAN IPv4. Its natural IPv4 block `5eca2b4a?` persisted once as `acl_deny`. The fixed `07:06:32` to `07:09:04 UTC` window, end exclusive, reconciled 90 IDs across receipts, PostgreSQL, Loki and Grafana, with zero duplicate Loki rows.
- Ubuntu project `network-event-management` had six healthy services at 12:17 UTC with zero restarts. Dashboard, Grafana, Loki, PostgreSQL, processor and rsyslog were running. The notification worker was absent. [Recorded live acceptance](../evidence/gns3-validation/2026-12-28-live-acceptance.md) ? [Infrastructure and configuration inventory](../../infrastructure/README.md)

Keep historical DLQ replay paused. Remaining limitations include confirmation of both RouterOS test-rule cleanup counts, a current full protected pfSense export and isolated restore, an explicit technical recovery event, separately approved outside notification acceptance, disk backing-chain verification and actual cold startup. The recorded pfSense alert establishes an opening. Show only observed lifecycle transitions.

## Windows worktrees

Paths are under `C:/Users/ADMIN/Desktop/`. Use GitHub?s `main` as tomorrow?s source. The local `main` worktree remains a reference.

| Worktree | Branch and revision |
| --- | --- |
| `NetworkSec` | `grafana-only` at `66ecc78acde202da6c3399a07222f9c23f7c0beb`, with preserved local source work |
| `NetworkSec/artifacts/backend-integration` | `integration/backend-grafana` at `36bebf5f7bc050187ca611e42ad614ef6d691cee` |
| `NetworkSec/artifacts/backend-main` | Local `main` at `86a1b6274ae053066d0333766ba811a4792905ad` |
| `NetworkSec/artifacts/backend-source` | Detached at `66ecc78acde202da6c3399a07222f9c23f7c0beb` |
| `NetworkSec-live-e2e-to-main` | `integration/live-e2e-to-main` at `2ad6b99f474b70c2cd7f67e6453de3db02ca67be` |
| `NetworkSec-eod-checkpoint` | `docs/networksec-eod-20261228`, the checkpoint branch based on the release |
| Local rollback ref | `backup/main-before-backend-integration-5527465` |

## Manual shutdown and tomorrow?s startup

An orderly operator shutdown is appropriate once downtime is acceptable, backups and current state are accounted for, and no test, backup or deployment is active. Stop lab traffic generation first and allow the collector and processor to drain. If stopping the backend explicitly, use `docker compose stop --timeout 30` from the existing Ubuntu checkout after the drain. Use normal appliance or guest shutdown for the nodes and Ubuntu. Close the registered project and verify VMware guest shutdown completed before shutting down Windows. Keep the existing disks, snapshots, volumes, spool, checkpoint and DLQ. Cold startup still needs confirmation. [VMware maintenance runbook](../../infrastructure/vmware/README.md)

Tomorrow, open a native Windows terminal as the VMware inventory owner. From the candidate checkout, run the launcher against the existing registered project. Start the saved nodes through GNS3 and confirm both controller computes, the same project identity and backend health.

```powershell
.\infrastructure\gns3\Start-LabProject.ps1 `
  -ProjectFile "$env:USERPROFILE\GNS3\projects\NetworkSec-N4.2\NetworkSec-N4.2.gns3" `
  -Gns3Vmx 'D:\Vmware\GNS3 VM\GNS3 VM.vmx' `
  -VmrunPath 'C:\Program Files (x86)\VMware\VMware Workstation\vmrun.exe' `
  -Gns3ServerPath 'D:\GNS3\gns3server.exe'

$ssh = 'C:/Program Files/Git/usr/bin/ssh.exe'
$u = '/c/Users/ADMIN/AppData/Local/NetworkSec/ubuntu-audit.sock'
$g = '/c/Users/ADMIN/AppData/Local/NetworkSec/gns3-audit.sock'
& $ssh -S $u -O check ubuntu@192.168.3.133
& $ssh -S $g -O check gns3@192.168.121.128
& $ssh -T -S $u -O proxy ubuntu@192.168.3.133 'id -un'
```

If the Ubuntu master is absent and the ports are free, recreate it in a native terminal and keep that terminal open. Verify the trusted host key and authenticate in the terminal if prompted. Identify the owner of a stale socket or occupied port before changing it.

```powershell
& $ssh -M -S $u -N -o ExitOnForwardFailure=yes -o StrictHostKeyChecking=yes `
  -L 127.0.0.1:18000:127.0.0.1:8000 `
  -L 127.0.0.1:13000:127.0.0.1:3000 `
  -L 127.0.0.1:13100:127.0.0.1:3100 `
  -L 127.0.0.1:18443:10.0.1.1:443 `
  -L 127.0.0.1:15514:192.168.10.100:5514 `
  -L 127.0.0.1:15432:127.0.0.1:5432 ubuntu@192.168.3.133
```

The six forwards serve Dashboard, Grafana, Loki, pfSense HTTPS, Syslog TCP and PostgreSQL. Devices send UDP directly to the collector. If the operator stopped the Compose services overnight, resume the same existing containers from the live Ubuntu checkout with `docker compose start postgres loki rsyslog dashboard processor grafana` and verify the current revision and service health.

## Tomorrow?s task order

1. Read this checkpoint and [CODEX_HANDOFF.md](CODEX_HANDOFF.md), then restore GNS3, Ubuntu and native SSH connectivity.
2. Verify the latest main. Inventory the live Git revision and local overlay, image IDs, volume and network names, ports, health, spool and checkpoint position.
3. Back up the live Compose overlay, sealed environment, prior service images, PostgreSQL, Grafana, Loki, `monitor-data`, collector spool/queue and processor state. Coordinate a consistent protected snapshot. Verify checksums and database archive contents. Retain the current rollback image IDs and record how to restore the exact pre-cutover settings and volume bindings. [Ubuntu backup procedure](../ubuntu-deployment-checklist.md) ? [Rollback reference](../integration/rollback-plan.md)
4. Request explicit deployment approval for the verified SHA, maintenance window, changed services, rollback target and exact live acceptance plan. Stop at a failed health or backup gate.
5. Build the approved main in a separate Ubuntu worktree. Preserve the existing Compose project and named resources. Review port and environment parity and confirm that PostgreSQL, Loki and rsyslog can stay in place.
6. After the scope check, roll out Dashboard, processor and Grafana. Verify authenticated frontend and API, Grafana, PostgreSQL, Loki, Syslog and processor state continuity.
7. Complete the approved three-device live E2E checks. Correlate each device record to the collector, normalization, PostgreSQL, Loki and Grafana. Execute the [live lab A?Z demo runbook](LIVE_LAB_DEMO_RUNBOOK.md) and label recorded evidence by its observed time. Keep development, optimization, migration and repository audits complete unless a concrete failure needs diagnosis.

### Ubuntu commands after approval

Run with the approved SHA and protected backup directory. Save the verified private environment copy as `live.env` in that backup. Inspect parity against the pre-cutover record before running the `up` command.

```bash
set -euo pipefail
umask 077
live=/home/ubuntu/NetworkSec
project=network-event-management
read -r -p 'Approved main SHA: ' approved_sha
[[ "$approved_sha" =~ ^[0-9a-f]{40}$ ]]
read -r -p 'Verified protected backup directory: ' backup_dir
test -s "$backup_dir/live.env"
git -C "$live" fetch origin refs/heads/main:refs/remotes/origin/main
test "$(git -C "$live" rev-parse origin/main)" = "$approved_sha"
git -C "$live" merge-base --is-ancestor cda7ecbb44f1622e60adbe4d3a0dc849323cb22d "$approved_sha"
state_root="$HOME/.local/state/networksec/releases"
mkdir -p "$state_root"
release_root=$(mktemp -d "$state_root/main-${approved_sha:0:12}-XXXXXXXX")
release="$release_root/source"
(umask 022; git -C "$live" worktree add --detach "$release" "$approved_sha")
test "$(git -C "$release" rev-parse HEAD)" = "$approved_sha"
install -m 600 "$backup_dir/live.env" "$release_root/release.env"
export NETWORKSEC_APP_IMAGE="network-event-management:release-${approved_sha:0:12}"
export NETWORKSEC_PROCESSOR_IMAGE="$NETWORKSEC_APP_IMAGE"
compose=(docker compose --project-name "$project" --project-directory "$release" --env-file "$release_root/release.env" --file "$release/compose.yaml")
"${compose[@]}" config --quiet
"${compose[@]}" config --volumes
"${compose[@]}" ps
"${compose[@]}" build dashboard
docker image inspect --format '{{.Id}}' "$NETWORKSEC_APP_IMAGE"

# Proceed after comparing the project, configuration, volumes and rollback target.
"${compose[@]}" up --detach --no-build --no-deps --wait --wait-timeout 300 dashboard processor grafana
"${compose[@]}" ps
"${compose[@]}" port --protocol tcp rsyslog 5514
"${compose[@]}" port --protocol udp rsyslog 5514
"${compose[@]}" exec -T processor python -m app.processor.healthcheck
for url in http://127.0.0.1:8000/health http://127.0.0.1:3100/ready http://127.0.0.1:3000/api/health; do
  curl --noproxy "*" --fail --silent --show-error --retry 10 --retry-connrefused --retry-delay 2 --max-time 5 --output /dev/null "$url"
done
```

Use the documented forwards to verify the authenticated UI, API and Grafana. Confirm database and Loki results read-only and compare processor checkpoint progression with the backup record. If a critical check fails, preserve the evidence and use the verified pre-cutover Compose configuration, environment and image IDs for the changed services on the same volumes. Restore persistent data only under the separately approved recovery procedure. [Deployment runbook](../deployment.md)
