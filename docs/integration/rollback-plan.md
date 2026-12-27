# Backend integration rollback

Use the previous approved Git revision, Compose project and image digests recorded before the upgrade. For the review baseline, the previous code is `55274650958efef75b65c147d8b85abc86cd21c6`. Execute rollback only in the authorized deployment window.

## Before changing the deployment

1. Record current service and volume names, installed migration versions, image digests, published bindings and datastore health. Keep the old environment file in its protected location.
2. Rehearse the recovery in a separate Compose project. Take a consistent PostgreSQL backup, plus backups of the Loki and Grafana data volumes and SQLite state. Preserve the collector raw spool, rsyslog disk queue, processor checkpoints and `monitor-data`. Record checkpoint offsets and the replay cutover.
3. Confirm PostgreSQL can restore from backup. Check that the processor checkpoint, correlation journal and spool are from the same recovery point. Decide how traffic buffers while the collector is stopped.

## Revert a failed upgrade

1. Capture service health and the failing step with sensitive values redacted. Pause ingestion at the approved boundary and stop services using the existing project name. Preserve the post-upgrade data for incident review.
2. Keep the failing checkout for investigation. Switch the deployment to the previous reviewed checkout and image references, preserving its project name and host bindings. The Compose service on `main` is `dashboard`. Deployments coming from `grafana-only` must account for its `api` service using the same port before transferring traffic to `dashboard`.
3. Migration `010` creates additive views and keeps `001`–`009` byte-for-byte. Prefer testing the old app against the upgraded schema first. If data restore is needed, restore coordinated backups into new volumes and verify before promoting them. Preserve the post-upgrade data and replay only the bounded gap from the raw spool.
4. When reverting Loki, keep the named volume and restore the earlier mount target and filesystem config as a pair. Verify volume ownership and compare existing event visibility before restarting ingestion. Restore the compatible Grafana volume snapshot if the earlier version cannot use the newer database.
5. Start from the old checkout using its approved environment. Confirm service health, dashboard sign-in, PostgreSQL and Loki visibility, Grafana datasource health and one synthetic TCP/UDP event before reopening devices. Verify checkpoint progression and incident counts after replay. Resume Telegram only after confirming the expected outbox state.

```bash
docker compose --project-name "$NETWORKSEC_PROJECT" --env-file .env config --quiet
docker compose --project-name "$NETWORKSEC_PROJECT" --env-file .env up -d --wait
docker compose --project-name "$NETWORKSEC_PROJECT" --env-file .env ps
docker compose --project-name "$NETWORKSEC_PROJECT" --env-file .env exec -T processor python -m app.processor.healthcheck
```

Container teardown that removes volumes would remove recovery evidence. The isolated validation runs stop containers and retain volumes. See [deployment and live acceptance](../deployment.md) for NIC, time source, Syslog binding and management access verification.
