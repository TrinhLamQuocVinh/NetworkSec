# Backend integration validation

This report records the integration baseline. See the [release readiness report](release-readiness-report.md)
for the subsequent hardening, current release decision and restore results.

Windows PowerShell, Python 3.12, Docker Desktop Linux engine 29.9.3, Compose 5.7.0 and headless
Microsoft Edge. Validation used separate Git worktrees and disposable loopback-only Compose projects
with synthetic events and generated credentials. Reports use branch coverage.

## Execution log

| Check and command | Expected | Observed |
| --- | --- | --- |
| `git fetch origin --prune`, `git branch -avv`, `git merge-base origin/main origin/grafana-only`, `git diff --name-status origin/main origin/grafana-only` | Verify pinned refs and compare branch structures | PASS. Target is the source ancestor. See the [audit and resolution matrix](backend-merge-report.md). |
| Both refs with `python -m pytest -m "not e2e and not syslog_integration and not storage_integration and not processor_integration" --cov=app` | Establish fast baselines | PASS. `main` 293 passed, 25 skipped for unavailable test dependencies, 19 deselected, 71% coverage. `grafana-only` 292 passed, 39 deselected, 70% coverage. The source labels more storage cases with integration markers. |
| Full Docker deployments of the two unmodified baseline refs | Compare separate end-to-end runs | NOT RUN in this audit. The verified baselines are the fast suites, `main` browser checks and Compose model validation. Runtime checks target the integration candidate and its image comparison. |
| `python -m pytest -m e2e`, using Edge | Preserve legacy frontend behavior | PASS on the original `main` and integrated dashboard. Six cases each, with fixture and in-process operational storage scenarios. |
| `python -m pytest -m "not e2e and not syslog_integration"` | Run the repository's documented fast selection | PASS. 302 passed, 38 opt-in integration skips and seven deselections before the preserved DB-backed dashboard regression was restored to the collection. |
| `python -m ruff check app tests scripts`, `python -m ruff format --check app tests scripts`, `python -m mypy app`, `python -m compileall -q app tests scripts` | Clean lint, format, type and syntax checks | PASS. mypy checked 72 source files. |
| `python -m pip check` and `python -m pip install --dry-run -r requirements-dev.txt` | Resolve the preserved Python manifests | PASS. The workspace environment satisfies the pins. |
| `docker compose --env-file .env.example --file compose.yaml --profile '*' config --quiet` | Resolve the Compose model without exposing environment values | PASS on source, target and integration. |
| `python -m pytest -m "not e2e and not syslog_integration and not storage_integration and not processor_integration" --cov=app` | Run the fast suite and the CSV, checkpoint, Loki and startup regressions | PASS. 302 passed and 45 deselected, 72% coverage. |
| `python -m scripts.export_openapi` and OpenAPI contract test | Match the shipped schema to the public routes | PASS. The generated specification is unchanged. |
| `docker compose up -d --build --wait --wait-timeout 180` and `docker compose ps --all` | Build the production dashboard and processor, start six services and retain all named volumes | PASS on the final image pair in isolated project `networksec-integration-b67dfa`. All published ports were loopback. |
| `docker build --file docker/Dockerfile.dev --tag network-event-management:integration-development .` | Build the development image with Python 3.12.16 | PASS. Linux amd64 image built with application UID/GID 10001. |
| `python -m scripts.verify_deployment --api-port 18175 --loki-port 13175 --grafana-port 13075` | Require HTTP 200 from dashboard process, Loki readiness and Grafana health | PASS. All three endpoints answered. |
| `docker compose --env-file .env.example -p networksec-integration-empty-secret run --no-deps --rm grafana` | Fail closed if the Grafana admin password is empty | PASS. The container reported the missing password and exited 64. |
| `docker compose exec -T rsyslog rsyslogd -N1 -f /tmp/rsyslog.conf` and `docker compose exec -T processor python -m app.processor.healthcheck` | Verify collector configuration and processor heartbeat | PASS. |
| `python -m pytest -m "syslog_integration or storage_integration or processor_integration" tests/integration --cov=app` | Exercise synthetic TCP/UDP collection, Loki and PostgreSQL persistence, RBAC, migrations, incident linking, DLQ, replay and processor restart | PASS on the final image pair. 39 passed. Oversized partial record/restart regression also passed in the fast suite. |
| `python -m pytest tests/integration/test_postgres_ospf_lifecycle.py::test_authenticated_operational_routes_use_postgres_for_filters_csv_and_lifecycle` | Check the preserved HTML workflow with real PostgreSQL, cookie auth, CSRF and CSV | PASS on the final image pair. One additional test passed after the integration selection. |
| PostgreSQL migration inventory and restricted Grafana role checks | Apply migrations 001–010 and expose seven approved views with read-only access | PASS. The reader could select incident views. Table/account access, view inserts and schema creation permissions were absent. |
| Grafana dashboard provisioning and datasource HTTP health checks | Load four dashboards and pass Loki and PostgreSQL datasource checks | PASS on the final image pair, including the PostgreSQL datasource configured with the dedicated synthetic role. |
| Live desktop browser against the production Compose service | Render a synthetic Syslog incident with DB-backed sessions and validate the existing security headers | PASS on the final image pair. The initial attempt found a favicon 404 and HTMX inline style rejection. The patch declares an icon and disables HTMX's unused style injection. The CSP still restricts styles to same-origin files. |
| Edge browser, Grafana login and HTTP `/api/ds/query` | Execute all provisioned panels and exercise selected filters | PASS. All 21 default panel queries returned HTTP 200 with no per-query errors. All three Network Event Operations queries also returned 200 with selected severity, type and device filters. Grafana emitted five page-history 404s. No other console errors or uncaught exceptions were observed. |
| `pip-audit --no-deps` against both requirements manifests and redacted Gitleaks scan of the staged code diff | Check for published Python package findings and recognizable secrets | PASS within scanner scope. No Python advisories or staged-code secret matches. See image findings below. |
| Disposable project `docker compose stop --timeout 10` | Stop services while retaining storage | PASS. Six final services stopped with exit 0. |
| Hosted CI for this revision | Verify workflow on GitHub-hosted Ubuntu | NOT RUN. The integration branch is local. |
| `git diff --check`, conflict marker scan and `git ls-files -u` | Verify the final patch and index | PASS. No unresolved entries, conflict markers or whitespace errors. |
| Real GNS3/RouterOS/IOSvL2/pfSense pipeline, live Telegram, production backup restore and sustained resource benchmark | Verify approved lab routes, live reporting and recovery under load | NOT RUN. The validation used synthetic collector inputs, fake notification gateways and a local test stack. |

Coverage aggregation combines the disjoint fast, browser and Docker pytest selections and the
preserved database-backed dashboard regression. The final result was 86% with 348 passing cases
(302 fast + 40 Docker and database + 6 browser). The older reference was 331 tests and 85% on a
headless variant with a different code and test inventory.
The Starlette TestClient `httpx` deprecation warning also appeared on both baseline refs.

## Security review

| Severity | Evidence | Mitigation and release impact |
| --- | --- | --- |
| Critical, mitigated | Grafana 13.3.4 Alpine digest `c6919b5b2ffb` matched zlib CVE-2026-4738. Grafana 13.4.1 Alpine also reported one critical match. The same-version Ubuntu variant (manifest `309bc6500312`, Linux amd64 image `442b2028d50f`) reported zero. | Use the verified Ubuntu variant by digest and retain loopback access. The health probe uses the `curl` installed by that image. |
| Critical | PostgreSQL 17.12 Bookworm digest `837bed187828` matched six unique critical advisories across Go stdlib and Perl. The 17.12 Trixie comparison reported eight package matches. | Keep the database bound to the management loopback interface. Validate runtime applicability or move to a tested patched digest before rollout. |
| Critical | Python 3.12.12 Bookworm matched ten critical package advisories. Official Python 3.12.16 Bookworm image digest `632b142d1919` removes eight distinct findings while keeping the Python minor and Debian suite. The new image has two distinct unresolved Perl advisories, duplicated across Perl package entries. | Pin both Dockerfiles to the newer reviewed digest and preserve Python application dependencies. Review the remaining Perl applicability and patched image availability before rollout. |
| Scan scope | Loki 3.7.11 and the pinned rsyslog image returned zero critical findings in this scan. The old source report had a critical match on rsyslog. | Record current scan results by digest. Critical-only image scans are narrower than a comprehensive supply-chain audit. |
| Medium | PostgreSQL application runtime and migrations share the database role, and Loki has no app-level RBAC for direct access. | Keep internal services behind local or infrastructure access controls. The Grafana role was tested with seven read-only views. |
| Operational | Raw spool growth, Loki retention and crash timing between remote acknowledgement and receipt are pre-existing limitations. | Track disk and preserve checkpoint/spool consistency. See the [rollback plan](rollback-plan.md) and the [processor runbook](../processor.md). |

Source review checked explicit CORS origins, trusted hosts, cookie CSRF, bearer auth, role checks,
parameterized operational SQL, distinct migration checksums, bounded request bodies, redacted
validation errors, loopback binds and container capability restrictions. Grafana admin password and
database, session and Telegram secrets stay out of the committed configuration. [Grafana datasource
permission guidance](https://grafana.com/docs/grafana/latest/datasources/postgres/configure/).

Gitleaks scanned 33 commits reachable from the two input refs. It flagged a historical multiline
match spanning an empty password assignment and the following Wazuh TLS flag. Neither setting is
in the current templates. The staged integration source diff had no findings.

One interim cold start on the Alpine Grafana variant timed out during SQLite migrations while image
builds and scans were running. The final Ubuntu variant reached healthy in the full isolated startup
test. The final post-validation sample was approximately 60 MiB for dashboard, 314 MiB for Grafana,
99 MiB for Loki, 81 MiB for PostgreSQL, 44 MiB for processor and 3 MiB for rsyslog. All were
below their declared limits at the time of `docker stats --no-stream`.

## Release decision

**NOT READY.** The local integration is validated against its synthetic acceptance cases. The
remaining critical image findings need a patch or a reviewed applicability decision before
merging into `main`. Real-device GNS3 acceptance and restore rehearsal remain pending.
