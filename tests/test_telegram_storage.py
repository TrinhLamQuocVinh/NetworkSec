from __future__ import annotations

import re
import sys
from collections.abc import Callable
from dataclasses import fields
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

if "psycopg" not in sys.modules:
    try:
        import psycopg  # noqa: F401
    except ModuleNotFoundError:
        fake_psycopg = ModuleType("psycopg")

        class _PsycopgError(Exception):
            pass

        class _OperationalError(_PsycopgError):
            pass

        def _unmocked_connect(*args: Any, **kwargs: Any) -> Any:
            raise AssertionError("psycopg.connect must be monkeypatched in unit tests")

        fake_psycopg.Error = _PsycopgError  # type: ignore[attr-defined]
        fake_psycopg.OperationalError = _OperationalError  # type: ignore[attr-defined]
        fake_psycopg.connect = _unmocked_connect  # type: ignore[attr-defined]

        fake_rows = ModuleType("psycopg.rows")
        fake_rows.dict_row = object()  # type: ignore[attr-defined]

        sys.modules["psycopg"] = fake_psycopg
        sys.modules["psycopg.rows"] = fake_rows

import app.storage.postgres as postgres_module
from app.schemas.api import AlertLifecycleStatus
from app.schemas.event import EventSeverity
from app.storage.base import (
    StorageUnavailableError,
    TelegramDeliveryLog,
    TelegramDeliveryStats,
    TelegramRuleMute,
    TelegramSettingsRecord,
    TelegramSyncOutboxItem,
)
from app.storage.postgres import PostgresAlertStorage
from app.storage.unavailable import UnavailableAlertStorage

NOW = datetime(2026, 12, 13, 12, 0, tzinfo=UTC)
MIGRATION_010 = Path("migrations/postgresql/010_telegram_control_plane.sql")
AGGREGATE_A = "a" * 64
AGGREGATE_B = "b" * 64


class FakeResult:
    def __init__(self, rows: list[dict[str, Any]] | None = None) -> None:
        self._rows = rows or []

    def fetchone(self) -> dict[str, Any] | None:
        return self._rows[0] if self._rows else None

    def fetchall(self) -> list[dict[str, Any]]:
        return list(self._rows)


QueryHandler = Callable[
    [str, tuple[Any, ...], list[tuple[str, tuple[Any, ...]]]],
    list[dict[str, Any]],
]


class FakeConnection:
    def __init__(self, handler: QueryHandler) -> None:
        self._handler = handler
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    def __enter__(self) -> FakeConnection:
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> bool:
        return False

    def execute(self, sql: str, params: tuple[Any, ...] = ()) -> FakeResult:
        if sql.strip() == "SET TIME ZONE 'UTC'":
            return FakeResult([])
        self.calls.append((sql, tuple(params)))
        rows = self._handler(sql, tuple(params), self.calls)
        return FakeResult(rows)


def _alert_row(
    aggregate_id: str = AGGREGATE_A,
    *,
    rule_id: str = "ssh-bruteforce",
    status: str = "new",
    severity: str = "high",
    acknowledged_by: str | None = None,
    acknowledged_at: datetime | None = None,
    status_changed_by: str | None = None,
) -> dict[str, Any]:
    return {
        "aggregate_id": aggregate_id,
        "schema_version": "1.0",
        "rule_id": rule_id,
        "event_family": "auth_bruteforce",
        "device_name": "core-fw-01",
        "interface_name": None,
        "event_types": ["login_failure"],
        "window_start": NOW - timedelta(minutes=5),
        "window_end": NOW,
        "event_count": 5,
        "first_seen": NOW - timedelta(minutes=5),
        "last_seen": NOW,
        "severity": severity,
        "status": status,
        "acknowledged_by": acknowledged_by,
        "acknowledged_at": acknowledged_at,
        "status_changed_by": status_changed_by,
        "status_changed_at": NOW,
        "note": None,
        "created_at": NOW - timedelta(minutes=5),
        "updated_at": NOW,
    }


def _storage_with(
    monkeypatch: pytest.MonkeyPatch,
    handler: QueryHandler,
) -> tuple[PostgresAlertStorage, list[FakeConnection]]:
    connections: list[FakeConnection] = []

    def fake_connect(*args: Any, **kwargs: Any) -> FakeConnection:
        conn = FakeConnection(handler)
        connections.append(conn)
        return conn

    monkeypatch.setattr(postgres_module.psycopg, "connect", fake_connect)
    storage = PostgresAlertStorage(
        "postgresql://user:pass@localhost/db", Path("migrations/postgresql")
    )
    return storage, connections


def test_migration_010_schema_and_non_ping_pong_trigger() -> None:
    sql = MIGRATION_010.read_text(encoding="utf-8")

    # Required tables and singleton seed
    assert "CREATE TABLE telegram_settings" in sql
    assert "id SMALLINT PRIMARY KEY DEFAULT 1 CHECK (id = 1)" in sql
    assert "INSERT INTO telegram_settings (id) VALUES (1) ON CONFLICT (id) DO NOTHING;" in sql
    assert "CREATE TABLE telegram_rule_mutes" in sql
    assert "ON telegram_rule_mutes (rule_key, muted_until)" in sql
    assert "CREATE TABLE telegram_delivery_logs" in sql
    assert "ON telegram_delivery_logs (created_at DESC)" in sql
    assert "ON telegram_delivery_logs (alert_id)" in sql
    assert "CREATE TABLE telegram_alert_sync_outbox" in sql
    assert "ON telegram_alert_sync_outbox (processed_at, created_at)" in sql

    # Check constraints extended to allow source='telegram'
    assert "aggregated_alerts_status_change_source_check" in sql
    assert "alert_status_history_source_check" in sql
    assert "'telegram'" in sql

    # Trigger only runs on source = 'operator', excludes OSPF, requires tracked Telegram message
    assert re.search(
        r"AFTER\s+INSERT\s+ON\s+alert_status_history\s+"
        r"FOR\s+EACH\s+ROW\s+WHEN\s*\(\s*NEW\.source\s*=\s*'operator'\s*\)",
        sql,
    )
    assert "NOT EXISTS" in sql and "ospf_incidents" in sql
    assert "EXISTS" in sql and "telegram_message_state" in sql

    # Bot token must never be persisted in PostgreSQL
    assert "bot_token" not in sql.lower()


def test_unavailable_storage_raises_on_all_telegram_control_plane_methods() -> None:
    storage = UnavailableAlertStorage()
    calls: list[Callable[[], Any]] = [
        storage.get_telegram_settings,
        lambda: storage.update_telegram_settings(enabled=False),
        storage.list_telegram_mutes,
        lambda: storage.create_telegram_mute("ssh-bruteforce", "admin", NOW + timedelta(hours=1)),
        lambda: storage.delete_telegram_mute(1),
        lambda: storage.is_rule_muted("ssh-bruteforce"),
        lambda: storage.record_telegram_delivery("1234", "sent"),
        storage.list_telegram_deliveries,
        storage.get_telegram_delivery_stats,
        storage.claim_telegram_sync_outbox,
        lambda: storage.mark_telegram_sync_processed(1),
        lambda: storage.resolve_aggregate_id_prefix("a" * 32),
        lambda: storage.acknowledge_from_telegram(AGGREGATE_A, "telegram:1234"),
    ]
    for call in calls:
        with pytest.raises(StorageUnavailableError):
            call()


def test_get_and_update_telegram_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(
        sql: str, params: tuple[Any, ...], calls: list[tuple[str, tuple[Any, ...]]]
    ) -> list[dict[str, Any]]:
        if "INSERT INTO telegram_settings" in sql:
            return [
                {
                    "enabled": False,
                    "min_severity": "critical",
                    "rate_limit": 10,
                    "rate_window_seconds": 30,
                    "timezone": "UTC",
                    "updated_at": NOW,
                    "updated_by": "soc-lead",
                }
            ]
        return []

    storage, connections = _storage_with(monkeypatch, handler)

    # Empty table falls back to safe defaults without exposing any bot token field
    defaults = storage.get_telegram_settings()
    assert isinstance(defaults, TelegramSettingsRecord)
    assert defaults.enabled is True
    assert defaults.min_severity is EventSeverity.HIGH
    assert defaults.rate_limit == 20
    assert defaults.rate_window_seconds == 60
    assert defaults.timezone == "Asia/Ho_Chi_Minh"
    assert all("token" not in f.name for f in fields(TelegramSettingsRecord))

    updated = storage.update_telegram_settings(
        enabled=False,
        min_severity="critical",
        rate_limit=10,
        rate_window_seconds=30,
        timezone="UTC",
        updated_by="soc-lead",
    )
    assert updated.enabled is False
    assert updated.min_severity is EventSeverity.CRITICAL
    assert updated.rate_limit == 10
    assert updated.rate_window_seconds == 30
    assert updated.timezone == "UTC"
    assert updated.updated_by == "soc-lead"
    assert "ON CONFLICT (id) DO UPDATE" in connections[-1].calls[0][0]

    with pytest.raises(ValueError):
        storage.update_telegram_settings(min_severity="invalid")
    with pytest.raises(ValueError):
        storage.update_telegram_settings(rate_limit=0)
    with pytest.raises(ValueError):
        storage.update_telegram_settings(rate_window_seconds=0)
    with pytest.raises(ValueError):
        storage.update_telegram_settings(timezone="   ")


def test_telegram_rule_mutes_crud_and_checks(monkeypatch: pytest.MonkeyPatch) -> None:
    until = NOW + timedelta(minutes=60)

    def handler(
        sql: str, params: tuple[Any, ...], calls: list[tuple[str, tuple[Any, ...]]]
    ) -> list[dict[str, Any]]:
        if "INSERT INTO telegram_rule_mutes" in sql:
            return [
                {
                    "id": 7,
                    "rule_key": params[0],
                    "target": params[1],
                    "reason": params[2],
                    "muted_by": params[3],
                    "muted_until": params[4],
                    "created_at": params[5],
                }
            ]
        if "DELETE FROM telegram_rule_mutes" in sql:
            return [{"id": 7}] if params[0] == 7 else []
        if "FROM telegram_rule_mutes" in sql and "SELECT 1" in sql:
            return [{"?column?": 1}] if params[0] == "ssh-bruteforce" else []
        if "FROM telegram_rule_mutes" in sql:
            return [
                {
                    "id": 7,
                    "rule_key": "ssh-bruteforce",
                    "target": "core-fw-01",
                    "reason": "maintenance",
                    "muted_by": "admin",
                    "muted_until": until,
                    "created_at": NOW,
                }
            ]
        return []

    storage, connections = _storage_with(monkeypatch, handler)

    created = storage.create_telegram_mute(
        "ssh-bruteforce", "admin", until, target="core-fw-01", reason="maintenance"
    )
    assert isinstance(created, TelegramRuleMute)
    assert created.id == 7
    assert created.rule_key == "ssh-bruteforce"
    assert created.target == "core-fw-01"

    active = storage.list_telegram_mutes(active_only=True, now=NOW)
    assert len(active) == 1
    assert "muted_until > %s" in connections[-1].calls[0][0]

    all_mutes = storage.list_telegram_mutes(active_only=False)
    assert len(all_mutes) == 1
    assert "muted_until >" not in connections[-1].calls[0][0]

    assert storage.is_rule_muted("ssh-bruteforce", now=NOW) is True
    assert storage.is_rule_muted("other-rule", now=NOW) is False
    assert storage.is_rule_muted("   ", now=NOW) is False
    assert storage.delete_telegram_mute(7) is True
    assert storage.delete_telegram_mute(999) is False


def test_telegram_delivery_logs_and_stats(monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(
        sql: str, params: tuple[Any, ...], calls: list[tuple[str, tuple[Any, ...]]]
    ) -> list[dict[str, Any]]:
        if "INSERT INTO telegram_delivery_logs" in sql:
            return [
                {
                    "id": 11,
                    "alert_id": params[0],
                    "chat_id": params[1],
                    "direction": params[2],
                    "action": params[3],
                    "status": params[4],
                    "message_id": params[5],
                    "error": params[6],
                    "created_at": params[7],
                }
            ]
        if "COUNT(*) AS total" in sql:
            return [
                {
                    "total": 10,
                    "sent": 7,
                    "failed": 2,
                    "skipped": 1,
                    "last_delivery_at": NOW,
                }
            ]
        if "FROM telegram_delivery_logs" in sql:
            return [
                {
                    "id": 11,
                    "alert_id": AGGREGATE_A,
                    "chat_id": "-100123",
                    "direction": "outbound",
                    "action": "notify",
                    "status": "sent",
                    "message_id": 555,
                    "error": None,
                    "created_at": NOW,
                }
            ]
        return []

    storage, connections = _storage_with(monkeypatch, handler)

    logged = storage.record_telegram_delivery(
        -100123, "sent", alert_id=AGGREGATE_A, message_id=555, created_at=NOW
    )
    assert isinstance(logged, TelegramDeliveryLog)
    assert logged.chat_id == "-100123"
    assert logged.status == "sent"
    assert logged.message_id == 555

    items = storage.list_telegram_deliveries(limit=10, status="sent", alert_id=AGGREGATE_A)
    assert len(items) == 1
    list_sql, list_params = connections[-1].calls[0]
    assert "status = %s" in list_sql
    assert "alert_id = %s" in list_sql
    assert list_params == ("sent", AGGREGATE_A, 10)

    stats = storage.get_telegram_delivery_stats(since=NOW - timedelta(hours=24))
    assert stats == TelegramDeliveryStats(
        total=10, sent=7, failed=2, skipped=1, last_delivery_at=NOW
    )


def test_sync_outbox_claim_and_mark(monkeypatch: pytest.MonkeyPatch) -> None:
    def handler(
        sql: str, params: tuple[Any, ...], calls: list[tuple[str, tuple[Any, ...]]]
    ) -> list[dict[str, Any]]:
        if "WITH pending AS" in sql:
            return [
                {
                    "id": 4,
                    "aggregate_id": AGGREGATE_A,
                    "status": "acknowledged",
                    "actor": "admin",
                    "note": "checking",
                    "created_at": NOW,
                    "attempts": 1,
                    "last_error": None,
                }
            ]
        return []

    storage, connections = _storage_with(monkeypatch, handler)

    claimed = storage.claim_telegram_sync_outbox(limit=5)
    assert len(claimed) == 1
    assert claimed[0] == TelegramSyncOutboxItem(
        id=4,
        aggregate_id=AGGREGATE_A,
        status=AlertLifecycleStatus.ACKNOWLEDGED,
        actor="admin",
        note="checking",
        created_at=NOW,
        attempts=1,
        last_error=None,
    )
    assert "FOR UPDATE SKIP LOCKED" in connections[-1].calls[0][0]

    storage.mark_telegram_sync_processed(4)
    ok_sql, ok_params = connections[-1].calls[0]
    assert "processed_at = %s" in ok_sql
    assert "last_error = NULL" in ok_sql
    assert ok_params[1] == 4

    storage.mark_telegram_sync_processed(4, error="telegram 429")
    err_sql, err_params = connections[-1].calls[0]
    assert "processed_at =" not in err_sql
    assert err_params == ("telegram 429", 4)


def test_resolve_aggregate_id_prefix_validation_and_ambiguity(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    mode = "unique"

    def handler(
        sql: str, params: tuple[Any, ...], calls: list[tuple[str, tuple[Any, ...]]]
    ) -> list[dict[str, Any]]:
        if mode == "unique":
            return [{"aggregate_id": AGGREGATE_A}]
        if mode == "ambiguous":
            return [{"aggregate_id": AGGREGATE_A}, {"aggregate_id": AGGREGATE_B}]
        return []

    storage, connections = _storage_with(monkeypatch, handler)

    # Rejects short, non-hex, and SQL-injection/wildcard inputs before querying DB
    for bad in ("", "abc", "a' OR 1=1--", "%" * 16, "zzzzzzzzzzzz"):
        assert storage.resolve_aggregate_id_prefix(bad) is None
    assert connections == []

    # Unique 32-hex callback prefix resolves to full 64-hex aggregate_id
    assert storage.resolve_aggregate_id_prefix("A" * 32) == AGGREGATE_A
    sql, params = connections[-1].calls[0]
    assert "starts_with(aggregate_id, %s)" in sql
    assert params == ("a" * 32,)

    # Ambiguous match fails closed
    mode = "ambiguous"
    assert storage.resolve_aggregate_id_prefix("a" * 8) is None

    mode = "empty"
    assert storage.resolve_aggregate_id_prefix("c" * 32) is None


def test_acknowledge_from_telegram_uses_telegram_source(monkeypatch: pytest.MonkeyPatch) -> None:
    current_status = "new"

    def handler(
        sql: str, params: tuple[Any, ...], calls: list[tuple[str, tuple[Any, ...]]]
    ) -> list[dict[str, Any]]:
        if "FOR NO KEY UPDATE" in sql:
            if current_status == "missing":
                return []
            return [_alert_row(status=current_status)]
        if "UPDATE aggregated_alerts AS alert SET" in sql:
            return [
                _alert_row(
                    status="acknowledged",
                    acknowledged_by="telegram:1234",
                    acknowledged_at=NOW,
                    status_changed_by="telegram:1234",
                )
            ]
        return []

    storage, connections = _storage_with(monkeypatch, handler)

    updated = storage.acknowledge_from_telegram(AGGREGATE_A, "telegram:1234", "ack via tg")
    assert updated is not None
    assert updated.status is AlertLifecycleStatus.ACKNOWLEDGED
    update_sql, update_params = connections[-1].calls[1]
    assert "status_change_source" in update_sql
    assert update_params[4] == "telegram"
    assert update_params[5] == AGGREGATE_A

    # Resolved alerts are never downgraded back to acknowledged
    current_status = "resolved"
    resolved = storage.acknowledge_from_telegram(AGGREGATE_A, "telegram:1234")
    assert resolved is not None
    assert resolved.status is AlertLifecycleStatus.RESOLVED
    assert len(connections[-1].calls) == 1

    # Missing alert returns None
    current_status = "missing"
    assert storage.acknowledge_from_telegram(AGGREGATE_A, "telegram:1234") is None


def test_claim_notifications_respects_telegram_settings_and_mutes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings_row: dict[str, Any] | None = {"enabled": False, "min_severity": "critical"}

    def handler(
        sql: str, params: tuple[Any, ...], calls: list[tuple[str, tuple[Any, ...]]]
    ) -> list[dict[str, Any]]:
        if "FROM telegram_settings" in sql:
            return [settings_row] if settings_row is not None else []
        if "UPDATE aggregated_alerts AS alert SET" in sql:
            return [_alert_row(severity="critical")]
        return []

    storage, connections = _storage_with(monkeypatch, handler)

    # Disabled in telegram_settings -> returns empty without executing claim UPDATE
    assert storage.claim_notifications(EventSeverity.LOW, NOW) == ()
    assert len(connections[-1].calls) == 1

    # Enabled with min_severity='critical' -> uses rank 4 and excludes muted rules
    settings_row = {"enabled": True, "min_severity": "critical"}
    claimed = storage.claim_notifications(EventSeverity.LOW, NOW, limit=25)
    assert len(claimed) == 1
    claim_sql, claim_params = connections[-1].calls[1]
    assert "FROM telegram_rule_mutes AS mute" in claim_sql
    assert "mute.rule_key = aggregated_alerts.rule_id" in claim_sql
    assert "mute.muted_until > %s" in claim_sql
    assert claim_params[2] == 4
    assert claim_params[3] == 25

    # Missing settings row falls back to passed-in minimum_severity
    settings_row = None
    storage.claim_notifications(EventSeverity.MEDIUM, NOW)
    assert connections[-1].calls[1][1][2] == 2
