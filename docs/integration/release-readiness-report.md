# NetworkSec release readiness

## Decision

**NOT READY.** Hosted CI is pending on the local candidate. Live GNS3 and Telegram end-to-end
acceptance remains blocked by the absence of a confirmed running lab and the outstanding operator
approval for device events and notification delivery. Keep the merge gate closed until those
required checks are completed.

## Baseline and protected scope

Work started on `integration/backend-grafana` at `e771055e24b37a021961eb6e98914cdf83f51a42`.
The refreshed target `main` was `55274650958efef75b65c147d8b85abc86cd21c6`, and
`grafana-only` was `66ecc78acde202da6c3399a07222f9c23f7c0beb`. The local hardening commit is
`35c19cc470c01b70318b6a099fdfb32d9d343cad`. The change keeps the existing HTML dashboard, static
assets, API schema, authentication, RBAC, CSRF and migration files. The changes are local.

## Regression and acceptance

| Gate | Baseline | Result |
| --- | --- | --- |
| Existing tests and branch coverage | 348 and 86% | PASS. 302 fast, 40 isolated Docker/database and six dashboard browser tests passed. Combined branch coverage was 86%. |
| Fresh Compose deployment | Six healthy services | PASS. Dashboard, processor, PostgreSQL, Loki, Grafana and rsyslog were healthy on distinct loopback ports. |
| Backup, restore and rollback | Not rehearsed | PASS. A fresh isolated project restored the PostgreSQL archive and six companion volumes. Schema, collation, incident history, audit rows and Grafana access matched the snapshot. The processor replayed the restored spool without duplicate catalog or incident records. The same-major PostgreSQL image rollback, re-upgrade and processor restart retained records and checkpoint. |
| Grafana datasource and panel queries | 21 panel queries and three filter queries | PASS. Hitting the two datasources and browser dashboards produced HTTP 200 for all 21 panel queries and all three selected-filter queries. |
| Grafana page-history console messages | Five HTTP 404 responses | ASSESSED. Five recurred and an authenticated repeat request returned `kind=Status` and `reason=NotFound`. Grafana's page-history service uses this per-user resource, and its client treats 404 as an absent value. There were no other console errors or uncaught exceptions. This lookup is separate from datasource results. |
| PostgreSQL and Python CVE assessment | Six distinct PostgreSQL and two distinct Python findings | REMEDIATED OR ASSESSED. The tested PostgreSQL image runs patched Go and Module::Load. The Python runtime has no affected Module::Load file. The original package-level findings and residual scanner output are kept in the security report. |
| GNS3 read-only inventory | Saved topology | PASS for inventory. Verified the saved dual-router path and reviewed the shipped empty mapping configuration. |
| Real-device Syslog, OSPF and Telegram | Unverified | BLOCKED. The controlled synthetic tests and fake notification gateways are separate evidence. |
| Hosted CI | Release candidate is local | NOT RUN. `actionlint` passed on `.github/workflows/quality.yml`; its principal Python, browser and Compose checks passed locally. |

The Grafana findings were checked against the upstream [page-history service](https://github.com/grafana/grafana/blob/v13.3.4/public/app/core/services/pageHistory/pageHistorySrv.ts)
and [user-storage client](https://github.com/grafana/grafana/blob/v13.3.4/packages/grafana-runtime/src/utils/userStorage.tsx).

## Reproduce the local checks

```bash
python -m ruff check app tests scripts
python -m ruff format --check app tests scripts
python -m mypy app
python -m compileall -q app tests scripts
actionlint .github/workflows/quality.yml
docker compose --env-file .env.example --file compose.yaml --profile '*' config --quiet
python -m pytest -m "not e2e and not syslog_integration and not storage_integration and not processor_integration" --cov=app
python -m pytest -m e2e --cov=app
python -m pytest -m "syslog_integration or storage_integration or processor_integration" tests/integration --cov=app
```

Use isolated Compose services and configure the opt-in test variables as specified in
`docs/testing.md`. Use a separate `COVERAGE_FILE` for each selection, then run
`python -m coverage combine` on those three files and `python -m coverage report`.
Hosted CI installs Playwright Chromium. The local rerun used Microsoft Edge.

## Release checklist

- [x] Verified starting commit, refreshed source and target refs, and preserved pre-existing work.
- [x] Built PostgreSQL and the production and development Python images.
- [x] Verified the PostgreSQL backports, rescanned and retained the unfiltered critical findings.
- [x] Ran all existing Python, browser, and synthetic Compose tests and checked branch coverage.
- [x] Rehearsed archive restore, verified incident and audit data, and exercised rollback in a separate project.
- [x] Inspected saved GNS3 metadata and characterized the actual mapping gap.
- [ ] Run the approved live lab Syslog and OSPF acceptance and verify PostgreSQL, Loki and Grafana evidence.
- [ ] Obtain explicit approval and verify notifications in a designated Telegram test chat.
- [ ] Run hosted CI after publication is approved, then re-fetch the target and recheck the merge gate.

See the [security assessment](security-remediation-report.md), [restore rehearsal](restore-rehearsal-report.md),
[live acceptance checklist](gns3-acceptance-report.md) and [rollback plan](rollback-plan.md).
