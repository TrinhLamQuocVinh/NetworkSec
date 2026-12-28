# Grafana KPI integration

The existing Compose Grafana service loads **Network Event KPIs** from `infra/grafana/dashboards/network-event-kpis.json`. The dashboard UID is `network-event-kpis`. The existing Loki datasource and event dashboards serve operational log investigation.

**Network Incident Operations** (`network-incident-operations`) uses the same PostgreSQL datasource
for the incident queue, status history and OSPF endpoint evidence added by migration `010`. The
**Network Event Operations** and **OSPF Observability** dashboards use the provisioned Loki datasource.

## Configure PostgreSQL access

After the backend applies the migrations, connect to the configured database as its owner. The example assumes database `networksec`, schema `public`, and a new dedicated login.

```sql
CREATE ROLE networksec_kpi LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION;
GRANT CONNECT ON DATABASE networksec TO networksec_kpi;
GRANT USAGE ON SCHEMA public TO networksec_kpi;
GRANT SELECT ON public.kpi_event_facts, public.kpi_device_facts,
    public.kpi_incident_facts, public.kpi_incident_events,
    public.grafana_incidents, public.grafana_incident_history,
    public.grafana_ospf_endpoints TO networksec_kpi;
ALTER ROLE networksec_kpi SET default_transaction_read_only = on;
ALTER ROLE networksec_kpi SET statement_timeout = '10s';
```

Set the login password with the PostgreSQL interactive `\password networksec_kpi` command. The Grafana login needs only the listed view privileges. The schema grants expose event timestamps, device attribution and incident status without granting access to raw logs, event messages, user accounts, or audit records.

For Compose, set `GRAFANA_KPI_POSTGRES_PASSWORD` in the protected environment to the dedicated reader's
password. Grafana loads the [provisioned datasource](../infra/grafana/kpi-postgres.datasource.yaml)
with UID `networksec-kpi-postgres`, the internal `postgres:5432` endpoint and the configured
`POSTGRES_DB`. The reader password is expanded at startup. Loki remains the default datasource.
For a TLS-enabled PostgreSQL deployment, use `verify-full`, the trusted CA and a hostname matching
the database certificate in the approved configuration.

After approval, apply the Compose provisioning with
`docker compose up --detach --no-deps --no-build --wait grafana`. Keep the existing `grafana-data`
volume. With an authenticated Grafana session, verify the reader connection and open the KPI and Incident
Operations dashboards. On installations using a manual datasource, leave the optional password unset.

Outside the Compose provisioning flow, create an editable datasource with the supplied JSON sample.
Use a local Grafana administrator login. `curl` prompts for the Grafana password.

```sh
curl --fail-with-body --user admin \
  --header 'Content-Type: application/json' \
  --data-binary @infra/grafana/kpi-postgres.datasource.example.json \
  http://127.0.0.1:3000/api/datasources
```

The sample uses the internal Compose hostname, the default database name and the isolated lab PostgreSQL transport. Adjust host and database if the stack uses different settings. For a TLS-enabled database, set `sslmode` to `verify-full`, configure the trusted CA in Grafana, and use a hostname matching the database certificate. In Grafana, open **Connections → Data sources → NetworkSec KPI PostgreSQL**, set the dedicated login password in the password field, and select **Save & test**. Keep the datasource UID `networksec-kpi-postgres` and restrict Grafana access to operators authorized to see the shared KPI data. Grafana authorization is separate from the NetworkSec API roles.

## Open from the dashboard API

Set `GRAFANA_PUBLIC_URL` to the address the UI user can reach, such as `http://localhost:3000` for a local lab or the deployed HTTPS URL with its Grafana subpath. `GET /api/v1/grafana/link` produces a Grafana URL with the requested UTC range and any supplied `device_name`, `device_id`, `severity`, `category`, or `incident_id` filters. A registry device UUID filters the KPI views directly. The Grafana link carries filter values only. Users authenticate to Grafana with their own credentials.

The dashboard uses the event catalog for replay-safe counts and ingestion metrics, the device view for current registry status, and the incident views for current state and latest resolutions in the selected window. See [KPI contract](kpi-contract.md) for time and attribution semantics.

For an existing Grafana reader, apply the grant to the three new views after migration `010`. Confirm both
datasources report healthy and test the Network Event Operations default and selected severity, type and
device-regex filters against a time range with telemetry. Review datasource access independently of API roles.
