# December 28 live acceptance integration

The main-based candidate has completed source review. Merge approval is pending the service-backed
CI checks, a current advisory scan and a fresh `origin/main` check. The
[December 28 live acceptance](../evidence/gns3-validation/2026-12-28-live-acceptance.md#account-transfer-checkpoint)
belongs to the separate Ubuntu deployment. The candidate is an uncommitted working tree and still
needs full PostgreSQL, Docker and live acceptance.

## Revisions and recovery

| Item | Verified value |
| --- | --- |
| `origin/main` | `86a1b6274ae053066d0333766ba811a4792905ad` |
| `origin/grafana-only` | `66ecc78acde202da6c3399a07222f9c23f7c0beb` |
| Verification | Operator's native Windows atomic fetch succeeded. The local remote-tracking refs matched both operator-verified SHAs. |
| Candidate | `integration/live-e2e-to-main` in `C:/Users/ADMIN/Desktop/NetworkSec-live-e2e-to-main`, created from the verified main revision. |
| Source recovery | `%LOCALAPPDATA%/NetworkSecBackups/live-e2e-source-20261228T105413Z-83227ea5`. The protected, local bundle reconstructs the 21 modified tracked files and seven untracked files. |
| Bundle integrity | All 55 manifest entries and 28 source byte snapshots were revalidated before integration. The tracked patch was previously applied to a disposable reconstruction, and both normalized Git blobs and exact Windows snapshots were checked. Manifest SHA-256 is `85cad46458a899425f21cca7c5525ad14b8c25e3f7cefb85aa7a17d9cc69efd1`. |

## Candidate changes

| Area | Port and conflict resolution |
| --- | --- |
| Parser and processor | `app/config.py`, `app/parsers/{dispatcher,firewall,mikrotik}.py` and `app/processor/{__main__,state,worker}.py` carry the RouterOS logging-rule add parser, hostname-less pfSense IPv4 BSD parsing for allowlisted collector peers, distinct collector and traffic attribution, and durable Loki receipt checking for completed events. The processor keeps the existing event schema, parsing defaults, spool, checkpoint and dead-letter handling. |
| Environment and Grafana | `.env.example` was reconciled by adding the three settings to main's existing example. `compose.yaml` keeps the main service definitions and adds the processor-only image selection, the collector allowlist and optional `networksec-kpi-postgres` provisioning. The new datasource uses the dedicated reporting role. Loki remains the default. The existing example datasource, all four dashboards and all PostgreSQL migrations and reporting views match main. |
| Regression coverage | `tests/test_multi_vendor_parsers.py`, `tests/test_processor.py`, `tests/test_processor_infrastructure.py`, `tests/test_grafana_link.py` and `tests/integration/test_backend_operations.py` add the source regressions alongside main's existing tests. The source patch's code and test hunks matched their context on main. The two sanitized device-format fixtures are under `fixtures/logs/`, with exact allowlist entries in `.gitignore`. |
| Infrastructure | `infrastructure/` contains the N4.2 GNS3 reference, staging and startup scripts, RouterOS, pfSense, Ubuntu, VMware and VPCS configuration. The Phase 7 topology and its docs under `gns3/` match main. The pfSense XML is a selected-section snapshot. VM disks, backups, captures and original device payloads stay in their controlled stores. |
| Documentation | README, deployment and Grafana guidance preserve main's operational and API workflow. The evidence index, acceptance report, handoff and demo runbook identify the live Ubuntu deployment separately from the candidate. Infrastructure documentation links use the corresponding main deployment and rollback sections. |
| Frontend and API | `app/static/`, `app/templates/`, `app/web/`, `app/main.py`, schemas, `docs/openapi.json`, dependency manifests, Dockerfiles and the correlation configuration match main. The API contract test regenerated the route-derived specification in memory and checked the protected operations. The checkout serves the frontend as Jinja templates and checked-in static assets. It has no separate JavaScript build or type-check project. |

## Validation

| Check | Result |
| --- | --- |
| Ruff lint and format | Passed for `app`, `tests` and `scripts`. |
| mypy | Passed for 72 application files. |
| Fast suite | 315 passed, 48 deselected, 72% application coverage. The existing Starlette TestClient deprecation warning remains. |
| Frontend browser E2E | Six passed in isolated Edge sessions against the repository test application, including authentication/CSRF, dashboard behavior and the operational browser workflow. |
| Focused contract checks | 15 passed for API/OpenAPI, Grafana links and Phase 7 topology. They are also covered by the fast selection. |
| Isolated Loki | Four repository storage tests passed on native Loki 3.7.0. An additional fixture-backed worker smoke used real Loki and SQLite state. It wrote both device formats, rejected an unallowlisted pfSense peer, kept two exact receipts and made zero extra Loki pushes after restart and retransmission. This smoke did not require PostgreSQL. |
| Compose and Grafana wrapper | Compose accepted the default and configured variants. The processor image override stayed scoped, and the notification profile stayed inactive. The rendered startup wrapper passed missing-admin, default Loki and optional KPI branches using a stub Grafana startup. |
| GNS3 | Both topology snapshots passed static shape and port validation. PowerShell parsed both scripts. The offline staging generator created a new project ID, preserved ten node IDs and ten links, copied all three VPCS startup files byte-for-byte and left autostart off. No controller or device was invoked. |
| Secret scan | Gitleaks scanned the changed candidate files with redaction and found no matches. The recovery bundle audit found no high-confidence secrets. The checks cover the candidate and protected recovery scope. |
| Remaining service tests | The integration harness collected 42 cases. Four ran against disposable Loki. The remaining 38 require a working disposable PostgreSQL or Docker stack. The Windows Docker engine pipes were unavailable, WSL access was denied, and the cached native PostgreSQL executables lacked required DLLs. The cached Grafana distribution lacked `conf/defaults.ini`, leaving real Grafana provisioning and reporting-reader SQL unverified in this run. |
| Dependencies | All 41 applicable requirement entries matched the validation environment, and `pip check` passed. `pip-audit` could not connect to PyPI over HTTPS in the managed runner. Dependency pins and service image digests match verified main. Run current dependency and image scans in network-enabled CI before release. |

Browser evidence, test logs and disposable data are in the ignored `artifacts/live-e2e-validation/`
directory of the candidate checkout. Disposable services used loopback and fresh local storage.

## Final validation checkpoint

All 43 candidate paths matched the prior Gitleaks snapshot at the start of this review. The review
covered the parser's collector-side attribution gate, the processor's pending and completed receipt
checks, datasource credential expansion and role scope, the fixtures and regression assertions, the
two topology locations, and the dated evidence and maintenance instructions. The frontend, API and
OpenAPI, dashboard definitions, reporting views, image and dependency pins, CI workflows and Phase 7
paths match verified main. Candidate changes in this pass are limited to this report and the handoff.

| Same fast-test selection, Python 3.12 and app branch coverage | Outcome |
| --- | --- |
| Verified main `86a1b62`, exported to a disposable directory | 302 passed, 46 deselected, 71.92% |
| Integration candidate, existing coverage data | 315 passed, 48 deselected, 72.04% |
| Candidate change | +0.12 percentage points |

The measurement excludes browser E2E and the three service integration markers, and uses the same
`app` source scope and coverage configuration for both revisions. The baseline log is under
`artifacts/live-e2e-validation/main-coverage-8ee96aca/`.

The service suite still has four previous passes and **38 outstanding cases**. The final disposable
runner rendered and verified a unique project, project-scoped volumes and networks, and private
loopback ports. Its runtime attempt stopped before container startup because neither local Windows
Docker engine pipe existed. PostgreSQL and Grafana retain the native-runtime limitations above.
The fresh PyPI endpoint probe returned Windows socket error 10013. The GitHub `ls-remote` probe
could not connect to port 443. The last operator-verified `origin/main` remains `86a1b62`; a newer
server tip could not be confirmed in this pass.

### Ubuntu validation checkpoint

The approved Ubuntu alternative has a verified transfer archive under
`artifacts/live-e2e-validation/ubuntu-transfer-20261228T113657Z-df27f41e/networksec-validation.tar.gz`.
It contains the pinned candidate tree and its SHA-256 inventory, with 269 candidate files including
all 43 reviewed changes at packaging time. The archive SHA-256 is
`8c3072cd5627060d413faa2ea13bb3af46f3c26e7388cc76a5d1de75ec5439b9`.
The protected recovery bundle, local Git metadata, ignored scratch data, and runtime credentials are
outside the archive. The Ubuntu Compose model passed its render-only isolation check on Windows.

The managed runner could see the existing Ubuntu socket and all six forwards. Both the OpenSSH
control and proxy commands exited 255 after `master hello exchange failed` and
`192.168.3.133 port 22: Permission denied`. The transfer helper stopped at its initial read-only
identity check. The archive remains local and the 38 tests and advisory scan are pending.
The runner also could not reach GitHub on port 443 to refresh `origin/main`.

After an operator confirms a native SSH master, run the following in native Windows PowerShell.
Use `--socket audit` when the original master works, or `--socket final-validation` for the separate
validation master.

```powershell
Set-Location -LiteralPath 'C:\Users\ADMIN\Desktop\NetworkSec-live-e2e-to-main'
python 'artifacts/live-e2e-validation/ubuntu-transfer-20261228T113657Z-df27f41e/send-to-ubuntu.py' --socket final-validation --run
```

The helper verifies the native SSH account and the archive checksum before unpacking into
`~/.local/state/networksec-validation/final-*`. The Ubuntu runner requires CPU, memory and
disk headroom. It uses fresh project-scoped image tags, volumes and networks, and new loopback
ports. It checks the original six services using Docker status metadata before startup, after
startup and after stopping only the disposable project. It runs the remaining 38 cases using
the four previous Loki passes as evidence, then attempts the advisory scan in a separate
virtual environment. Record the current GitHub main SHA and the results before asking for commit
approval.

### Resume the disposable tests from native Windows PowerShell

Start the installed Docker Desktop app on the Windows test host and wait for the local Linux engine.
The commands below explicitly target its local pipe.

```powershell
$desktop = Join-Path $env:LOCALAPPDATA 'Programs\DockerDesktop\Docker Desktop.exe'
$docker = Join-Path $env:LOCALAPPDATA 'Programs\DockerDesktop\resources\bin\docker.exe'
$pipe = 'npipe:////./pipe/dockerDesktopLinuxEngine'
Start-Process -FilePath $desktop -WindowStyle Hidden
$deadline = [DateTime]::UtcNow.AddMinutes(2)
do {
    $engine = & $docker --host $pipe version --format '{{.Server.Os}}' 2>$null
    if ($LASTEXITCODE -eq 0 -and $engine -eq 'linux') { break }
    Start-Sleep -Seconds 2
} while ([DateTime]::UtcNow -lt $deadline)
if ($engine -ne 'linux') { throw 'The local Docker Desktop Linux engine is unavailable.' }

Set-Location -LiteralPath 'C:\Users\ADMIN\Desktop\NetworkSec-live-e2e-to-main'
$python = 'C:\Users\ADMIN\Desktop\NetworkSec\.venv\Scripts\python.exe'
& $python 'artifacts/live-e2e-validation/run-disposable-validation.py'
if ($LASTEXITCODE -ne 0) { throw 'Disposable service validation failed.' }

git ls-remote --exit-code --refs origin refs/heads/main
if ($LASTEXITCODE -ne 0) { throw 'Could not verify the current GitHub main tip.' }
& $python -m pip_audit --no-deps --disable-pip -r requirements.txt -r requirements-dev.txt
```

The runner in the ignored validation directory uses fresh synthetic credentials, image tags and
project-named storage. It checks the real Grafana datasource and reader grants, runs the existing
service integration suite, and stops only its own stack. The full runtime path requires an available
engine with access to the pinned images and build dependencies. If the remote tip differs from
`86a1b62`, review the newer changes and refresh the candidate against that base before merge approval.

### PR draft

**Title** — Integrate December 28 Syslog acceptance fixes into main

Port RouterOS logging-rule audits, verified-source pfSense BSD logs, and durable Loki replay deduplication.
Add optional PostgreSQL KPI provisioning and the separate N4.2 infrastructure and acceptance evidence.
Preserve the current frontend, API contract, Grafana dashboards, reporting views and Phase 7 lab.

**Tests** — 315 fast, six browser and four native Loki cases passed. Same-scope coverage increased
from 71.92% to 72.04%. Source review, Compose isolation preflight and the Gitleaks check passed.
Record the full service suite and dependency advisory results before requesting approval.

**Rollback** — If the PR causes a regression after merge, revert its squash commit through the normal
review process. If a later authorized rollout fails, restore the affected service's verified
pre-rollout image and configuration against the existing volumes. Confirm health and state continuity.
Leave historical DLQ replay paused.

## Approval, merge and supported rollout

1. Run the outstanding service-backed tests using the [disposable test harness](../testing.md#docker-integration),
   a unique Compose project, local test credentials, private loopback ports and fresh project volumes.
   Exercise the PostgreSQL role against all seven reporting views, verify that the role cannot read the
   base tables, check the datasource UID in the pinned Grafana runtime, and run the Compose UDP/TCP,
   restart and processor pipeline cases. Run the advisory checks in the same release gate.
2. After approval to publish, review the candidate against the then-current `origin/main`. If the
   frontend teammate has advanced main, recheck affected context and rerun the contract and browser
   gates. Use a reviewed pull request and squash the scoped changes after CI is green.
3. Request a separate rollout approval. Record the actual deployed digests and Compose revision.
   Verify protected backups of PostgreSQL, Grafana, processor SQLite and spool prefixes. Preserve the
   active deployment project and named volumes. Confirm `networksec_kpi` has the intended view grants
   and that the collector allowlist matches the observed lab peer before introducing the candidate.
4. If approved, pin the reviewed processor image via `NETWORKSEC_PROCESSOR_IMAGE` and recreate only
   the processor. Check heartbeat, checkpoint progress, retained dead letters and exact receipt and
   storage counts for a fresh approved or naturally occurring device event. Apply Grafana provisioning
   as a separate Grafana-only operation and verify Loki, KPI and Incident Operations in an authenticated
   session. Preserve the dashboard and other services during these scoped cutovers.
5. If a gate fails, restore that service's verified pre-rollout configuration and image on its current
   volumes. Confirm health and processor state continuity. Treat any database or spool restore as a
   separately approved recovery. The historical rollout wrappers in the handoff apply to their
   recorded releases. Select the rollback target using the actual pre-rollout inventory.

Historical DLQ replay stays paused. Live RouterOS cleanup, pfSense full backup verification and
technical recovery remain separate operator checks.
[Canonical handoff](../handoff/CODEX_HANDOFF.md#main-integration-checkpoint-2026-12-28)
