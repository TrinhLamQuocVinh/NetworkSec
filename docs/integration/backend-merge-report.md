# Backend integration review

## Execution plan and starting state

1. Fetch and compare both branches, inventory incompatible changes, and record baseline checks in separate worktrees.
2. Import backend changes by path, combine shared settings, and keep the existing dashboard and its regression suite.
3. Run static, API, browser and isolated synthetic pipeline checks. Review advisory findings and rollback compatibility.
4. Record the frontend contract and validation evidence, review the integration diff, and prepare local commits and a pull request description.

The initial checkout was clean on `grafana-only`, with no untracked files reported by Git, and there was no integration branch or secondary worktree. `git fetch origin --prune` succeeded. Local `main` and `grafana-only` each had zero commits ahead or behind their matching remote. The target is `55274650958efef75b65c147d8b85abc86cd21c6`, which is also the merge base. The source is `66ecc78acde202da6c3399a07222f9c23f7c0beb`. The source is four commits ahead. The fetch discovered two other feature/fix branches outside this integration.

## Phase A branch comparison

| Path or component | `main` | `grafana-only` | Risk | Resolution | Rationale |
| --- | --- | --- | --- | --- | --- |
| `app/templates`, `app/static`, `app/web/routes.py` | Jinja/HTMX dashboard, static assets and local mock workflow | Deletes the dashboard and its browser suite | High | Keep `main` files and dashboard tests | Same entry point, assets, URLs and rendering |
| `app/main.py`, `app/config.py`, `app/web/accounts.py`, `app/web/auth.py`, `app/web/body_limit.py` | SQLite-backed local dashboard plus revocable cookies and bearer sessions, auth throttling, CSRF and form/API limits | Headless FastAPI drops cookies, forms, UI config and SQLite state | High | Keep `main` application wiring; close interactive docs in production | Shared auth and storage state remain compatible |
| `app/web/api.py`, `app/web/backend.py` | `/api/v1` with cookie and bearer support, dashboard summary alias | Removes cookie CSRF dependencies and the alias; hardens CSV | High | Keep the route and CSRF contract, bring over CSV hardening | Preserve both clients and improve export safety |
| Dependencies and tools | HTML template, form, signed-session and browser pins | Removes four runtime pins and one dev pin | High | Keep `main` manifests and browser QA | Container renders the same frontend with unchanged pins |
| `app/processor`, `app/storage/loki.py`, related tests | Existing checkpoints, replay and recovery | Readiness retry, incomplete oversized record fix and permanent Loki rejection routing | High | Take source implementation and regressions | Avoid skipped spool bytes and a blocked queue |
| `compose.yaml`, `.env.example`, `Makefile` | One `dashboard` service shares the API port and `monitor-data` with legacy tooling | Renames service to `api`; drops its volume; adds safe libpq parameter handling, Grafana guard, image pinning and readiness changes | High | Keep `dashboard` and one Python server, retain `DASHBOARD_PORT`, accept the `API_PORT` fallback behavior for source operators, restore the monitor volume and bring in startup fixes | Avoid port collision and existing service/DNS or state regressions |
| `infra/loki`, `infra/grafana` | Loki `/tmp/loki`, provisioned Loki, three dashboards | Loki `/loki`, four dashboards and improved technical dashboard filters | High | Take pinned images and matched mount/config, retain volume names | Persist data and fix opening the dashboards with default filters |
| PostgreSQL migrations | `001`–`009` | Adds `010` for incident operations views | Medium | Keep original bytes/order and append `010` | No migration-number, checksum or schema collision |
| Telegram | Links to built-in dashboard; existing SQLite and PostgreSQL delivery | Adds incident Grafana links and source URL checks | Medium | Support Grafana links with the existing dashboard link as a fallback where it was already available | Maintain notification behavior and both operator surfaces |
| CI and tests | Pinned actions and restricted permissions; older Compose coverage; browser harness | Isolated Compose verification; stronger DB and ingestion tests; removes browser and dashboard coverage | High | Combine backend CI and tests with existing dashboard coverage | Check the full runtime without reducing coverage |
| Documentation and infrastructure | Git-managed GNS3 lab in `gns3/` and existing backend contracts | Adds 16 paths under `infrastructure/` and extra local VMware/netplan instructions | High | Keep original lab, bring over relevant operating guidance as documentation and reference source lab material at its revision | Lab files are a separate change set and can contain host-specific details |

The source delta covered 99 paths, with no renames. `main` is an ancestor, so Git would report a clean fast-forward even though it would delete the temporary UI and import the lab payload. No duplicate backend, service, or migration chain is needed. Selective integration from the verified target keeps both maintenance branches useful and avoids making the lab payload part of the integration branch's ancestry. Source commits stay traceable by SHA.

## Conflict resolutions

| Functional conflict | Integrated decision | Verification |
| --- | --- | --- |
| Shared HTTP port and service name | Serve the temporary HTML and v1 JSON from `dashboard` | Compose validation, browser and API tests |
| Cookie vs bearer model | Retain independent cookie and bearer lifecycles and cookie mutation CSRF requirements | Account/CSRF and browser tests |
| Legacy summary route | Retain both summary paths and reference `/reports/summary` for new clients | OpenAPI and PostgreSQL API contract checks |
| Loki volume location | Change mount and config together; use the existing named volume | Fresh startup, pipeline, rollback guidance |
| Dashboard deployment vs lab files | Add the Grafana dashboards and migration; keep the GNS3 topology and existing lab setup on their original branches | Path and migration comparison |
| Container advisories vs established pins | Retain Loki and PostgreSQL, select the Ubuntu variant of Grafana 13.3.4 and pin the patched Python 3.12 Bookworm image | Scan of the exact digests and disposable startup checks |
| HTMX style injection vs existing CSP | Disable unused inline indicator styles and declare an icon in the document head | The browser refresh path exercises HTMX under the existing CSP |

The integration adds migration `010_grafana_operations.sql`, the Grafana incident dashboard, the
deploy readiness script and the review documents. It modifies Compose, CI, the processor, Loki,
Grafana link generation, CSV protection, two document-head settings and their tests. There are
zero path deletions. The migration history, API contract, existing application dependencies,
template content and static assets are preserved.

See the [validation and execution log](validation-report.md), [frontend handoff](../frontend-integration.md), [deployment](../deployment.md), and [rollback](rollback-plan.md).

## Final Git review

The implementation is committed locally on `integration/backend-grafana` as `db32d6912f336a847850f22660f5686a7b893772`.
The documentation and decision record are in the follow-up commit. A final fetch confirmed that
both input refs still match the audited revisions. The original worktree and branch heads remain
clean. The integration branch has no unresolved entries and contains no generated evidence, populated
environment files, or lab topology changes. Publication and merge approval remain pending.
