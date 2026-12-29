# NetworkSec deployment and live acceptance

**PASS for the scoped live acceptance.** The approved lab deployment remains on `8d55e1d6c112b1bee97e325614d9a61c6257134c`. Cutover health and continuity passed on 29 December 2026 at 03:13:44 UTC. Dashboard and Processor run the versioned image `network-event-management:release-8d55e1d6c112`. Grafana kept its pinned image, and PostgreSQL, Loki and rsyslog retained their original container IDs and start times. All ten recorded migration checksums matched. The six services stayed healthy through the follow-up. [Operational checkpoint](../../handoff/NEXT_SESSION_CHECKPOINT.md)

## Verified results

| Check | Verified result |
| --- | --- |
| Cutover continuity | The processor resumed on the same spool inode and retained all 11,684 pre-cutover receipt IDs. The initial 338-envelope window accounted for 303 normalized events and 35 dead letters. |
| Lab connectivity | The original GNS3 lab and both computes were available. Same-LAN and cross-LAN ICMP checks passed. pfSense returned verified HTTPS 200 on the allowed path. |
| Genuine pfSense event | One controlled TCP deny normalized as medium `acl_deny` and matched once across the collector, processor, PostgreSQL, Loki and Grafana. The controlled ICMP deny was preserved in the dead-letter stream. The previous and approved parsers gave the same ICMP disposition. |
| Synthetic transport controls | Separately marked TCP and UDP synthetic RouterOS-format probes matched once in each store. Their intermediate OSPF observations were test data. |
| Genuine RouterOS transport markers | Each native `script,info` marker appeared once in raw output and as one processor envelope. Each was kept as `parse_unknown:unsupported_format`. Neither created a normalized receipt, catalog row or Loki event. |
| Genuine RouterOS audit events | One approved native logging-rule addition audit per router normalized as a low-severity `configuration_change`. Each exact ID appeared once in the processor, PostgreSQL, Loki and Grafana view and rendered in the authenticated Dashboard and Grafana. The two controlled medium internal alerts recorded zero notifications. |
| Post-cleanup continuity | The 369-envelope window accounted for 331 normalized IDs and 38 dead letters. No uncovered offsets, pending Loki receipts or duplicate Loki IDs were found. The final inventory matched the pre-test production inventory. |
| Previously completed checks | Ruff, mypy, 315 fast tests, six browser tests and 42 isolated integrations passed. The fast suite reported 72.04% combined coverage with branch measurement enabled. The two focused follow-up parser suites previously passed 83 tests. |

## RouterOS cleanup

Both device-generated removal records named the same router-local rule ID as the corresponding approved disabled-rule addition. The removals were observed from Router-1 at 03:53:00.691876 UTC and Router-2 at 03:53:07.977001 UTC. They remained unsupported cleanup audit records in the dead-letter stream. Sanitized native console readbacks supplied by the operator confirmed zero rules for both temporary prefixes and RouterOS `7.24.6 (long-term)` on both routers. Each default remote action forwards UDP in `default` format to `192.168.10.100:5514` on VRF `main`, with the expected source IP and four remote topic rules. The collector independently verified the headerless wire format. [Exact event identities, cleanup evidence and native read-only checks](2026-12-29-routeros-transport.md)

## Backup and rollback

The protected Ubuntu pre-deploy backup and owner-only NTFS copy were verified against the same 321-member manifest. Restore rehearsal reproduced 11,310 exact PostgreSQL event IDs and processor receipts at the saved checkpoint. Four SQLite databases passed integrity checks. Isolated Loki served the retained pfSense test record. The Windows copy is outside the guest image and shares the host drive letter with the VMware files.

| Item | SHA-256 |
| --- | --- |
| Protected Ubuntu backup manifest | `b92032ab3cfb9c4be368b6c1b00dacc3003904b3270d850cf3e94273b723f4a2` |
| Owner-only Windows backup archive | `6d7f53513b1f8ee5916a3e85eb2e05a508bc951412a1d31860c1868fce12ace0` |

The rollback target is `86a1b6274ae053066d0333766ba811a4792905ad` with the verified live overlays and original images. Run the protected wrapper with `--check` to verify its manifest and retained resources. An authorized `--apply` changes only Dashboard, Processor and Grafana on the existing volumes. The lab did not require rollback. The local final report identifies both exact protected backup locations. [Rollback reference](../../integration/rollback-plan.md)

## Local artifact index

The full lab report and UI captures live under the ignored workspace directory `artifacts/deployment-2026-12-29/`. The portable evidence in this repository records sanitized counts, event identities, timestamps, and techniques. Runtime exports, credentials, private backups, and screenshots stay in operator-controlled storage.

| Local artifact relative to that directory | Entries | Manifest SHA-256 |
| --- | --- | --- |
| `evidence/SHA256SUMS` | 21 | `a804e41348f65286ce2e29e22e53d49a05ac7104ae5f173d1a4f8c655ebe3773` |
| `routeros-followup/SHA256SUMS` | 24 | `f244a7979ca9cdccc75f008e486c97d9ec9137d79582d1b8be64e4ce33befd14` |
| `SHA256SUMS.screenshots` | 9 | `f3b59dee12fbb7590d28b3265d2028022ec7d969aac72cdf05a259badc788486` |

The full report is `FINAL_REPORT.md`. The five deployment dashboard captures are in `grafana/`. The four exact-ID Dashboard and Grafana captures are `routeros-followup/dashboard-fresh-audit-R1.png`, `routeros-followup/dashboard-fresh-audit-R2.png`, `routeros-followup/grafana-kpi-fresh-audit-R1.png`, and `routeros-followup/grafana-kpi-fresh-audit-R2.png`. [Vietnamese 12- and 28-minute scenarios](../../handoff/DEMO_A_Z_VI.md) · [Vietnamese Phase 8 demo](../../demo-phase8.md)

## Scope limitations

The scoped verdict covers the demonstrated deployment, transport, supported events, persistence, and authenticated reporting. Technical OSPF recovery, external notification delivery, pfSense ICMP normalization, and a current full pfSense export and restore remain separate. Historical DLQ replay remains paused. The previous Python scan reported zero known advisories across 41 pinned packages. Container scan metadata retains `CVE-2026-151128` and `CVE-2026-151129` findings. The retained PostgreSQL runtime reported `Module::Load 0.40` and `gosu 1.20` with Go 1.27.5, while the Dashboard runtime lacked `Module::Load`. A fresh full advisory scan was outside the deployment review. [Container assessment](../../integration/security-remediation-report.md)
