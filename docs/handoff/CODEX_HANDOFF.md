# NetworkSec-N4.2 Codex handoff

## Active Windows checkout

Use `C:\Users\ADMIN\Desktop\NetworkSec` on `main` for the demo and subsequent local work. Launch `infrastructure\gns3\Start-LabProject.ps1` from that directory and open the acceptance bundle at `artifacts\deployment-2026-12-29`.

The dated sections below preserve the commands and checkout paths used during those runs. For current Windows operation, use the [Vietnamese A–Z demo runbook](DEMO_A_Z_VI.md). For historical reproduction, work in a restored validation copy. New validation runs use their own disposable test directory.

## 2026-12-29 live deployment checkpoint

Deployment verdict is **PASS** for the scoped live acceptance. The operator-approved `8d55e1d6c112b1bee97e325614d9a61c6257134c` passed the scoped cutover at 03:13:44 UTC and remains deployed. Dashboard and processor use `sha256:0606882595df76b0748bf2909b44e5fd13081f99252c86fd3a9909caca99ecfc`. Grafana was recreated with its original pinned image and identical provisioning. PostgreSQL, Loki and rsyslog kept their original container IDs and start times. All ten migration checksums matched, all 11,684 pre-cutover processor receipts were retained, and the checkpoint resumed on the same spool inode.

- The active Ubuntu release is `/home/ubuntu/.local/state/networksec/releases/run-8d55e1d6c112-erqKemSa/source`. Its sealed `release.env` is in the parent. The prior `/home/ubuntu/NetworkSec` checkout is still `86a1b6274ae053066d0333766ba811a4792905ad` with its accepted overlays.
- Both pre-deployment backup copies and the rollback baseline were verified. The exact protected paths are in the local final report. The wrapper passed `--check`. [Backup and rollback evidence](../evidence/gns3-validation/2026-12-29-deployment-acceptance.md#backup-and-rollback)
- Both native SSH masters and six forwards passed. Use the operator's existing authenticated sessions. The original GNS3 lab completed cold startup, and two computes, ten nodes and ten links remained available.
- The observed bounded post-cutover span contained 338 envelopes, including 303 exact matches across processor receipts, PostgreSQL, Loki and the Grafana KPI view. Thirty-five were accounted dead letters, with zero missing offsets or duplicate Loki rows. The controlled PC3 TCP deny was `91a2a28489f8b3cc2cd8df1d1c6d5921639460371f583b17bc0799380d3cd508`. Both synthetic TCP/UDP probes were accepted. The pfSense ICMP probe was accounted for in the spool and had the same parser outcome in the prior and current images.
- RouterOS transport passed. The two operator-issued `script,info` markers arrived once from `192.168.10.1` and `192.168.20.1` at 03:29:40.092656 and 03:29:49.216037 UTC. Each produced one `parse_unknown:unsupported_format` dead letter and zero normalized receipts. The subsequent approved disabled-rule audit passed for both routers, with fresh IDs `5c5df509…` and `a5500225…`, one receipt/store match per event, and authenticated Dashboard and Grafana verification. Both removal audits matched the exact router-local test rule IDs. The post-cleanup window reconciled 331 normalized IDs across all backing stores, with zero uncovered offsets or duplicates. [RouterOS follow-up evidence](../evidence/gns3-validation/2026-12-29-routeros-transport.md)
- Ruff, mypy, 315 fast tests, six browser tests, and 42 isolated integration tests passed. Combined branch-enabled coverage was 72.04%. Both Grafana sources passed, all four dashboards and 21 panels rendered, and the authenticated Dashboard storage and catalog endpoints returned 200. The demo includes the observed pfSense incident opening. Technical OSPF recovery, external delivery, and a current full pfSense export and isolated restore remain open. Keep the historical DLQ replay paused.

[Deployment acceptance and evidence index](../evidence/gns3-validation/2026-12-29-deployment-acceptance.md) · [Vietnamese A–Z demo](DEMO_A_Z_VI.md). Operator-supplied native readbacks confirmed both temporary prefix counts were zero, both routers ran `7.24.6 (long-term)`, and their remote actions and four topic rules matched the expected lab configuration. Both exact removal audits were verified. [Native readbacks](../evidence/gns3-validation/2026-12-29-routeros-transport.md#native-cleanup-recheck) The sections below retain their original historical dates and procedures.

## End-of-day release checkpoint, 2026-12-28

Start the next session with [NEXT_SESSION_CHECKPOINT.md](NEXT_SESSION_CHECKPOINT.md). It records the verified release, the Ubuntu baseline, the native SSH and startup procedures, and the approval-gated rollout and demo sequence. The dated sections below are historical checkpoints.

- [Release PR #2](https://github.com/TrinhLamQuocVinh/NetworkSec/pull/2) merged to main as `cda7ecbb44f1622e60adbe4d3a0dc849323cb22d` after all three [hosted checks](https://github.com/TrinhLamQuocVinh/NetworkSec/actions/runs/52293447608) passed.
- Final candidate evidence includes 315 fast tests, six browser tests, 42 service integration tests across two environments, Grafana datasource and dashboard checks, and all seven reporting views. The pinned Python package advisory scan checked 41 packages and reported zero known vulnerabilities.
- The running Ubuntu checkout remains at `86a1b6274ae053066d0333766ba811a4792905ad` with the accepted processor and Grafana overlays. All six live services were healthy at the end-of-day check. Request explicit approval before rollout and keep historical DLQ replay paused.
- Resume by restoring the lab and native SSH, verifying main, and backing up the live deployment. After deployment approval, run the scoped rollout, live acceptance and [A?Z demo](LIVE_LAB_DEMO_RUNBOOK.md).

## Main integration checkpoint, 2026-12-28

`C:/Users/ADMIN/Desktop/NetworkSec-live-e2e-to-main` is the canonical worktree for the
integration candidate. The branch is `integration/live-e2e-to-main`, based on operator-verified
`origin/main` at `86a1b6274ae053066d0333766ba811a4792905ad`. The native Windows fetch also
verified `origin/grafana-only` at `66ecc78acde202da6c3399a07222f9c23f7c0beb`.
The dirty source and the existing `artifacts/backend-main` checkout live under
`C:/Users/ADMIN/Desktop/NetworkSec`. Keep both intact.

1. Source review is complete. Reuse the passing evidence in the [final validation checkpoint](../integration/live-e2e-to-main.md#final-validation-checkpoint).
   Main's fast application coverage was 71.92% against the candidate's 72.04% under the same measurement scope.
   The remaining 38 service cases are queued for the [isolated Ubuntu validation route](../integration/live-e2e-to-main.md#ubuntu-validation-checkpoint).
   The candidate archive is prepared locally. The managed SSH control and proxy checks failed before
   authentication, so an operator-authenticated native master is the next gate. Preserve the original
   project and existing forwards.
2. Keep the protected source bundle local in
   `%LOCALAPPDATA%/NetworkSecBackups/live-e2e-source-20261228T105413Z-83227ea5`.
   Its SHA-256 manifest and disposable reconstruction cover the source patch and all 28 pending files.
3. Confirm the latest `origin/main` from a network-enabled terminal and complete the advisory scan.
   The managed runner could not reach GitHub or PyPI in the final validation pass. The report contains
   the PR draft and rollback plan. Obtain commit, push and merge approval after disposable validation,
   then obtain deployment approval after merge. Keep the live database, volumes and GNS3 lab outside
   the test environment.
4. Treat the December 28 Ubuntu acceptance below as evidence for the separate running deployment.
   Any candidate rollout or live incident exercise needs separate approval. The pending RouterOS
   cleanup counts, pfSense full backup verification and technical recovery remain operator checks.
   Historical DLQ replay remains paused.

The checkpoints below describe the earlier source and deployed lab. Their operational commands
are retained for the corresponding deployment and approval scope.

## Account transfer checkpoint, 2026-12-28 07:34 UTC

**Paused by the operator.** Implementation, deployment and live testing are paused. This handoff used local Git and file inspection only. The last verified service and alert snapshot was 07:30:05 UTC. The lab and SSH masters were left running. Wait for the operator to resume before running any checks against live systems. The status and instructions in this section supersede the historical checkpoints below. The [acceptance report](../evidence/gns3-validation/2026-12-28-live-acceptance.md#account-transfer-checkpoint) records the full chronology and evidence.

### Working trees and changes to preserve

The Windows workspace is `C:/Users/ADMIN/Desktop/NetworkSec` on `grafana-only`, tracking `origin/grafana-only`. Local HEAD is `66ecc78acde202da6c3399a07222f9c23f7c0beb`. The local tracking ref showed no divergence in `git status`; the remote was not queried. There are 21 modified tracked files, six untracked files and no staged changes. No commit or push was performed during this acceptance sequence. Read `AGENTS.md` and preserve every entry below.

| Area | Modified tracked files |
| --- | --- |
| Environment, Compose and fixture allowlist | `.env.example`, `.gitignore`, `compose.yaml` |
| Parser and processor | `app/config.py`, `app/parsers/dispatcher.py`, `app/parsers/firewall.py`, `app/parsers/mikrotik.py`, `app/processor/__main__.py`, `app/processor/state.py`, `app/processor/worker.py` |
| Deployment and Grafana documentation | `docs/deployment.md`, `docs/grafana-integration.md` |
| Infrastructure documentation and exports | `infrastructure/mikrotik/Router-1.rsc`, `infrastructure/mikrotik/Router-2.rsc`, `infrastructure/pfsense/README.md`, `infrastructure/vmware/README.md` |
| Regression tests | `tests/integration/test_backend_operations.py`, `tests/test_grafana_link.py`, `tests/test_multi_vendor_parsers.py`, `tests/test_processor.py`, `tests/test_processor_infrastructure.py` |

Untracked files are `docs/evidence/gns3-validation/2026-12-28-live-acceptance.md`, `docs/handoff/CODEX_HANDOFF.md`, `fixtures/logs/mikrotik-logging-audit.log`, `fixtures/logs/pfsense-bsd-remote.log`, `infra/grafana/kpi-postgres.datasource.yaml` and `infrastructure/gns3/Start-LabProject.ps1`. The RouterOS exports have provenance comments. The fixtures are sanitized, and the launcher was checked using warm runs and a simulated readiness race. Preserve the supporting worktrees at `artifacts/backend-main` on `main` (`86a1b6274ae053066d0333766ba811a4792905ad`), `artifacts/backend-integration` on `integration/backend-grafana` (`36bebf5f7bc050187ca611e42ad614ef6d691cee`), and `artifacts/backend-source` detached at `66ecc78acde202da6c3399a07222f9c23f7c0beb`.

### Running lab and backend at the last verified snapshot

- **GNS3** is version `2.2.61`. The Windows controller is `http://localhost:3080/v2` and its VMware guest compute is `http://192.168.121.128:80/v2`. Project `NetworkSec-N4.2` has UUID `9daf8d86-4bd1-4bd0-8898-a125e3eac128`. Ten nodes were started, ten links were present, and both computes were connected. The registered project is `C:/Users/ADMIN/GNS3/projects/NetworkSec-N4.2/NetworkSec-N4.2.gns3`; the repository reference is `infrastructure/gns3/NetworkSec-N4.2.gns3`. Do not open a second copy. Router-1 and Router-2 were reported Full earlier. No fault was injected into live OSPF.
- **VMware Workstation 17.6.3** runs `D:/Vmware/GNS3 VM/GNS3 VM.vmx` and `D:/Vmware/Ubuntu 64-bit/Ubuntu 64-bit.vmx`. The GNS3 VM uses VMnet1 host-only management and a separate NAT NIC. Ubuntu uses VMnet2 for `ens33` on the lab and VMnet8 for `ens37` on management NAT. Keep VMware inventories, disks, snapshots, locks, NICs and mappings intact. GNS3 QEMU uses TCG with KVM disabled. Retain the Windows hypervisor and security settings.
- **Ubuntu** has `ens33` at `192.168.10.100/24` for Syslog and lab traffic, `ens37` at `192.168.3.133/24` for SSH and management, and default gateway `192.168.3.2` on management NAT. The pfSense LAN address and Syslog source are `10.0.1.1`; its collector return route via Router-1 was verified previously. See the [addressing and topology inventory](../../infrastructure/addressing.md).
- **Docker Compose** project `network-event-management` runs from `/home/ubuntu/NetworkSec`. The guest checkout is `86a1b6274ae053066d0333766ba811a4792905ad`, with live Grafana and processor Compose edits and the PostgreSQL datasource file applied alongside it. It is a separate checkout from the Windows worktree. Do not substitute or synchronize the whole tree. The last snapshot had `dashboard`, `grafana`, `loki`, `postgres`, `processor` and `rsyslog` healthy; telemetry was advancing and no bot was running. PostgreSQL `17.12`, Loki `3.7.11` and Grafana `13.3.4` were observed. `rsyslog` publishes TCP and UDP `192.168.10.100:5514`; the Dashboard, Grafana, Loki and PostgreSQL management ports bind to Ubuntu loopback. Preserve all named volumes, raw and envelope spools and processor SQLite state.

### SSH and existing tunnels

Switching the Codex account does not move OpenSSH masters. Reuse the same Windows host and `ADMIN` OS profile. The GNS3 and Ubuntu masters were previously verified, and Ubuntu was still reused for the 07:30 snapshot. No master or forward was torn down for this handoff. Once the operator resumes, check existing masters with Git for Windows OpenSSH. Both use the native operator-established authentication. No login secrets or keys are needed in this document.

```powershell
$ssh = 'C:/Program Files/Git/usr/bin/ssh.exe'
$g = '/c/Users/ADMIN/AppData/Local/NetworkSec/gns3-audit.sock'
$u = '/c/Users/ADMIN/AppData/Local/NetworkSec/ubuntu-audit.sock'
& $ssh -S $g -O check gns3@192.168.121.128
& $ssh -S $u -O check ubuntu@192.168.3.133
& $ssh -T -o BatchMode=yes -o ConnectTimeout=5 -S $u -O proxy ubuntu@192.168.3.133 'hostname'
```

Use `-O proxy` for remote commands on either master. Ordinary multiplexed command sessions failed with a connection reset. For multiline remote Bash, pass LF-encoded input via Python `subprocess.run` with a timeout instead of relying on PowerShell native quoting. If a master is missing or stale, report the actual error and let the operator reestablish it and any required forwards from a native terminal. Leave any existing master and other forwards running.

| Windows `127.0.0.1` | Target from Ubuntu |
| --- | --- |
| `18000` | Dashboard `127.0.0.1:8000` |
| `13000` | Grafana `127.0.0.1:3000` |
| `13100` | Loki `127.0.0.1:3100` |
| `18443` | pfSense HTTPS `10.0.1.1:443` |
| `15514` | Syslog TCP `192.168.10.100:5514` |
| `15432` | PostgreSQL `127.0.0.1:5432` |

These are TCP forwards. Device UDP delivers directly to the lab collector. Use the already trusted browser session or verify pfSense with the previously verified public certificate and matching DNS name. Windows loopback HTTPS had failed native trust. The operator used native sessions for device authentication. Computer Use was unable to access the Edge window and the browser access host was unavailable. Do not weaken TLS or attempt to extract browser sessions.

### Completed changes and acceptance evidence

| Area | Completed work |
| --- | --- |
| Infrastructure | Preserved the running project, both VMX files, and device topology after VMware/GNS3 readiness recovery. Added the readiness-gated launcher and recovery notes. Warm startup and simulated cold readiness were exercised. Real cold start was skipped to preserve the lab. |
| Router-1 and Router-2 | Source addresses `192.168.10.1` and `192.168.20.1`. Markers `N42-AUD-R1-20261228T062405Z` and `N42-AUD-R2-20261228T062405Z` each had exactly one spool/envelope match, processor receipt, PostgreSQL catalog and KPI row, and Loki record. Event IDs `3aa55f196399146414b01f2bbad678de260d9fc8ca511262f02c730cc255a5d6` and `c56b97dd43103408d0f727529f872e357ddb421b7171e89ea8be21cc1f0eee05`. Each is a low-severity successful `configuration_change`. The two resulting `configuration-change` alerts are controlled internal test alerts with zero notifications. The RouterOS parser fix was released at 06:24:05 UTC in image `network-event-management:n42-routeros-audit-02fdb832d840`. The current image retains it. |
| pfSense transport | Operator saved and reopened the Syslog settings, confirming LAN IPv4 source, System Events, Firewall Events and remote destination `192.168.10.100:5514`. The synchronized capture recorded 83 UDP datagrams from `10.0.1.1`. Marker `N42-PF-20261228T065511Z` appeared once in the capture, spool and processor input. It was a generic transport marker and remained outside security-event normalization. The temporary capture exited and was removed. |
| pfSense normalization and deduplication | The parser accepts hostname-less BSD `filterlog` from the validated `fromhost-ip` allowlist. `PROCESSOR_PFSENSE_SOURCE_ADDRESSES` contains `10.0.1.1`; the packet addresses in the event remain the traffic addresses from the CSV. The timestamp retains the configured UTC interpretation. The worker uses durable receipts to avoid duplicate Loki pushes. IPv6, pass, malformed and generic logger records remain outside IPv4 `acl_deny`. The processor-only deployment passed at 07:12:23 UTC. Processor `a77c6293cbbc` runs `sha256:b4a5751a12b0f33a6c525adda1ef8f9b9ff5a6e867d58b349129e2b233f88b98`, selected by the protected `NETWORKSEC_PROCESSOR_IMAGE` setting. The other five containers kept their IDs, starts and images. The checkpoint resumed from byte `304962`; the original volumes and all 698 pre-cutover dead letters were preserved. |
| pfSense live E2E | Exact event ID `5eca2b4ad01e5af6eb8bd90ebddba5aec76068190928ff6c52400df86fd7bfc6` was received at `07:11:58.078362 UTC` with device event time `07:06:32 UTC`. It was a real medium-severity denied `acl_deny` on the verified device, with one exact receipt, PostgreSQL row, Loki record and Grafana KPI row. The fixed event-time interval `07:06:32` inclusive to `07:09:04 UTC` exclusive had the same 90 IDs across all four stores, zero Loki duplicates, and 90 original parse-message matches. Use event time for Grafana filters because the guest clock lagged collector receipt. |
| Grafana | Fixed the missing PostgreSQL datasource UID `networksec-kpi-postgres`, using the protected, read-only `networksec_kpi` login and seven reporting views. The Grafana-only rollout passed at 06:44:11 UTC. Grafana moved to container `a680b76d0dd8` on the same volume; Loki stayed default. The operator visually accepted both authenticated dashboards. Operations showed 146 events in its one-hour view, including pfSense `acl_deny` on `em1`. The 24-hour KPI view showed 151 total, 147 firewall, two configuration, two routing, 147 medium and four low. All six visible KPI panels rendered. Relative-window dashboard counts are separate from the fixed 90-ID reconciliation. |
| Crash Reporter investigation | Operator verified two December 24 PHP parse errors for `render.php` and the explicit message `No FreeBSD crash data found.` Archived execution records tie `render.php` to a temporary pfSense backup-transfer helper. The intended PHP strings were quoted, but archived console echo showed the quotes stripped when the command was passed to the appliance. A benign PowerShell 5.1 native argument test reproduced the quote loss. The historical renderer transfer failed; the application and live E2E remained healthy. No active generator or workflow was found. The historical script, backup files and crash report were left intact. |

### Test and rollback references

- Latest source validation passed Ruff lint, Ruff format and mypy. The fast suite passed 305 tests with 41 deselected. The isolated PostgreSQL/Loki integration run passed 34 on rerun after a readiness check. The deploy-base run passed 130 against `86a1b62` with the candidate and RouterOS overlay. The candidate image smoke test passed. An earlier isolated test traceback included a disposable database credential; it was invalidated and the isolated services were stopped. Live credentials were not involved. During the authorized Grafana rollout, all nine live KPI SQL queries and three Incident Operations queries passed as `networksec_kpi`. No tests were rerun during the pause.
- **Current processor rollback:** `/home/ubuntu/.local/state/networksec/releases/n42-pfsense-bsd-20261228T070718Z-B2eQhE`. It contains the OCI archive and rollback tag `network-event-management:n42-rollback-b960e9f8a868` (`sha256:b960e9f8a868266759267e8172262b0536bcb6ace641c71c161779783e772083`), validated SQLite backups, spool prefix snapshots, a verified PostgreSQL dump, hashes, `deploy.sh`, `live-proof.json`, `reconcile-pfsense.json` and `historical-replay-dry-run.json`. If specifically approved, run `bash /home/ubuntu/.local/state/networksec/releases/n42-pfsense-bsd-20261228T070718Z-B2eQhE/deploy.sh rollback`. It restores the prior processor image and its scoped Compose configuration while preserving current volumes and state. Use `candidate.tag` inside the release directory to confirm the exact configured image tag. Do not use the older RouterOS rollback wrapper for the current release.
- **Earlier releases:** RouterOS processor backup and rollout at `/home/ubuntu/.local/state/networksec/releases/n42-routeros-audit-20261228T062034Z-EdWXNk`. Grafana database backup, previous Compose configuration and rollout evidence at `/home/ubuntu/.local/state/networksec/releases/kpi-grafana-20261228-hnDtxM`. A Grafana rollback requires separate approval and a Grafana-only recreation on the existing volume. Restoring the protected Grafana database is a separately reviewed recovery action. Backups, secrets and raw data stay outside Git.

### Pending work and exact resume order

1. **Wait for explicit resume.** Read this section, the linked acceptance report and local `AGENTS.md`. After resume, verify local Git status, then reuse the existing SSH masters first. If current status is needed, start with read-only `GET /v2/computes` and project node status on the local controller, and `docker compose ps` plus `docker compose exec -T processor python -m app.processor.healthcheck` in `/home/ubuntu/NetworkSec`. Compare the processor image with the digest above. Report drift; do not recreate or replace anything. Do not repeat passed parser rollouts, Grafana provisioning, transport capture or visual acceptance solely because the account changed.
2. **RouterOS cleanup.** Get the operator's final read-only counts in the authenticated RouterOS consoles. On Router-1 use `/system/logging/print count-only where prefix="N42-AUD-R1-20261228T062405Z"`; on Router-2 use `/system/logging/print count-only where prefix="N42-AUD-R2-20261228T062405Z"`. Removal notices were observed but did not identify the test rule or establish a zero count. Record both results. If either is nonzero, stop before touching rules.
3. **Incidents and recovery.** The 07:30 UTC snapshot showed four natural pfSense `repeated-firewall-denies` alerts in `new` state and zero notifications, plus 111 pfSense catalog receipts in the preceding three minutes. The observed alert `8e18aa8d6886f1320f5f5205da908f9f5cb990096adcf19eadf7115338a045a5` had a system open transition and grew to 117 events. The rule is threshold 20 over 300 seconds and has no recovery type. OSPF incidents were zero. Observe naturally occurring lifecycle evidence read-only. A real incident/recovery exercise, router state change, acknowledgment or resolution belongs to a separate operator-approved scenario. Never label a timeout or quiet period as recovery.
4. **Configuration backup verification.** The Windows archive `%LOCALAPPDATA%/NetworkSecBackups/infra-20261224-220120` contains selected GNS3, VMX, RouterOS and VPCS files. The full pfSense config copy was historically present on the appliance and was checksummed there; the attempted Windows transfer failed. No verified, current full export covering the now-saved Syslog settings or offline restore check has been evidenced. Ask the operator to verify or provide an approved export through authenticated **Diagnostics → Backup & Restore** into protected storage. Verify timestamp, completeness and checksum without printing the XML or importing it into the running firewall. `infrastructure/pfsense/config.sanitized.xml` is a selected-section snapshot. Do not execute `render.php`, remove historical backup files, or clear or submit the Crash Reporter entries.
5. **Historical replay remains paused.** The operator declined execution. There were 685 eligible historical pfSense header-rejection rows before the cutover. The dry-run inspected the first 300 matching rows from offsets `6671` through `137026`, bounded below `304962`. It found 271 new IPv4 event IDs and 29 unsupported IPv6 rows. Zero duplicates were present in the batch, existing receipts, catalog and Loki. Estimated impact was 271 rows in each backing store, five affected rule windows and two new internal alerts. No writes were made. A future replay requires fresh explicit approval for the exact bounded input, refreshed deduplication and ordering checks, separate replay tracking and disabled delivery. Never reset the production checkpoint or delete original DLQ records.
6. **Remaining readiness.** Full config-export and offline restore verification, incident recovery, separate notification acceptance, live backing-chain continuity and actual cold-start acceptance remain open. Cold start requires its own maintenance approval and backups. The [VMware runbook](../../infrastructure/vmware/README.md) has the readiness order and rollback precautions. Leave the current running lab alone. The Crash Reporter showed two historical PHP errors and no FreeBSD crash data; nothing was submitted or cleared.

### Safety and authorization boundary

Previous authorization covered the specific completed processor and Grafana rollouts, pfSense Syslog configuration, and controlled RouterOS test alerts. It does not authorize a new rollout or further device changes. During the pause do not implement, deploy, replay, send notifications, terminate SSH sessions or forwards, stop services, close the running project, reboot, commit or push. Preserve topology, OSPF, routing, NAT, firewall rules, device settings and traffic records, VM disks and snapshots, named volumes, spool files, DLQ records and checkpoints. Do not change Windows security, firewall, TLS or credential settings. Never read or disclose populated environment files, credentials, tokens, private keys, cookie stores or raw device payloads. Use native operator authentication and bounded, read-only checks after resume.

## Detailed checkpoint after pfSense live E2E acceptance

On 2026-12-28 at 07:12:23 UTC the authorized pfSense processor-only rollout passed. The processor selects `NETWORKSEC_PROCESSOR_IMAGE` from the protected Compose environment and runs image `sha256:b4a5751a12b0f33a6c525adda1ef8f9b9ff5a6e867d58b349129e2b233f88b98`, container `a77c6293cbbc`. The Ubuntu checkout remains `86a1b6274ae053066d0333766ba811a4792905ad` with processor-scoped Compose changes alongside the prior Grafana provisioning. `PROCESSOR_PFSENSE_SOURCE_ADDRESSES=10.0.1.1` identifies the verified collector peer for hostname-less BSD only. Traffic source and destination are still taken from filterlog. Generic markers, IPv6 filterlog, pass records and malformed messages remain outside IPv4 `acl_deny` normalization. Durable event receipts protect Loki against duplicate pushes on replay and restart.

The old processor was healthy and caught up at byte `304962` before cutover. The new processor preserved the original spool inode, volumes and all 698 pre-cutover dead letters, advanced its checkpoint and passed the heartbeat and live-event checks. The five other services kept their container IDs and remained healthy. The protected backup, source patch, live proof and rollback files are in `/home/ubuntu/.local/state/networksec/releases/n42-pfsense-bsd-20261228T070718Z-B2eQhE`. The verified former processor image is `network-event-management:n42-rollback-b960e9f8a868` with ID `sha256:b960e9f8a868266759267e8172262b0536bcb6ace641c71c161779783e772083`. For an authorized rollback, run `bash /home/ubuntu/.local/state/networksec/releases/n42-pfsense-bsd-20261228T070718Z-B2eQhE/deploy.sh rollback`. This targets only the processor and preserves its current state. Rollback was not needed.

The exact accepted pfSense event is `5eca2b4ad01e5af6eb8bd90ebddba5aec76068190928ff6c52400df86fd7bfc6`, received at 07:11:58.078362 UTC from `10.0.1.1`, with wire time 07:06:32 UTC. The accepted cohort contained 90 real medium-severity `acl_deny` events, with all exact IDs matched in PostgreSQL, Loki and the Grafana KPI view under `networksec_kpi`. The `repeated-firewall-denies` rule opened the live internal medium alert `8e18aa8d6886f1320f5f5205da908f9f5cb990096adcf19eadf7115338a045a5`, count 85 and notification count zero at the check. OSPF incident count remained zero. No recovery evidence was generated. Preserve the device timestamp and use the event-time interval for Grafana, separate from receipt time.

The fast suite passed 305, Ruff and mypy passed, the isolated PostgreSQL/Loki integration rerun passed 34, and the exact deployed-base tests passed 130. The isolated services are stopped. The [live parser acceptance](../evidence/gns3-validation/2026-12-28-live-acceptance.md#pfsense-parser-deployment-and-live-e2e-acceptance) records the commands, test readiness issue, and exact proof.

**Historical replay is paused at the operator's direction.** The read-only batch inspected the first 300 of 685 eligible pre-cutover DLQ rows, found 271 new IPv4 IDs and excluded 29 unsupported IPv6 rows. No duplicates were present within the batch or in the catalog, Loki or processor receipts. It estimated two new internal alerts. Keep all existing dead letters and the live checkpoint intact. The report and `historical-replay-dry-run.json` contain the bounded offsets and expected impact. A future replay needs fresh explicit approval.

The operator confirmed authenticated visual acceptance for Network Event Operations and Network Event KPIs. A fixed `07:06:32?07:09:04 UTC` event-time comparison found the same 90 exact IDs in the durable processor receipts, PostgreSQL, Loki and the Grafana KPI view, with zero Loki duplicates and 90 matching original parse messages. See `reconcile-pfsense.json` in the protected release directory. The live pfSense alert grew to 117 events and remained `new` with one status-history entry and zero notifications. The rule has no recovery types. There were zero OSPF incidents and no observed controlled recovery.

The RouterOS temporary rule counts still need final operator confirmation. The operator inspected the pfSense Crash Reporter and supplied two PHP parse errors from December 24. The report states `No FreeBSD crash data found.` The archived backup session shows that `render.php` was a temporary encrypted-transfer helper in `/root/networksec-backup-20261224`. The console echo shows that PHP string quotes were stripped on the way to the appliance. A synthetic Windows PowerShell 5.1 native argument test reproduced the quote loss. No repository-side generator or active workflow reference was found. The renderer transfer failed, and the archived full config copy on the appliance was separate from the versioned sanitized XML. Keep the report and all backup files intact. See the [Crash Reporter evidence and backup investigation](../evidence/gns3-validation/2026-12-28-live-acceptance.md#pfsense-crash-reporter-and-historical-backup-helper).

The latest operational checks found all ten GNS3 nodes started, six healthy services and a successful pinned HTTPS response from pfSense. At 07:30 UTC PostgreSQL showed four live pfSense alerts in `new` state with zero notifications, and 111 new pfSense events in the preceding three minutes. The rule still has no recovery type and OSPF incidents remain at zero. A real OSPF incident or controlled recovery needs a separately authorized scenario. Keep external notifications off.

## Earlier checkpoint after real-device acceptance and Grafana repair

On 2026-12-28, both approved RouterOS markers were verified through the raw spool, envelopes, processor receipts, PostgreSQL catalog and Grafana views, and Loki. Router-1 was received at 06:30:15 UTC and Router-2 at 06:30:39 UTC. The normalized events were low-severity successful configuration changes. The operator reported both rendered in Network Event Operations and supplied explicit screenshot details for Router-1. Router-2 was independently verified in every backing store. See the [current acceptance evidence](../evidence/gns3-validation/2026-12-28-live-acceptance.md#real-device-persistence-and-grafana-kpi-repair) for both exact event IDs and controlled internal alert IDs. Notification counts stayed at zero. The processor is healthy at offset 6,090 with four event receipts. Two additional unsupported rule-removal notices account for ten total dead letters. The removal notices do not establish the routers' final rule counts, and the operator's local counts are still pending.

The KPI warnings came from missing datasource UID `networksec-kpi-postgres` in live Grafana. The seven PostgreSQL reporting views already existed. Compose now optionally provisions the UID through `infra/grafana/kpi-postgres.datasource.yaml` and the protected reader password. At 06:44:11 UTC the approved Grafana-only rollout passed. The dedicated `networksec_kpi` login is read-only and has access to the seven Grafana views. The five other containers, including the patched processor, kept their container IDs and starts. Loki remains Grafana's default datasource. All nine live KPI queries and three incident dashboard queries passed as the actual reader. Authenticated post-fix panel rendering still needs a browser refresh. In the repository, 298 fast tests and five isolated PostgreSQL integration tests passed. Isolated Grafana also passed all seven KPI filter cases plus the incident queries.

The Grafana rollout evidence and protected pre-change backup are in `/home/ubuntu/.local/state/networksec/releases/kpi-grafana-20261228-hnDtxM`. Ubuntu still checks out `86a1b62` with the scoped Compose edit and new datasource file, and retains the reader setting in its protected environment. Avoid overwriting those files during unrelated work. A Grafana rollback, if authorized, restores the previous Compose Grafana configuration for a Grafana-only recreation on the same volume. The protected backup preserves its pre-change database; restore that backup only under a separate, reviewed recovery procedure.

The operator manually saved and reopened the pfSense Remote Logging settings after Computer Use could not open Edge. The operator verified the destination `192.168.10.100:5514`, LAN IPv4 source, and System Events and Firewall Events. The fresh 120-second capture matched `N42-PF-20261228T065511Z` exactly once on `ens33`, from `10.0.1.1` to UDP `5514`. It also appeared once in the raw spool and once in the processor envelope stream at 06:56:06.072557 UTC. The generic marker entered the expected unsupported-format dead letter. Capture metadata is in the `N42-PF-20261228T065511Z` subdirectory of the protected Grafana release. The observer stopped and its container was removed. Keep this successful transport trace separate from the previous absent pfSense marker and unconfirmed RouterOS script-marker trace.

Genuine pfSense firewall block records reached the collector. The remote BSD header omits the hostname, which the currently deployed filterlog parser requires for pfSense attribution. Native records reached `parse_malformed:invalid_filterlog_header`. A read-only test found that 61 IPv4 block payloads parsed as `acl_deny` with a diagnostic hostname inserted in memory. Their UTC wire timestamps were approximately 283–286 seconds before receipt. PostgreSQL, Loki and Grafana-backed pfSense event counts remained zero. Do not repeat the successful transport capture without a new reason. A follow-up processor change needs verified source attribution, a timestamp policy, regression tests and separate deployment approval. See the [pfSense capture and parser evidence](../evidence/gns3-validation/2026-12-28-live-acceptance.md#pfsense-saved-settings-and-synchronized-transport-acceptance).

Live incident and recovery, external delivery and cold-start acceptance remain outside the verified demo scope.

## Earlier checkpoint after the processor rollout

On 2026-12-28 at 06:24:05 UTC, the operator-approved processor-only rollout passed. The Ubuntu checkout remains at `86a1b6274ae053066d0333766ba811a4792905ad`. The processor now runs `network-event-management:n42-routeros-audit-02fdb832d840` (`sha256:b960e9f8a868266759267e8172262b0536bcb6ace641c71c161779783e772083`). The image derives from the previously running local image and adds only the reviewed RouterOS parser file. It retains the previous entrypoint, runtime user and dependencies. The other five Compose services kept their container IDs, start times and images. Both SSH masters and the running GNS3 project remain available.

- At cutover, the processor checkpoint and complete spool position were both 4,422 bytes. The new processor retained the same spool inode, named volumes, two historical event receipts and eight dead letters. The health command passed and the heartbeat advanced across two checks. The collector stayed online. No backlog was queued at cutover.
- Protected backup and rollout evidence are in `/home/ubuntu/.local/state/networksec/releases/n42-routeros-audit-20261228T062034Z-EdWXNk`. The directory holds verified SQLite backups, spool copies, a PostgreSQL archive, the OCI rollback image archive, checksums and the rollout log. The runtime state stayed on the original volumes throughout.
- The old image is still available as `network-event-management:n42-rollback-713086ff20a1` with image ID `sha256:713086ff20a17b5eedf736400a49dd834b15f0cca4a9891356d4bbb931c927aa`. The release's `deploy.sh` rolls back the processor automatically on cutover acceptance failure. `bash /home/ubuntu/.local/state/networksec/releases/n42-routeros-audit-20261228T062034Z-EdWXNk/deploy.sh rollback` explicitly runs the same verified processor-only rollback when authorized. No rollback was needed for this cutover.
- Future processor recreation must select the candidate image via `NETWORKSEC_APP_IMAGE` for that processor-only Compose operation. The shared default tag was preserved for the dashboard. A general Compose recreation using the default image would restore the old processor parser. Keep the runtime change documented until a separate source deployment takes over.
- The approved fresh audit markers are `N42-AUD-R1-20261228T062405Z` and `N42-AUD-R2-20261228T062405Z`. The operator has the exact add, local count, targeted removal and cleanup commands for a disabled temporary memory rule on each router. Use `trace-readonly.py` in the release directory to correlate the markers across the spool, processor, PostgreSQL, Loki and Grafana views. Any resulting `configuration-change` alerts are controlled internal test alerts. No notification bot is running. The earlier synchronized script-marker emission remains unconfirmed.
- Grafana sign-in and rendered panel checks are operator actions at [Network Event Operations](http://127.0.0.1:13000/d/network-event-operations) and [Network Event KPIs](http://127.0.0.1:13000/d/network-event-kpis). PostgreSQL returns the historical KPI rows directly. There is no non-superuser login with access to the KPI view, so verify the datasource and its grants in the authenticated session before accepting the PostgreSQL panels. For pfSense, trusted WebGUI authentication and Syslog evidence are pending. HTTPS from Ubuntu returned 200 with the verified public certificate and matching hostname. The Windows loopback endpoint still fails certificate trust. The coordinated pfSense transport marker is `N42-PF-20261228T062405Z`.
- Genuine incident and recovery acceptance, mapped OSPF reporters, approved external delivery and real cold-start testing remain separate. The operator has approved the processor change and two internal test alerts only. See the [current acceptance record](../evidence/gns3-validation/2026-12-28-live-acceptance.md#processor-only-rollout-and-controlled-device-acceptance).

The remaining sections preserve the pre-rollout handoff and its evidence.

**Checkpoint:** 2026-12-28, Windows host with PowerShell. Workspace is `C:/Users/ADMIN/Desktop/NetworkSec`. This document contains no credentials. Both VMs and the lab are running. The next session should begin with read-only checks and preserve the worktree and runtime state.

## 1. Architecture and current objective

NetworkSec is a Python 3.12 network event management lab. GNS3 runs two MikroTik CHRs, pfSense, VPCS clients and a web terminal on the VMware-hosted GNS3 compute. A separate Ubuntu VMware guest runs the backend. Syslog goes to rsyslog, which writes raw messages and JSON processor envelopes. The processor parses, normalizes and correlates records. PostgreSQL holds the catalog, incident and alert state, and Grafana query views. Loki holds normalized events. FastAPI provides the Dashboard and operational API; Grafana is the read-side visualization. A Telegram notification workflow exists in the codebase. No delivery worker was present in the observed six-service live deployment.

The lab can demonstrate routing, actual RouterOS UDP receipt of audit telemetry, and synthetic Syslog processing. The next objective is to close the device-marker trace, then validate supported device-event persistence, pfSense Syslog, Grafana rendering, and notification readiness. The new RouterOS parser is local only. Treat operator-provided console evidence, actual device logs, synthetic test inputs, and isolated fixture runs as separate evidence classes.

## 2. Git and files to preserve

The primary worktree is on `grafana-only` tracking `origin/grafana-only`. HEAD is `66ecc78acde202da6c3399a07222f9c23f7c0beb`. There were no staged changes at capture. The live Ubuntu backend reported revision `86a1b6274ae053066d0333766ba811a4792905ad` in the acceptance checks. This matches the clean `main` worktree at `artifacts/backend-main`. The integration worktree `artifacts/backend-integration` is at `36bebf5`; `artifacts/backend-source` is detached at `66ecc78`. The parser patch is in the primary worktree. Do not switch branches, reset, or assume the live backend is built from this dirty worktree.

All files added or modified in this session and visible in the worktree at handoff:

| Status | Path | Purpose |
| --- | --- | --- |
| Modified | `.gitignore` | Allowlist only the new sanitized RouterOS parser fixture. |
| Modified | `app/parsers/mikrotik.py` | Recognize the captured default-format logging-rule audit shape. |
| Modified | `tests/test_multi_vendor_parsers.py` | Positive normalization and negative classification regressions. |
| Modified | `docs/deployment.md` | Startup and live acceptance references. |
| Modified | `infrastructure/mikrotik/Router-1.rsc` and `Router-2.rsc` | Provenance comments only. Executable export lines match the archived copies. |
| Modified | `infrastructure/pfsense/README.md` | Authorized WebGUI Syslog setup, validation and rollback. |
| Modified | `infrastructure/vmware/README.md` | Recovery evidence, startup procedure and separate cold-start acceptance plan. |
| Untracked | `docs/evidence/gns3-validation/2026-12-28-live-acceptance.md` | Main acceptance record, including actual RouterOS settings and synchronized trace. |
| Untracked | `fixtures/logs/mikrotik-logging-audit.log` | Reconstructed fixture with fictional actor and example arguments. |
| Untracked | `infrastructure/gns3/Start-LabProject.ps1` | Idempotent readiness-gated launcher for the existing project. |
| Untracked | `docs/handoff/CODEX_HANDOFF.md` | This handoff. |

Repository snapshots and runtime artifacts from before this session also exist under `artifacts/`. The launcher wrote logs under `%LOCALAPPDATA%/NetworkSec/`. Read-only comparisons and ordinary node startup used a checksum-verified backup at `%LOCALAPPDATA%/NetworkSecBackups/gns3-recovery-20261228-115951` containing the saved project and both VMX files. The earlier infrastructure export archive is `%LOCALAPPDATA%/NetworkSecBackups/infra-20261224-220120`. These are outside Git. The normal start of the existing lab assigned Ubuntu's GNS3-managed NIC to VMnet2 and updated webterm's runtime container ID. Project and node IDs, link endpoints, MACs, adapter count and the NAT NIC were preserved. No fix altered VM permissions, removed lock files, or edited disk images.

## 3. Running topology and hypervisor

- GNS3 controller `http://localhost:3080/v2` and VM compute `http://192.168.121.128:80/v2` are version `2.2.61`. Both computes were connected and the existing lab showed **10 started nodes and 10 links** at handoff.
- Project **NetworkSec-N4.2**, UUID `9daf8d86-4bd1-4bd0-8898-a125e3eac128`. Open the registered copy at `C:/Users/ADMIN/GNS3/projects/NetworkSec-N4.2/NetworkSec-N4.2.gns3`. The repository reference is `infrastructure/gns3/NetworkSec-N4.2.gns3`. The Phase 7 project under `gns3/topology/` is a separate topology.
- VMware Workstation **17.6.3**. GNS3 VMX `D:/Vmware/GNS3 VM/GNS3 VM.vmx`; Ubuntu VMX `D:/Vmware/Ubuntu 64-bit/Ubuntu 64-bit.vmx`. GNS3 VM has 2 vCPUs, 4096 MiB, VMnet1 host-only and a separate NAT adapter. Windows VMnet1 is `192.168.121.1/24`, and the VM is `192.168.121.128`. Its secondary NAT address was `192.168.3.128/24`. Ubuntu uses VMnet2 for the GNS3 lab NIC and VMnet8 NAT for management. Windows VMnet8 is `192.168.3.1/24`.
- VMware logs show ULM and a Windows hypervisor. The GNS3 guest exposes neither `vmx` nor `svm`, has no `/dev/kvm`, and has no loaded KVM modules. `/opt/gns3/server/gns3_server.conf` sets `enable_kvm = false`. Both CHRs and pfSense run with QEMU TCG. Nested VT-x/EPT previously failed on this host. Preserve the current Windows settings.
- GNS3's local controller configuration is `%APPDATA%/GNS3/2.2/gns3_controller.ini`. Native VMware startup for `GNS3 VM` is already enabled and configured to stop the VM on controller exit. Controller log is `%APPDATA%/GNS3/2.2/gns3_server.log`. The launcher gates opening on VMware state, guest IP, HTTP version and registered compute connectivity. A prior load returned HTTP 409 before compute readiness and HTTP 201 after readiness. Warm runs, refusal of the wrong VM, a timeout case and simulated cold startup passed. Real cold startup was deliberately not tested while the lab was running.

| Node | Addressing and role | Console on GNS3 VM |
| --- | --- | --- |
| Router-1 | `10.0.1.2/30` toward pfSense, `10.0.12.1/30` OSPF transit, `192.168.10.1/24` LAN and Syslog source. Default via `10.0.1.1`. | TCP 5000 |
| Router-2 | `10.0.2.2/30` toward pfSense, `10.0.12.2/30` OSPF transit, `192.168.20.1/24` LAN and Syslog source. Default via `10.0.2.1`. | TCP 5002 |
| pfSense | WAN via NAT1 DHCP, LAN `10.0.1.1/30`, OPT1 `10.0.2.1/30`. Lab collector route via Router-1. | VNC TCP 5900 |
| NAT1 | `192.168.42.1` observed gateway for pfSense WAN | None |
| Switch1 | Router-1 LAN, access VLAN 1 links to PC1, PC2, Ubuntu and webterm | None |
| Ubuntu64-bit-1 | `ens33` `192.168.10.100/24`, `ens37` `192.168.3.133/24`, default via `192.168.3.2`. Transit and remote LAN routes via `192.168.10.1` on ens33. | Local VMware node, SSH via management IP |
| PC1 | `192.168.10.11/24`, gateway `192.168.10.1` | TCP 5007 |
| PC2 | `192.168.10.12/24`, gateway `192.168.10.1` | TCP 5009 |
| PC3 | `192.168.20.13/24`, gateway `192.168.20.1` | TCP 5011 |
| webterm-1 | Attached to Switch1. No stable IP was verified. | VNC TCP 5901 |

Router-1 node UUID `d2f09cf2-5940-46fa-ae80-9e395d2c9108` and Router-2 UUID `a34c13f8-77bb-410c-8882-448b2d0eec71`. They use separate persistent per-node `project-files/qemu/<node_id>/hda_disk.qcow2` attachments referencing template `chr-7.24.6.img`. OSPF link ID `f41cafd7-7fa8-44da-9a72-ef9c52dea03d`. Switch1-to-Ubuntu link ID `3fa8101c-4856-4b2f-9473-42059e302eec`. The lab also has a direct Router-2-to-PC3 link and separate Router-1 and Router-2 uplinks to pfSense. See [the ten-link model](../../infrastructure/addressing.md).

## 4. SSH and existing port forwards

Use the **same Windows host and user profile** to reuse the sessions. Both operator-authenticated Git for Windows OpenSSH masters responded at handoff. Changing Codex accounts does not transfer a shell to another host or user profile. Verify availability before relying on these sockets.

~~~powershell
$ssh = 'C:/Program Files/Git/usr/bin/ssh.exe'
$g = '/c/Users/ADMIN/AppData/Local/NetworkSec/gns3-audit.sock'
$u = '/c/Users/ADMIN/AppData/Local/NetworkSec/ubuntu-audit.sock'
& $ssh -S $g -O check gns3@192.168.121.128
& $ssh -S $u -O check ubuntu@192.168.3.133
& $ssh -T -o BatchMode=yes -o ConnectTimeout=5 -S $g -O proxy gns3@192.168.121.128 'uname -r'
& $ssh -T -o BatchMode=yes -o ConnectTimeout=5 -S $u -O proxy ubuntu@192.168.3.133 'hostname'
~~~

Plain multiplexed command sessions failed with `mux_client_request_session: read from master failed: Connection reset by peer`. The same masters successfully run remote commands with **`-O proxy`**. Use that mode and bounded local/remote timeouts. For multi-line remote shell commands, calling Git SSH from Python `subprocess.run` with LF-encoded bytes on stdin avoids PowerShell's newline and native quoting issues. Do not terminate either master. If a control check says `No such file or directory` or exits 255, report the actual error and ask the operator to reopen that master manually using their own terminal:

~~~powershell
& $ssh -M -S $g -o StrictHostKeyChecking=yes -N gns3@192.168.121.128
# In a separate terminal
& $ssh -M -S $u -o StrictHostKeyChecking=yes -N ubuntu@192.168.3.133
~~~

The operator enters credentials only in the native terminal. Existing Ubuntu master forwards are bound to Windows `127.0.0.1`.

| Windows port | Destination from Ubuntu |
| --- | --- |
| 18000 | Dashboard `127.0.0.1:8000` |
| 13000 | Grafana `127.0.0.1:3000` |
| 13100 | Loki `127.0.0.1:3100` |
| 18443 | pfSense `10.0.1.1:443` |
| 15514 | Syslog TCP `192.168.10.100:5514` |
| 15432 | PostgreSQL `127.0.0.1:5432` |

The forwards carry TCP. Run UDP probes only on the authorized lab path. No shared router SSH credentials or pfSense login are established. The operator authenticated manually on both RouterOS consoles. pfSense port 22 on the lab LAN timed out. The WebGUI responded to TLS from Ubuntu; its self-signed certificate failed strict HTTPS validation. Its observed DNS SAN is `pfSense-6b2d0c0e27cb5` and public certificate SHA-256 is `61E1D5E0C3E86A3BF88B78994E46FFB745181079EC8A26764771EFDD131E0480`. Verify via a trusted channel before management access.

## 5. Live Compose deployment

The established Ubuntu project is `network-event-management` in `/home/ubuntu/NetworkSec`, using `compose.yaml`. The last complete health check identified six running, healthy services: `dashboard`, `grafana`, `loki`, `postgres`, `processor`, and `rsyslog`. The worker heartbeat exited 0. Dashboard, Grafana, Loki and PostgreSQL are published on Ubuntu loopback only. rsyslog publishes **TCP and UDP** on `192.168.10.100:5514`. In the latest trace its container IP was `172.18.0.6`, on bridge `br-098e1356e1df`; its UDP socket was `0.0.0.0:5514`. Re-read these volatile addresses before capturing. No bot was running.

Run read-only health checks in the established project using the Ubuntu SSH proxy. Use separate commands or LF stdin instead of nested Windows shell quoting.

~~~bash
cd /home/ubuntu/NetworkSec
docker compose ps --format '{{.Service}} | {{.State}} | {{.Health}}'
docker compose port --protocol tcp rsyslog 5514
docker compose port --protocol udp rsyslog 5514
docker compose exec -T processor python -m app.processor.healthcheck
~~~

The collector stores `/var/log/networksec/raw.log` and `/var/log/networksec/processor.jsonl` in the rsyslog container's shared spool. The processor SQLite state contains checkpoints and `processor_dead_letters`. Use read-only, marker-filtered queries that output counts and sanitized fields. Avoid dumping raw logs, whole Compose settings or environment variables. Useful protected data stores and queries include PostgreSQL `event_catalog`, `kpi_event_facts`, `ospf_incidents` and `aggregated_alerts`, and Loki streams with `job="network-events"`. Grafana's health endpoint returned HTTP 200 and database `ok`. Dashboard `/health` and Loki `/ready` also returned HTTP 200.

## 6. RouterOS logging and device evidence

The operator read the actual settings on both routers. They use the built-in **`remote`** action, target remote, destination `192.168.10.100:5514`, protocol UDP, format `default`, and VRF main. Router-1 source is `192.168.10.1`, and Router-2 source is `192.168.20.1`. Both have rules for `info`, `warning`, `error`, and `critical` directed to `remote` with empty prefixes and regexes. The operator listing did not explicitly include disabled flags. There is no `networksecudp` action or rule. Earlier instructions for a second action were superseded. Do not add duplicate rules or change configuration before isolating a failure.

- **Actual RouterOS traffic:** The live spool contained four headerless `system,info log rule added by console:…` audit notices from each expected source. The sanitized payload review identified rule additions pointing to `remote` for the four topics above. All eight reached the processor; the currently deployed parser dead-lettered them as `parse_unknown:unsupported_format`. They are genuine device audit records, with no verified security incident. Receipt proves the UDP path works for these datagrams.
- **Device transport markers:** The operator reported emitting `N42-DEVICE-R1-20261228` and `N42-DEVICE-R2-20261228`. Exact probes found zero matches. A later synchronized window announced `N42-CAP-R1-20261228T055940Z` and `N42-CAP-R2-20261228T055940Z`. It closed with zero at the GNS3 uplink, Ubuntu `ens33`, Docker bridge and spool. The operator has not confirmed emission or local log visibility in that window. Do not infer a failing hop from these zeros. All observers exited and the capture-only container was removed. No raw PCAP was retained.
- **Synthetic TCP:** `N42-SYNTH-TCP-20261228T053035Z`, event ID `4903a9843701c9b171595aa4f0a673b02b5e30ca3dcf92eb796f7f4f633af481`.
- **Synthetic UDP:** `N42-SYNTH-UDP-LAB-20261228T053623Z`, event ID `98b31a0c56dbb352b3c7b263971f7e1fa8c1a7e15ad2c5dd242af1fc8729e32c`.

Both synthetic events were separate successful end-to-end controls to the lab collector. Each was normalized as MikroTik schema 1.1 `routing_neighbor_state_change` with state `2-WAY`, present in PostgreSQL and Loki and visible to the Grafana data view/query. They were intentionally intermediate states. A read-only live query returned two synthetic KPI records, zero OSPF incidents and zero aggregate alerts. Windows-to-Ubuntu management-IP UDP was a separate negative control because Syslog is bound to the lab IP.

## 7. Local parser work and regression evidence

`app/parsers/mikrotik.py` now recognizes the captured headerless RouterOS default-wire console audit pattern `system,info log rule added by console:… (*… = /system logging add …)` when collector source-host context is supplied. It keeps schema 1.0 and emits a low-severity, successful `configuration_change` with action `configured`, vendor severity `info` and message `log rule added`. It uses receipt time because the input has no device timestamp, uses collector host context for device naming, retains the raw input, and does not assign an actor or invent an origin IP. The normalizer does not upgrade script messages into alerts or change the incident rules.

`fixtures/logs/mikrotik-logging-audit.log` is a sanitized reconstruction. Tests cover the audit record, required attribution, and rejection of script lookalikes, generic transport markers, and unrelated system messages. A read-only replay on Ubuntu with the local candidate loaded in a separate transient Python process classified **all eight** captured audit records correctly. No live process was replaced and no message was replayed into active ingestion or storage. Production parser revision `86a1b62` still rejects that wire shape. **Deployment, prior dead-letter replay and actual persisted audit-event acceptance remain pending.**

Supported live formats include dated RouterOS console login failures, tested RouterOS OSPFv2 state-change shapes with console or timestamped BSD/ISO headers, and pfSense-branded timestamped IPv4 `filterlog[PID]` CSV block records in `app/parsers/firewall.py`. Headerless default-format OSPF messages and generic `script,info` or pfSense `logger` markers are outside verified normalization. No captured pfSense sample justified changing its parser.

Tests on the primary worktree: **297 passed, 38 skipped, 1 deselected**, Ruff lint and format passed, mypy passed for 71 files. Parser compatibility selection returned **80 passed**. The focused fixture tests still passed after the final filename was established. Earlier integrated-backend isolated selection returned **42 passed** for OSPF detection/recovery, worker behavior, aggregate notifications and simulated delivery. These software tests do not verify actual device persistence or live alert delivery.

## 8. Acceptance and remaining work

| Status | Evidence |
| --- | --- |
| PASS | Powershell runner returned `CODEX_RUNNER_OK` with exit code 0. VMware locks matched live owner processes after full access. The current compute and topology run successfully. |
| PASS | Operator authenticated on both RouterOS consoles. Router-1 sees Full neighbor `2.2.2.2` via `10.0.12.2` and active OSPF route `192.168.20.0/24` through it. Router-2 sees Full neighbor `1.1.1.1` via `10.0.12.1` and active route `192.168.10.0/24` through it. Both default gateways, gateway and cross-LAN pings, and Ubuntu lab-IP connectivity passed. |
| PASS | Six healthy Compose services, both SSH masters with proxy mode, synthetic TCP and UDP processing, PostgreSQL/Loki persistence, and two Grafana data rows. |
| PASS | Eight real RouterOS logging-rule audit datagrams at the collector. Local parser fixes and tests passed. Guest KVM check confirmed software-only QEMU. |
| FAIL / INCONCLUSIVE | Earlier marker receipt failed. The synchronized attempt found zero, but emission during the active window was unconfirmed. Exact failed layer is unknown. Current deployed parser does not normalize the observed audit records. |
| BLOCKED | Production parser deployment needs explicit approval and a versioned deployment plan. pfSense remote Syslog needs a trusted, authenticated WebGUI session and actual supported device traffic. Rendered Grafana panels need an authenticated operator session. |
| NOT TESTED | Actual normalized device-event persistence after rollout, live controlled incident and recovery, external alert delivery, authoritative live overlay provenance/backing-chain continuity, and real cold-start acceptance. No genuine incident was observed or fabricated. |

The historical restricted-runner failure was `A file access error occurred on the host or guest operating system` with exit `-1`. The VM was already running when full access returned, so the earlier error was not isolated with a repeated cold launch. Keep the present working lab up.

## 9. Historical next steps from before the rollouts

1. **Read-only recheck.** Run `git status --short --branch` at the primary root, the two `ssh -O check` commands, `GET http://localhost:3080/v2/computes), and the existing Ubuntu Compose health checks. If a fresh session runs on a different host/user or the sockets are gone, ask the operator to authenticate manually. Do not probe passwords or change credentials.
2. **Coordinate the missing trace.** Ask whether the previous unique markers appeared in each router's local log. If emission was unconfirmed or outside the window, arrange a fresh window with the operator ready at both consoles. Keep the verified `remote` action. Start bounded simultaneous observers, verify their readiness, then announce unique Router-1 and Router-2 markers. The operator runs `:log info "N42-CAP-R1-<new-UTC>"` and the corresponding R2 command exactly once, and confirms via filtered `/log/print`. Do not start capture while waiting for readiness.
3. **Trace only the lab path.** GNS3-to-Ubuntu link uses the Windows/GNS3 uBridge UDP tunnel, observed Windows port 10000 and guest port 20016, with the VMnet2 NIC. On GNS3 guest, noninteractive sudo was available for a bounded eth0 tunnel capture. Decode the inner Ethernet IPv4/UDP frame for expected IPs and destination 5514, allowing 514 for mismatch diagnosis. On Ubuntu, observe `ens33`, the bridge toward the current rsyslog container IP, then the raw and processor spools. Ubuntu noninteractive sudo was unavailable; a short-lived, read-only existing-image observer used host networking and only CAP_NET_RAW, no volumes, no full privileges and `--rm`. An operator-run scoped tcpdump is an alternative. Capture and output only marker IDs and headers, and verify cleanup of diagnostic processes. Do not touch existing containers. A local-log hit with a missing next hop is useful evidence; a zero without confirmed emission is inconclusive.
4. **Review the local parser patch.** Verify clean regression results and compare with the deployed commit. If the operator explicitly authorizes deployment, prepare a small reviewed change against `86a1b62`, retain the current image tag and state, and coordinate an approved rollout of the affected backend components. No deployment, branch changes or data replay are pre-authorized by this document. After rollout validate a newly observed supported device audit record from each router in rsyslog, processor, PostgreSQL and Loki. Replay historical dead letters only with separate approval and a duplicate-safe plan.
5. **Complete pfSense and Grafana acceptance.** In the operator's trusted pfSense WebGUI, use **Status → System Logs → Settings**, LAN/IPv4 source and destination `192.168.10.100:5514`. Initial System Events and a unique `logger` test confirm transport from `10.0.1.1`. For parser verification, separately observe an existing logged IPv4 firewall block with Firewall Events forwarding enabled. Preserve rules, routes and existing destinations. Use the existing loopback Grafana tunnel and ask the operator to sign in to [Network Event Operations](http://127.0.0.1:13000/d/network-event-operations) and confirm rendered rows/panels. Health and data queries alone do not verify rendering.
6. **Finish demo scope and notifications.** Confirm any genuine incident/recovery scenario and a designated test sink with the operator before creating live alerts or sending to an external recipient. The isolated 42-test run already covers the local logic. Do not disturb a live OSPF adjacency. Keep the final evidence matrix explicit about synthetic, device-generated and genuine incident evidence.
7. **Schedule cold startup separately if requested.** Document the approval and maintenance window first. The warm path and simulated readiness race are already tested. Do not stop the running project to repeat them.

## 10. Runbooks, tests and tool requirements

- [Live acceptance and exact evidence](../evidence/gns3-validation/2026-12-28-live-acceptance.md), including source IPs, capture marker IDs, normalized control event IDs and deployment state.
- [Infrastructure snapshot](../../infrastructure/README.md), [addressing and links](../../infrastructure/addressing.md), [VMware startup, cold-start and rollback](../../infrastructure/vmware/README.md), [Windows VMware model](../../infrastructure/vmware/windows-lab.yaml), [startup script](../../infrastructure/gns3/Start-LabProject.ps1), and [pfSense procedure](../../infrastructure/pfsense/README.md).
- [Backend deployment](../deployment.md), [Ubuntu checklist](../ubuntu-deployment-checklist.md), [testing](../testing.md), [backend acceptance matrix](../backend-acceptance-matrix.md) and the tracked [main merge report](../integration/backend-merge-report.md).
- The repository-specific rules are in `C:/Users/ADMIN/Desktop/NetworkSec/AGENTS.md` in the source worktree. They require typed Python 3.12, fixture-backed vendor parsing, explicit processing/storage/notification boundaries, regressions for bug fixes, and preservation of topology, raw logs, test harness and existing data. Use repository fixtures plus vendor docs when recognizing formats. Unsupported inputs stay unknown. `compose.yaml` is the supported deployment model.
- No MCP connector or browser/desktop automation is required. Work CLI-first with the native PowerShell runner, Git OpenSSH and the local GNS3 controller API. The user's documentation rule is to use the **Context7 CLI** for library/framework/API/CLI questions: resolve via `npx.cmd ctx7@latest library <official-name> "<query>"`, then fetch via `npx.cmd ctx7@latest docs <id> "<query>"`. Use a narrow query and at most three requests per question. Follow the new session's actual network permissions. Do not put secrets into documentation queries. Do not use Sky Dive, Computer Use, desktop automation or subagents for this handoff workflow.

Local checks from the primary root:

~~~powershell
$py = './.venv/Scripts/python.exe'
& $py -m ruff check app tests scripts
& $py -m ruff format --check app tests scripts
& $py -m mypy app
& $py -m pytest -o 'addopts=' -q -p no:cacheprovider -m 'not e2e and not syslog_integration'
& $py -m pytest -q tests/test_multi_vendor_parsers.py tests/test_ospf_parsers.py tests/test_normalizer.py
~~~

The 42-case incident suite was run from `artifacts/backend-main` with `tests/test_ospf_correlation.py tests/test_ospf_notifications.py tests/test_aggregated_notifications.py tests/test_processor.py tests/test_ospf_observability.py`. Use the same root Windows venv. Integration fixtures that need PostgreSQL and Loki require isolated, disposable services and test environment variables such as `NETWORKSEC_TEST_POSTGRES_DSN` and `NETWORKSEC_TEST_LOKI_URL`. Never point destructive or fixture-driven integration suites at the live backend. Browser E2E requires the configured Playwright environment and explicit scope.

## 11. Historical safety and rollback notes

- Preserve the running lab, native GNS3 startup configuration, both authenticated SSH masters, existing VM disks/snapshots/locks, configured MACs and NICs, topology, router/pfSense settings and backend containers/volumes.
- Never reboot Windows, stop or restart services, reset devices, change routes or OSPF, switch hypervisor mode, alter Hyper-V/VBS/Credential Guard/Memory Integrity or BIOS, rotate credentials, or weaken TLS without explicit operator authorization. Keep the existing `remote` actions and avoid duplicate delivery.
- No secrets in chat, docs, Git, command arguments, captures or test reports. Do not read or print a populated `.env`, private keys, tokens, credential-store content or raw production logs. Manual authentication belongs in the operator's own terminal or authorized WebGUI. Do not commit, push, deploy or send to an external alert recipient without explicit authorization.
- Time-box remote commands and captures. Preserve raw spool data. Use narrowly scoped read-only queries, ephemeral capture resources and documented diagnostic markers. If a change is explicitly approved, verify the specific backup and set rollback before changing the target.
- This handoff adds documentation only. The local parser can be rolled back by reverting just the parser code, test, fixture and allowlist changes after review. No live rollback is required for it. In a future authorized rollout, preserve the previous backend image and state, and use the existing deployment and rollback procedures. Do not use `docker compose down -v`, truncation or destructive Git cleanup.
- Use the [VMware runbook](../../infrastructure/vmware/README.md) for verified VMX/project backups and the approved maintenance procedure. Do not restore a whole VMX or project into a running lab to undo transient metadata.

## 12. Historical pre-rollout continuation prompt

~~~text
Continue NetworkSec-N4.2 in C:/Users/ADMIN/Desktop/NetworkSec. Read docs/handoff/CODEX_HANDOFF.md, AGENTS.md if present, and docs/evidence/gns3-validation/2026-12-28-live-acceptance.md first. Start with read-only Git, SSH master, GNS3 compute and Compose health checks. Reuse the already authenticated Git OpenSSH masters using -O proxy, with bounded timeouts. Do not close either master.

The lab is running, OSPF is Full on both routers, all six Compose services were healthy, synthetic TCP and UDP persisted in PostgreSQL and Loki, and eight genuine RouterOS audit records reached the collector through the existing remote action. The script marker trace was inconclusive because synchronized emission was not confirmed. Preserve current RouterOS config. Coordinate with me before opening a fresh trace and tell me the exact one-time marker commands once all observers are ready. Track the GNS3 uplink, Ubuntu ens33, Docker bridge and collector. Do not create duplicate rules or propose a fix before locating the failure.

A local narrow parser patch covers the observed RouterOS logging-rule audit format. It passed 297 fast tests, Ruff and mypy and classified all eight samples in read-only replay, but it is not deployed. Keep generic script markers outside normalization. Do not deploy or replay without explicit approval. Complete the authorized pfSense Syslog and supported-event checks, rendered Grafana verification, and external alert readiness when their operator dependencies are met. Preserve the isolated versus synthetic versus device-generated evidence distinctions. Update the acceptance report with verified results and blockers.

Use CLI-first diagnostics. No desktop automation, no credential disclosure, no service restarts, no topology or security changes, no lab stop, no commit or push without explicit approval.
~~~
