# Deployment and restore rehearsal

The rehearsal uses a newly generated Compose project for the source and a second project with
distinct loopback ports and named volumes for the destination. The default GNS3 installation,
operational Docker volumes and active datasource credentials are outside the rehearsal. Test
credentials stay in the process environment. The collector receives synthetic event fixtures and
the live Telegram profile is disabled.

## Recovery evidence

The final rehearsal uses source project `networksec-release-e74cac` and destination
`networksec-release-e74cac-restored`. The database archive was 86,858 bytes with SHA-256
`6e4442a6558d7f0c71f8d5c8ed1b866753f76b5dacd67c0753f30eea8035f424`. The isolated
database restore matched sorted fingerprints for 13 tables and the source database collation.
This included ten migration records, 100 catalog events, one aggregate, 100 history entries,
100 evidence references and two application audit records. Restored reader permissions permitted
access to the approved Grafana views. The rehearsal seeded an interface incident; OSPF-specific
tables were empty in this backup, and the separate integration suite exercises their lifecycle.

| Archived volume | Bytes |
| --- | ---: |
| `syslog-raw` | 92,160 |
| `syslog-queue` | 10,240 |
| `processor-state` | 307,200 |
| `loki-data` | 215,040 |
| `grafana-data` | 1,751,040 |
| `monitor-data` | 71,680 |

All six restored services reached healthy. The copied spool matched the source SHA-256. The
restored spool had a new inode, and the processor replayed it to offset 67,400. Catalog and
incident identities, counts, history, evidence and audit rows were preserved. The only changed
row field was the existing aggregate's `updated_at`. There were no dead letters in this
specific restore fixture. Both restored Grafana datasources were healthy and all four dashboards
were present. The recovered incident returned through the Grafana PostgreSQL datasource.
The existing synthetic bearer session still accessed the restored incident and its catalog
event's Loki payload. A new TCP event advanced the checkpoint from 67,400 to 67,731 and added
one catalog row and one receipt. A clean processor restart retained the checkpoint.

The same-major image rollback and re-upgrade passed on the restored volume. Both images read
identical row fingerprints and database collation while the writers were stopped. Reapplying
the hardened image brought all six services back to healthy, with the checkpoint and both
Grafana datasources intact. The rehearsal stopped its containers and retained its volumes and
synthetic archives.

## Recovery procedure

1. Start the six source services. Use `python -m scripts.verify_deployment`, check the collector
   configuration and processor heartbeat, then ingest synthetic Syslog. Record the PostgreSQL
   migration versions and counts, a known lifecycle transition, audit entries and the processor
   offset. Wait for the checkpoint to reach the complete spool before stopping writers.
2. Quiesce rsyslog, processor, dashboard, Grafana and Loki. Keep PostgreSQL up for `pg_dump -Fc`.
   Back up the coordinated raw spool, rsyslog queue, processor state, Loki, Grafana and monitor
   volumes. Archive from read-only mounts and capture a SHA-256 manifest. Preserve the protected
   database role and secret configuration separately from the database archive.
3. Use a different project and provision empty, project-labeled storage volumes. Verify the
   project and logical volume labels and check emptiness before restoring a tar archive. Extract
   before creating application containers so Docker has no opportunity to seed data in the
   destination. The first attempt stopped at the guard because container creation had populated
   the new Loki volume. It did not overwrite those files or the existing source data.
4. Start only the destination database. Confirm it has no application schema. Recreate the
   dedicated Grafana reader using the controlled role setup and restore into the fresh database
   using a single transaction. Compare schema migration history, collation and sorted row
   fingerprints before opening traffic or running app migrations against the restored database.
5. Start the restored stack. Allow the processor to reconcile the copied spool and SQLite
   checkpoint before accepting new Syslog. Compare the spool hash, catalog and incident records.
   The replay can update the existing aggregate's `updated_at` field. Keep exact comparisons
   for every other field and for complete incident and audit histories.
   Check the saved Grafana datasource configuration, the existing dashboard session, a restored
   Loki event payload and the incident's dashboard query. Send a new synthetic event and verify
   the checkpoint advances once. Restart the processor and verify the checkpoint persists.
6. For the image rollback check, quiesce writers in the **rehearsal destination**. Recreate
   PostgreSQL with the prior Bookworm 17.12 digest using the same destination volume. Confirm
   collation and logical row integrity, then reapply the hardened image and run the service
   smoke checks again. Retain both projects' volumes after stopping their services.

## Reproducible commands

Use the [deployment configuration](../deployment.md) with separate protected synthetic env files.
The examples use Bash variables `SOURCE`, `TARGET`, `SOURCE_ENV`, `TARGET_ENV` and `BACKUP`.
Verify their values and the project labels before touching storage. `SOURCE` and `TARGET`
must name different projects; use different published ports.

To repeat the local Windows harness from this review worktree, keep
`release-runtime-check.py`, `release_browser_check.py` and `release_restore_check.py`
in its parent artifacts directory.

```powershell
$env:PYTHONPATH = (Get-Location).Path
$env:NETWORKSEC_QA_RESTORE_ONLY = '1'
& ..\..\.venv\Scripts\python.exe -u ..\release-runtime-check.py
```

```bash
docker compose --env-file "$SOURCE_ENV" -p "$SOURCE" up -d --build --wait --wait-timeout 180
docker compose --env-file "$SOURCE_ENV" -p "$SOURCE" stop -t 25 rsyslog processor dashboard grafana loki
docker compose --env-file "$SOURCE_ENV" -p "$SOURCE" exec -T postgres pg_dump -U networksec -Fc -d networksec -f /tmp/rehearsal.dump
docker compose --env-file "$SOURCE_ENV" -p "$SOURCE" cp postgres:/tmp/rehearsal.dump "$BACKUP/networksec.dump"
```

Create and restore each named volume as described above. Use `docker volume create --label
com.docker.compose.project="$TARGET" --label com.docker.compose.volume="$LOGICAL_VOLUME"
"${TARGET}_${LOGICAL_VOLUME}"`. Inspect the labels and contents first. Mount only the named,
verified volume in a network-disabled transient helper. Take source snapshots with a read-only
volume mount and `tar -C /payload -cpf - .`; restore them into empty destinations with
`tar -C /payload -xpf -`.

```bash
docker compose --env-file "$TARGET_ENV" -p "$TARGET" up -d --no-build --wait postgres
docker compose --env-file "$TARGET_ENV" -p "$TARGET" cp "$BACKUP/networksec.dump" postgres:/tmp/rehearsal.dump
docker compose --env-file "$TARGET_ENV" -p "$TARGET" exec -T postgres pg_restore -U networksec --single-transaction --exit-on-error -d networksec /tmp/rehearsal.dump
docker compose --env-file "$TARGET_ENV" -p "$TARGET" up -d --no-build --wait --wait-timeout 180
docker compose --env-file "$TARGET_ENV" -p "$TARGET" restart -t 15 processor
docker compose --env-file "$TARGET_ENV" -p "$TARGET" exec -T processor python -m app.processor.healthcheck
```

Recreate the reader before `pg_restore` when restoring its existing view grants. An alternate
target PostgreSQL image can be selected through `NETWORKSEC_POSTGRES_IMAGE` and
`docker compose up -d --no-build --no-deps --wait postgres`. This rehearsal uses the exact prior
digest `postgres@sha256:837bed18782820fe967067cb5328b02b0d9992c1be9a37ee0c9c492cfc03af3b`.
Use the protected prior config for an approved deployment rollback. See the [rollback plan](rollback-plan.md).
