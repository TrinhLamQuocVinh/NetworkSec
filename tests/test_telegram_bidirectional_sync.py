from __future__ import annotations

import logging
import sys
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

from app.bot.aggregated import AggregatedNotificationWorker
from app.bot.telegram import (
    BotCommandHandler,
    PermanentTelegramError,
    alert_keyboard,
    redact_telegram_token,
)
from app.config import Settings
from app.db import Database
from app.schemas.api import AlertLifecycleStatus, AlertRecord
from app.schemas.event import EventSeverity, EventType
from app.storage.base import (
    AlertListMetadata,
    AlertPage,
    AlertQuery,
    AlertQueueSummary,
    StorageUnavailableError,
    TelegramDeliveryLog,
    TelegramDeliveryStats,
    TelegramRuleMute,
    TelegramSettingsRecord,
    TelegramSyncOutboxItem,
)
from app.storage.unavailable import UnavailableAlertStorage

NOW = datetime(2026, 12, 13, 12, 0, tzinfo=UTC)
ALERT_A = "a" * 64
ALERT_B = "b" * 64
FAKE_TOKEN = "123456789:AAFakeSecretTokenValueForTests"


def _alert_record(
    aggregate_id: str = ALERT_A,
    *,
    rule_id: str = "ssh-bruteforce",
    severity: EventSeverity = EventSeverity.HIGH,
    status: AlertLifecycleStatus = AlertLifecycleStatus.NEW,
    acknowledged_by: str | None = None,
    acknowledged_at: datetime | None = None,
    status_changed_by: str | None = None,
    status_changed_at: datetime = NOW,
    note: str | None = None,
    count: int = 5,
) -> AlertRecord:
    return AlertRecord(
        aggregate_id=aggregate_id,
        rule_id=rule_id,
        event_family="auth_bruteforce",
        device_name="core-fw-01",
        interface_name="Gi0/1",
        event_types=(EventType.LOGIN_FAILURE,),
        window_start=NOW - timedelta(minutes=1),
        window_end=NOW,
        count=count,
        first_seen=NOW - timedelta(minutes=1),
        last_seen=NOW,
        severity=severity,
        status=status,
        acknowledged_by=acknowledged_by,
        acknowledged_at=acknowledged_at,
        status_changed_by=status_changed_by,
        status_changed_at=status_changed_at,
        note=note,
        created_at=NOW - timedelta(minutes=1),
        updated_at=NOW,
    )


class FakeGateway:
    def __init__(self) -> None:
        self.sent: list[tuple[int, str, dict[str, Any] | None]] = []
        self.edited: list[tuple[int, int, str, dict[str, Any] | None]] = []
        self.answers: list[tuple[str, str]] = []
        self.next_message_id = 500
        self.edit_error: Exception | None = None
        self.send_error: Exception | None = None

    async def close(self) -> None:
        return None

    async def send_message(
        self, chat_id: int, text: str, reply_markup: dict[str, Any] | None = None
    ) -> int:
        if self.send_error is not None:
            raise self.send_error
        self.next_message_id += 1
        self.sent.append((chat_id, text, reply_markup))
        return self.next_message_id

    async def edit_message(
        self,
        chat_id: int,
        message_id: int,
        text: str,
        reply_markup: dict[str, Any] | None = None,
    ) -> None:
        if self.edit_error is not None:
            raise self.edit_error
        self.edited.append((chat_id, message_id, text, reply_markup))

    async def get_updates(self, offset: int | None = None) -> list[dict[str, Any]]:
        return []

    async def answer_callback(self, callback_id: str, text: str) -> None:
        self.answers.append((callback_id, text))


class InMemoryAlertStorage:
    """In-memory stub implementing the Task 1.1 + Task 1.2 AlertStateStorage surface."""

    def __init__(self) -> None:
        self.alerts: dict[str, AlertRecord] = {}
        self.source_ips: dict[str, tuple[str, ...]] = {}
        self.message_state: dict[tuple[str, int], int] = {}
        self.settings: TelegramSettingsRecord | None = TelegramSettingsRecord(
            enabled=True,
            min_severity=EventSeverity.HIGH,
            rate_limit=20,
            rate_window_seconds=60,
            timezone="Asia/Ho_Chi_Minh",
            updated_at=NOW,
            updated_by=None,
        )
        self.settings_error: Exception | None = None
        self.mutes: list[TelegramRuleMute] = []
        self.deliveries: list[TelegramDeliveryLog] = []
        self.outbox: list[TelegramSyncOutboxItem] = []
        self.processed_outbox: list[tuple[int, str | None]] = []
        self.claimed_batches: list[list[AlertRecord]] = []
        self.claim_calls: list[EventSeverity] = []
        self.ack_calls: list[tuple[str, str, str | None]] = []
        self._next_mute_id = 1
        self._next_delivery_id = 1

    def ready(self) -> bool:
        return True

    def get_alert(self, aggregate_id: str) -> AlertRecord | None:
        return self.alerts.get(aggregate_id)

    def resolve_aggregate_id_prefix(self, prefix: str) -> str | None:
        normalized = prefix.strip().lower()
        matches = [aid for aid in self.alerts if aid.startswith(normalized)]
        return matches[0] if len(matches) == 1 else None

    def acknowledge_from_telegram(
        self, aggregate_id: str, actor: str, note: str | None = None
    ) -> AlertRecord | None:
        self.ack_calls.append((aggregate_id, actor, note))
        existing = self.alerts.get(aggregate_id)
        if existing is None:
            return None
        if existing.status == AlertLifecycleStatus.RESOLVED:
            return existing
        updated = existing.model_copy(
            update={
                "status": AlertLifecycleStatus.ACKNOWLEDGED,
                "acknowledged_by": actor,
                "acknowledged_at": NOW + timedelta(minutes=2),
                "status_changed_by": actor,
                "status_changed_at": NOW + timedelta(minutes=2),
                "note": note if note is not None else existing.note,
            }
        )
        self.alerts[aggregate_id] = updated
        return updated

    def query_alerts(self, query: AlertQuery) -> AlertPage:
        items = list(self.alerts.values())[: query.page_size]
        meta = {
            item.aggregate_id: AlertListMetadata(
                adjacency=None,
                source_ips=self.source_ips.get(item.aggregate_id, ()),
            )
            for item in items
        }
        return AlertPage(items=tuple(items), total=len(self.alerts), metadata=meta)

    def queue_summary(self, start: datetime, end: datetime) -> AlertQueueSummary:
        items = list(self.alerts.values())
        return AlertQueueSummary(
            new=sum(1 for i in items if i.status == AlertLifecycleStatus.NEW),
            acknowledged=sum(1 for i in items if i.status == AlertLifecycleStatus.ACKNOWLEDGED),
            high_priority=sum(
                1
                for i in items
                if i.status != AlertLifecycleStatus.RESOLVED
                and i.severity in {EventSeverity.HIGH, EventSeverity.CRITICAL}
            ),
            recently_resolved=sum(1 for i in items if i.status == AlertLifecycleStatus.RESOLVED),
        )

    def dashboard_stats(self, start: datetime, end: datetime) -> dict[str, Any]:
        return {
            "total": len(self.alerts),
            "severity": [{"label": "high", "value": len(self.alerts)}],
            "top_devices": [{"label": "core-fw-01", "value": len(self.alerts)}],
        }

    def claim_notifications(
        self, minimum_severity: EventSeverity, now: datetime, limit: int = 100
    ) -> tuple[AlertRecord, ...]:
        self.claim_calls.append(minimum_severity)
        if not self.claimed_batches:
            return ()
        return tuple(self.claimed_batches.pop(0)[:limit])

    def get_telegram_message_id(self, aggregate_id: str, chat_id: int) -> int | None:
        return self.message_state.get((aggregate_id, chat_id))

    def save_telegram_message_id(self, aggregate_id: str, chat_id: int, message_id: int) -> None:
        self.message_state[(aggregate_id, chat_id)] = message_id

    def get_telegram_settings(self) -> TelegramSettingsRecord:
        if self.settings_error is not None:
            raise self.settings_error
        assert self.settings is not None
        return self.settings

    def list_telegram_mutes(
        self, active_only: bool = True, now: datetime | None = None
    ) -> tuple[TelegramRuleMute, ...]:
        check_now = now or datetime.now(UTC)
        if not active_only:
            return tuple(self.mutes)
        return tuple(m for m in self.mutes if m.muted_until > check_now)

    def create_telegram_mute(
        self,
        rule_key: str,
        muted_by: str,
        muted_until: datetime,
        target: str | None = None,
        reason: str | None = None,
    ) -> TelegramRuleMute:
        mute = TelegramRuleMute(
            id=self._next_mute_id,
            rule_key=rule_key,
            target=target,
            reason=reason,
            muted_by=muted_by,
            muted_until=muted_until,
            created_at=NOW,
        )
        self._next_mute_id += 1
        self.mutes.append(mute)
        return mute

    def delete_telegram_mute(self, mute_id: int) -> bool:
        for idx, mute in enumerate(self.mutes):
            if mute.id == mute_id:
                self.mutes.pop(idx)
                return True
        return False

    def record_telegram_delivery(
        self,
        chat_id: str | int,
        status: str,
        alert_id: str | None = None,
        direction: str = "outbound",
        action: str = "notify",
        message_id: int | None = None,
        error: str | None = None,
        created_at: datetime | None = None,
    ) -> TelegramDeliveryLog:
        log = TelegramDeliveryLog(
            id=self._next_delivery_id,
            alert_id=alert_id,
            chat_id=str(chat_id),
            direction=direction,
            action=action,
            status=status,
            message_id=message_id,
            error=error,
            created_at=created_at or NOW,
        )
        self._next_delivery_id += 1
        self.deliveries.append(log)
        return log

    def get_telegram_delivery_stats(self, since: datetime | None = None) -> TelegramDeliveryStats:
        return TelegramDeliveryStats(
            total=len(self.deliveries),
            sent=sum(1 for d in self.deliveries if d.status == "sent"),
            failed=sum(1 for d in self.deliveries if d.status == "failed"),
            skipped=sum(1 for d in self.deliveries if d.status in {"skipped", "rate_limited"}),
            last_delivery_at=self.deliveries[-1].created_at if self.deliveries else None,
        )

    def claim_telegram_sync_outbox(self, limit: int = 20) -> tuple[TelegramSyncOutboxItem, ...]:
        batch = self.outbox[:limit]
        self.outbox = self.outbox[limit:]
        return tuple(batch)

    def mark_telegram_sync_processed(self, outbox_id: int, error: str | None = None) -> None:
        self.processed_outbox.append((outbox_id, error))


def _settings(tmp_path: Path, **overrides: Any) -> Settings:
    defaults: dict[str, Any] = {
        "database_path": tmp_path / "bot.db",
        "allowed_chat_ids": {1234},
        "minimum_severity": "high",
        "app_url": "https://soc.example.com",
        "telegram_bot_token": FAKE_TOKEN,
    }
    defaults.update(overrides)
    return Settings(**defaults)


def _sqlite_db(tmp_path: Path) -> Database:
    db = Database(tmp_path / "bot.db")
    db.initialize()
    return db


def test_callback_data_obeys_64_byte_limit_and_keyboard_states() -> None:
    new_kb = alert_keyboard({"id": ALERT_A, "status": "new"}, "https://soc.example.com/")
    callbacks = [
        btn["callback_data"]
        for row in new_kb["inline_keyboard"]
        for btn in row
        if "callback_data" in btn
    ]
    assert callbacks == [f"a:{ALERT_A[:32]}", f"m:{ALERT_A[:32]}"]
    assert all(len(cb.encode("utf-8")) <= 64 for cb in callbacks)
    assert len(f"a:{ALERT_A[:32]}") == 34
    urls = [btn["url"] for row in new_kb["inline_keyboard"] for btn in row if "url" in btn]
    assert urls == [f"https://soc.example.com/alerts/{ALERT_A}"]

    # Multibyte UTF-8 edge case still obeys <= 64 bytes
    utf8_kb = alert_keyboard({"id": "đ" * 40, "status": "new"}, "")
    utf8_callbacks = [
        btn["callback_data"]
        for row in utf8_kb["inline_keyboard"]
        for btn in row
        if "callback_data" in btn
    ]
    assert all(len(cb.encode("utf-8")) <= 64 for cb in utf8_callbacks)
    # Empty app_url omits Open dashboard button
    assert all("url" not in btn for row in utf8_kb["inline_keyboard"] for btn in row)

    # Acknowledged and resolved states omit Acknowledge button
    for terminal_status in ("acknowledged", "resolved"):
        kb = alert_keyboard({"id": ALERT_A, "status": terminal_status}, "https://soc.example.com")
        cb_vals = [
            btn["callback_data"]
            for row in kb["inline_keyboard"]
            for btn in row
            if "callback_data" in btn
        ]
        assert not any(val.startswith("a:") for val in cb_vals)
        assert any(val.startswith("m:") for val in cb_vals)


@pytest.mark.asyncio
async def test_inline_ack_callback_updates_pg_edits_message_and_logs_inbound(
    tmp_path: Path,
) -> None:
    storage = InMemoryAlertStorage()
    storage.alerts[ALERT_A] = _alert_record(ALERT_A)
    gateway = FakeGateway()
    db = _sqlite_db(tmp_path)
    handler = BotCommandHandler(_settings(tmp_path), db, gateway, alert_storage=storage)  # type: ignore[arg-type]

    handled = await handler.handle_callback(
        {
            "id": "cb-ack-1",
            "data": f"a:{ALERT_A[:32]}",
            "message": {"chat": {"id": 1234}, "message_id": 77},
        }
    )

    assert handled is True
    assert storage.ack_calls == [(ALERT_A, "telegram:1234", None)]
    assert storage.alerts[ALERT_A].status == AlertLifecycleStatus.ACKNOWLEDGED
    assert storage.alerts[ALERT_A].acknowledged_by == "telegram:1234"
    assert gateway.answers == [("cb-ack-1", "Alert acknowledged")]

    assert len(gateway.edited) == 1
    chat_id, msg_id, text, markup = gateway.edited[0]
    assert (chat_id, msg_id) == (1234, 77)
    assert "Acknowledged by telegram:1234" in text
    assert "UTC+07:00" in text
    assert markup is not None
    cb_vals = [
        btn["callback_data"]
        for row in markup["inline_keyboard"]
        for btn in row
        if "callback_data" in btn
    ]
    assert not any(v.startswith("a:") for v in cb_vals)

    assert len(storage.deliveries) == 1
    log = storage.deliveries[0]
    assert log.direction == "inbound"
    assert log.action == "ack"
    assert log.status == "received"
    assert log.alert_id == ALERT_A
    assert log.message_id == 77


@pytest.mark.asyncio
async def test_inline_mute_callback_creates_1h_pg_mute_edits_and_logs_inbound(
    tmp_path: Path,
) -> None:
    storage = InMemoryAlertStorage()
    storage.alerts[ALERT_A] = _alert_record(ALERT_A, rule_id="ospf-neighbor-flap")
    gateway = FakeGateway()
    db = _sqlite_db(tmp_path)
    handler = BotCommandHandler(_settings(tmp_path), db, gateway, alert_storage=storage)  # type: ignore[arg-type]

    before = datetime.now(UTC)
    handled = await handler.handle_callback(
        {
            "id": "cb-mute-1",
            "data": f"m:{ALERT_A[:32]}",
            "message": {"chat": {"id": 1234}, "message_id": 88},
        }
    )

    assert handled is True
    assert len(storage.mutes) == 1
    mute = storage.mutes[0]
    assert mute.rule_key == "ospf-neighbor-flap"
    assert mute.muted_by == "telegram:1234"
    delta_minutes = (mute.muted_until - before).total_seconds() / 60
    assert 59.0 <= delta_minutes <= 61.0
    assert gateway.answers == [("cb-mute-1", "Rule muted for 60 minutes")]
    assert len(gateway.edited) == 1
    assert "muted for 1h" in gateway.edited[0][2]
    assert len(storage.deliveries) == 1
    assert storage.deliveries[0].direction == "inbound"
    assert storage.deliveries[0].action == "mute"
    assert storage.deliveries[0].alert_id == ALERT_A


@pytest.mark.asyncio
async def test_unauthorized_chat_is_rejected_fail_closed_without_pg_mutation(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    storage = InMemoryAlertStorage()
    storage.alerts[ALERT_A] = _alert_record(ALERT_A)
    gateway = FakeGateway()
    db = _sqlite_db(tmp_path)
    handler = BotCommandHandler(_settings(tmp_path), db, gateway, alert_storage=storage)  # type: ignore[arg-type]

    with caplog.at_level(logging.WARNING):
        msg_ok = await handler.handle_message(
            {"chat": {"id": 9999}, "text": f"/ack {ALERT_A[:12]}"}
        )
        cb_ack_ok = await handler.handle_callback(
            {
                "id": "cb-unauth-1",
                "data": f"a:{ALERT_A[:32]}",
                "message": {"chat": {"id": 9999}, "message_id": 1},
            }
        )
        cb_mute_ok = await handler.handle_callback(
            {
                "id": "cb-unauth-2",
                "data": f"m:{ALERT_A[:32]}",
                "message": {"chat": {"id": 9999}, "message_id": 1},
            }
        )

    assert msg_ok is False
    assert cb_ack_ok is False
    assert cb_mute_ok is False
    assert storage.ack_calls == []
    assert storage.alerts[ALERT_A].status == AlertLifecycleStatus.NEW
    assert storage.mutes == []
    assert storage.deliveries == []
    assert gateway.sent == []
    assert gateway.edited == []
    assert gateway.answers == []
    assert FAKE_TOKEN not in caplog.text


@pytest.mark.asyncio
async def test_operator_outbox_syncs_ack_and_resolve_and_handles_telegram_errors(
    tmp_path: Path,
) -> None:
    storage = InMemoryAlertStorage()
    storage.alerts[ALERT_A] = _alert_record(
        ALERT_A,
        status=AlertLifecycleStatus.ACKNOWLEDGED,
        acknowledged_by="soc-lead",
        acknowledged_at=NOW + timedelta(minutes=3),
        status_changed_by="soc-lead",
        status_changed_at=NOW + timedelta(minutes=3),
        note="Investigating SSH host",
    )
    storage.alerts[ALERT_B] = _alert_record(
        ALERT_B,
        status=AlertLifecycleStatus.RESOLVED,
        status_changed_by="admin",
        status_changed_at=NOW + timedelta(minutes=5),
    )
    storage.message_state[(ALERT_A, 1234)] = 901
    storage.message_state[(ALERT_B, 1234)] = 902
    storage.outbox = [
        TelegramSyncOutboxItem(
            id=1,
            aggregate_id=ALERT_A,
            status=AlertLifecycleStatus.ACKNOWLEDGED,
            actor="soc-lead",
            note="Investigating SSH host",
            created_at=NOW,
            attempts=1,
        ),
        TelegramSyncOutboxItem(
            id=2,
            aggregate_id=ALERT_B,
            status=AlertLifecycleStatus.RESOLVED,
            actor="admin",
            note=None,
            created_at=NOW,
            attempts=1,
        ),
    ]
    gateway = FakeGateway()
    worker = AggregatedNotificationWorker(_settings(tmp_path), storage, gateway)  # type: ignore[arg-type]

    # run_once triggers sync_operator_updates automatically alongside claim_notifications
    await worker.run_once(NOW)

    assert len(gateway.edited) == 2
    ack_edit = gateway.edited[0]
    assert ack_edit[1] == 901
    assert "Acknowledged by soc-lead" in ack_edit[2]
    assert "UTC+07:00" in ack_edit[2]
    assert "Investigating SSH host" in ack_edit[2]
    assert ack_edit[3] is not None
    assert not any(
        btn.get("callback_data", "").startswith("a:")
        for row in ack_edit[3]["inline_keyboard"]
        for btn in row
    )

    res_edit = gateway.edited[1]
    assert res_edit[1] == 902
    assert "Resolved by admin" in res_edit[2]
    assert "UTC+07:00" in res_edit[2]
    assert storage.processed_outbox == [(1, None), (2, None)]
    assert [d.action for d in storage.deliveries] == ["sync_edit", "sync_edit"]
    assert all(d.status == "sent" for d in storage.deliveries)

    # Permanent error (deleted/unchanged card) marks outbox processed & skips without crashing
    storage.outbox = [
        TelegramSyncOutboxItem(
            id=3,
            aggregate_id=ALERT_A,
            status=AlertLifecycleStatus.ACKNOWLEDGED,
            actor="soc-lead",
            note=None,
            created_at=NOW,
            attempts=1,
        )
    ]
    gateway.edit_error = PermanentTelegramError(
        f"Bad Request: message to edit not found via https://api.telegram.org/bot{FAKE_TOKEN}"
    )
    assert await worker.sync_operator_updates() == 1
    assert storage.processed_outbox[-1] == (3, None)
    assert storage.deliveries[-1].status == "skipped"
    assert FAKE_TOKEN not in (storage.deliveries[-1].error or "")
    assert "bot<redacted>" in (storage.deliveries[-1].error or "")

    # Transient error keeps outbox pending with redacted last_error without crashing loop
    storage.outbox = [
        TelegramSyncOutboxItem(
            id=4,
            aggregate_id=ALERT_A,
            status=AlertLifecycleStatus.ACKNOWLEDGED,
            actor="soc-lead",
            note=None,
            created_at=NOW,
            attempts=1,
        )
    ]
    gateway.edit_error = RuntimeError(f"timeout calling bot{FAKE_TOKEN}")
    assert await worker.sync_operator_updates() == 0
    assert storage.processed_outbox[-1][0] == 4
    assert storage.processed_outbox[-1][1] is not None
    assert FAKE_TOKEN not in (storage.processed_outbox[-1][1] or "")
    assert storage.deliveries[-1].status == "failed"


@pytest.mark.asyncio
async def test_deliver_single_and_batch_notify_record_deliveries_and_message_state(
    tmp_path: Path,
) -> None:
    storage = InMemoryAlertStorage()
    storage.alerts[ALERT_A] = _alert_record(ALERT_A)
    storage.claimed_batches = [[storage.alerts[ALERT_A]]]
    gateway = FakeGateway()
    worker = AggregatedNotificationWorker(
        _settings(tmp_path, allowed_chat_ids={1234, 5678}),
        storage,  # type: ignore[arg-type]
        gateway,
    )

    assert await worker.run_once(NOW) == 1
    assert len(gateway.sent) == 2
    assert storage.message_state[(ALERT_A, 1234)] == 501
    assert storage.message_state[(ALERT_A, 5678)] == 502
    assert [d.action for d in storage.deliveries] == ["notify", "notify"]
    assert all(d.status == "sent" for d in storage.deliveries)

    # Missing alert returns None cleanly
    assert await worker.deliver_single("f" * 64, initiated_by="analyst") is None

    # Existing alert updates tracked cards via manual_notify
    summary = await worker.deliver_single(ALERT_A, initiated_by="analyst")
    assert summary is not None
    assert summary.sent == 2
    assert summary.failed == 0
    assert len(gateway.edited) == 2
    assert [d.action for d in storage.deliveries[-2:]] == ["manual_notify", "manual_notify"]


@pytest.mark.asyncio
async def test_disabled_settings_and_rate_limit_pause_auto_delivery_and_fallback(
    tmp_path: Path,
) -> None:
    storage = InMemoryAlertStorage()
    storage.alerts[ALERT_A] = _alert_record(ALERT_A)
    storage.alerts[ALERT_B] = _alert_record(ALERT_B)
    storage.claimed_batches = [[storage.alerts[ALERT_A], storage.alerts[ALERT_B]]]
    storage.settings = TelegramSettingsRecord(
        enabled=False,
        min_severity=EventSeverity.CRITICAL,
        rate_limit=1,
        rate_window_seconds=60,
        timezone="Asia/Ho_Chi_Minh",
        updated_at=NOW,
    )
    gateway = FakeGateway()
    worker = AggregatedNotificationWorker(_settings(tmp_path), storage, gateway)  # type: ignore[arg-type]

    # Disabled pauses auto-delivery without claiming
    assert await worker.run_once(NOW) == 0
    assert storage.claim_calls == []
    assert gateway.sent == []

    # Enable with rate_limit=1: first alert sends, second alert is rate_limited
    storage.settings = TelegramSettingsRecord(
        enabled=True,
        min_severity=EventSeverity.HIGH,
        rate_limit=1,
        rate_window_seconds=60,
        timezone="Asia/Ho_Chi_Minh",
        updated_at=NOW,
    )
    claimed_count = await worker.run_once(NOW)
    assert claimed_count == 2
    assert len(gateway.sent) == 1
    assert storage.deliveries[0].status == "sent"
    assert storage.deliveries[1].status == "rate_limited"

    # StorageUnavailableError on get_telegram_settings gracefully falls back to Settings defaults
    storage.settings_error = StorageUnavailableError("pg temporarily down")
    storage.claimed_batches = [[storage.alerts[ALERT_A]]]
    assert await worker.run_once(NOW) == 1
    assert storage.claim_calls[-1] == EventSeverity.HIGH


@pytest.mark.asyncio
async def test_pg_commands_and_unavailable_fallback_to_sqlite(tmp_path: Path) -> None:
    storage = InMemoryAlertStorage()
    storage.alerts[ALERT_A] = _alert_record(ALERT_A, rule_id="100210", count=4)
    storage.source_ips[ALERT_A] = ("203.0.113.10",)
    gateway = FakeGateway()
    db = _sqlite_db(tmp_path)
    pg_handler = BotCommandHandler(_settings(tmp_path), db, gateway, alert_storage=storage)  # type: ignore[arg-type]

    status_text = await pg_handler.command("/status", [], 1234)
    assert "operational" in status_text
    assert "ready" in status_text

    last_text = await pg_handler.command("/last", ["5"], 1234)
    assert ALERT_A[:12] in last_text

    top_text = await pg_handler.command("/top_sources", [], 1234)
    assert "203.0.113.10" in top_text

    stats_text = await pg_handler.command("/stats", [], 1234)
    assert "Total (24h): 1" in stats_text

    mute_text = await pg_handler.command("/mute", ["100210", "15"], 1234)
    assert "muted for 15 minutes" in mute_text
    assert len(storage.mutes) == 1

    unmute_text = await pg_handler.command("/unmute", ["100210"], 1234)
    assert "unmuted" in unmute_text
    assert storage.mutes == []

    ack_text = await pg_handler.command("/ack", [ALERT_A[:12]], 1234)
    assert ack_text == "Alert acknowledged."
    assert storage.alerts[ALERT_A].status == AlertLifecycleStatus.ACKNOWLEDGED

    # UnavailableAlertStorage cleanly falls back to SQLite
    sqlite_handler = BotCommandHandler(
        _settings(tmp_path),
        db,
        gateway,
        alert_storage=UnavailableAlertStorage(),
    )
    fallback_mute = await sqlite_handler.command("/mute", ["100210", "10"], 1234)
    assert "muted for 10 minutes" in fallback_mute
    assert db.is_rule_muted("100210") is True


def test_redact_telegram_token_strips_bot_url_and_raw_token() -> None:
    msg = f"POST https://api.telegram.org/bot{FAKE_TOKEN}/editMessageText failed ({FAKE_TOKEN})"
    cleaned = redact_telegram_token(msg, FAKE_TOKEN)
    assert FAKE_TOKEN not in cleaned
    assert "bot<redacted>" in cleaned
