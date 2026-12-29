# RouterOS post-deployment Syslog follow-up

**PASS for fresh RouterOS transport and supported-event normalization.** The running revision was `8d55e1d6c112b1bee97e325614d9a61c6257134c` on 29 December 2026. The operator signed in locally and emitted one `:log info` marker per router. Each wire line was exactly `script,info` followed by its marker, without an embedded timestamp, hostname, or priority prefix. The collector envelope supplied the peer IP and receive time. The previous live inventory recorded the RouterOS UDP forwarding action. [RouterOS logging documentation](https://manual.mikrotik.com/docs/diagnostics-monitoring-and-troubleshooting/log/) · [Prior live inventory](2026-12-28-live-acceptance.md#routeros-forwarding-as-observed)

| Device | Marker | Collector receipt UTC | Raw / envelope / dead letter | Envelope byte range |
| --- | --- | --- | --- | --- |
| Router-1, `192.168.10.1` | `N42-POST-8D55-R1-0313Z` | 03:29:40.092656 | 1 / 1 / 1 | `[6278785, 6279025)` |
| Router-2, `192.168.20.1` | `N42-POST-8D55-R2-0313Z` | 03:29:49.216037 | 1 / 1 / 1 | `[6281895, 6282135)` |

The processor recorded `parse_unknown:unsupported_format` for both markers and preserved both exact envelopes. Each had zero normalized receipts, zero catalog matches, and zero Loki matches from 03:28 to 03:31 UTC. One headerless local account-activity record per router had the same unsupported disposition. Peer IP and collector source-host agreed for all four. These raw inputs produced no normalized rows for Dashboard or Grafana.

The checkpoint advanced from 6,231,972 to 6,297,374 on inode 704665 and reached the spool end. All 152 envelopes were accounted for. The 134 normalized pfSense events matched once in PostgreSQL, Loki, and the Grafana KPI view. Eighteen envelopes were classified as dead letters, including the four RouterOS records and 14 unsupported pfSense IPv6 records. The window had zero uncovered offsets, pending Loki receipts, or duplicate Loki event IDs. The processor heartbeat passed and all six production containers retained their IDs and start times.

## Supported formats and safe observation

| Format | Current parser behavior |
| --- | --- |
| Headerless `system,info` audit for a genuine console `/system logging add` | Produces low-severity `configuration_change` with collector source context. Generating it on demand requires a logging-rule change outside this check. |
| Dated RouterOS console login failure | Requires `mmm/dd/yyyy HH:MM:SS`, the expected failure grammar, a valid source IP, and a `via` method. The default wire format omits that console header. |
| RouterOS OSPFv2 adjacency transition | Requires the supported adjacency grammar and a dated console, timestamped BSD, or timestamped ISO header. Observe genuine transitions passively while preserving routing. |
| Headerless `script,info` marker or console account activity | Transport evidence with an unsupported disposition. |

On each authenticated RouterOS console, use the read-only commands below. Stop the follow view with Ctrl+C. [RouterOS log command reference](https://manual.mikrotik.com/docs/cli-reference/log/)

```routeros
/system/logging/action/print detail where name="remote"
/log/print where message="N42-POST-8D55-R1-0313Z"
/log/print follow-only where topics~"ospf"
```

Use `N42-POST-8D55-R2-0313Z` on Router-2. A timestamp shown locally can be absent on the wire. Fresh normalization requires a genuine supported wire record with one receipt, one catalog row, one Loki result, and one Grafana reporting row. The later approved audit exercise below verified this gate on both routers.

A read-only in-memory check used the exact retained envelopes for both historical RouterOS audits (`3aa55f19…`, `c56b97dd…`), the controlled pfSense deny (`91a2a284…`), and the synthetic TCP/UDP controls (`8c661c53…`, `596d72dd…`). All five reproduced their recorded IDs. Each already had one processor receipt, PostgreSQL row, Loki row, and Grafana KPI row with matching device identity and severity. No records were sent to ingestion. The focused parser suites passed 83 tests. [Vietnamese demo](../../handoff/DEMO_A_Z_VI.md)

## Approved fresh RouterOS audit acceptance

After explicit approval, the operator added one disabled `action=memory`, `topics=info` logging rule on each router through its native GNS3 console. Both entries used unique prefixes and the existing forwarding action. The raw audit structure on each device was a genuine `system,info log rule added by console:<actor> (*9 = /system logging add …)` record. It carried no embedded timestamp. Collector receive time and peer IP became the event time and device identity. Both events were schema 1.0, vendor MikroTik, product RouterOS, low-severity `configuration_change`, category `configuration`, outcome `success`, action `configured`. The separate origin IP was null.

| Router | Unique prefix | Collector receipt UTC | Normalized ID |
| --- | --- | --- | --- |
| Router-1 `192.168.10.1` | `N42-AUD-R1-8D55-20261229-FRESH01` | 03:50:25.302964 | `5c5df509f01b656276d839dbf5e11335cdbebae8761ce1c1b0c4f024eb02dded` |
| Router-2 `192.168.20.1` | `N42-AUD-R2-8D55-20261229-FRESH01` | 03:50:31.365345 | `a550022558d0aaa533e57baa73857036669ef54d14e9e0f5b1be6142b87ee94a` |

Each ID had one raw record, one processor envelope and receipt, one PostgreSQL catalog row, one exact Loki record, and one Grafana KPI row. The authenticated Dashboard catalog and exact-ID evidence page showed each event. The authenticated Grafana Loki datasource returned one exact result per ID, and the filtered KPI panel showed one event per router. The live `configuration-change` rule produced one controlled medium internal alert per test event, with zero notifications at verification.

The removal audit from Router-1 at 03:53:00.691876 UTC and Router-2 at 03:53:07.977001 UTC named the same router-local internal rule ID `9` as its respective addition. These native removal notices were preserved in the unsupported-format dead-letter stream. The verified post-cleanup span on inode 704665 advanced from 6,524,059 to 6,684,548 bytes. It accounted for 369 envelopes, with 331 normalized IDs matched exactly once in PostgreSQL, Loki and Grafana and 38 classified dead letters. It had zero uncovered offsets or pending Loki receipts. All six running containers kept their IDs, images, start times, and volume mappings. The approved release and verified backups remain in place.

Use the [Vietnamese demonstration](../../handoff/DEMO_A_Z_VI.md) to show these observed results. Repeat a disabled-rule exercise only in a separately approved window, with an observer ready, unique prefixes, and exact cleanup. Ordinary login and logout still lack a supported normalized shape on the existing default wire path.

## Native cleanup recheck

The operator supplied the following sanitized output from manually running read-only commands in the authenticated GNS3 consoles. Codex did not run the console commands. Both routers report `7.24.6 (long-term)`. Their default `remote` actions match the lab configuration, forwarding UDP to `192.168.10.100:5514` in `default` format on VRF `main` with the expected source address per router. Each lists the four remote rules `info`, `warning`, `error`, and `critical`, with empty prefixes and regex filters. Each temporary audit prefix returned `0` on its router. Together with the earlier exact-ID removal audits, these readbacks close cleanup verification for both approved test rules.

### Router-1 operator readback

```text
:put [/system/resource/get version]
7.24.6 (long-term)

/system/logging/action/print detail where name="remote"
Flags: * - DEFAULT
0 * name="remote" target=remote remote=192.168.10.100 remote-port=5514 src-address=192.168.10.1 remote-log-format=default remote-protocol=udp vrf=main

/system/logging/print detail where action="remote"
0 topics=info prefix="" regex="" action=remote
1 topics=warning prefix="" regex="" action=remote
2 topics=error prefix="" regex="" action=remote
3 topics=critical prefix="" regex="" action=remote

/system/logging/print count-only where prefix="N42-AUD-R1-8D55-20261229-FRESH01"
0
```

### Router-2 operator readback

```text
:put [/system/resource/get version]
7.24.6 (long-term)

/system/logging/action/print detail where name="remote"
Flags: * - DEFAULT
0 * name="remote" target=remote remote=192.168.10.100 remote-port=5514 src-address=192.168.20.1 remote-log-format=default remote-protocol=udp vrf=main

/system/logging/print detail where action="remote"
0 topics=info prefix="" regex="" action=remote
1 topics=warning prefix="" regex="" action=remote
2 topics=error prefix="" regex="" action=remote
3 topics=critical prefix="" regex="" action=remote

/system/logging/print count-only where prefix="N42-AUD-R2-8D55-20261229-FRESH01"
0
```

[Scoped deployment acceptance and artifact index](2026-12-29-deployment-acceptance.md)
