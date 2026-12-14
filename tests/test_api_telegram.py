from __future__ import annotations

import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import ModuleType
from typing import Any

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
            raise AssertionError("psycopg.connect must not be called in unit tests")

        fake_psycopg.Error = _PsycopgError  # type: ignore[attr-defined]
        fake_psycopg.OperationalError = _OperationalError  # type: ignore[attr-defined]
        fake_psycopg.connect = _unmocked_connect  # type: ignore[attr-defined]

        fake_rows = ModuleType("psycopg.rows")
        fake_rows.dict_row = object()  # type: ignore[attr-defined]

        sys.modules["psycopg"] = fake_psycopg
        sys.modules["psycopg.rows"] = fake_rows

from fastapi.testclient import TestClient

from app.bot.telegram import PermanentTelegramError
from app.config import BASE_DIR, Settings
from app.main import create_app
from app.schemas.api import AlertLifecycleStatus, AlertRecord
from app.schemas.event import EventSeverity, EventType
from app.storage.base import (
    AlertPage,
    AlertQuery,
    EventPage,
    EventQuery,
    TelegramDeliveryLog,
    TelegramDeliveryStats,
    TelegramRuleMute,
    TelegramSettingsRecord,
)
from app.storage.unavailable import UnavailableAlertStorage
from app.web.auth import hash_password

NOW = datetime(2026, 12, 13, 12, 0, tzinfo=UTC)
ALERT_A = "a" * 64
ALERT_MISSING = "f" * 64
FAKE_TOKEN = "123456789:AAFakeSecretTokenValueForApiTests"
CHAT_PERSONAL = 999881234
CHAT_GROUP = -1009998887890


def _alert(aggregate_id: str = ALERT_A) -> AlertRecord:
    return AlertRecord(
        aggregate_id=aggregate_id,
        rule_id="ssh-bruteforce",
        event_family="auth_bruteforce",
        device_name="core-fw-01",
        interface_name="Gi0/1",
        event_types=(EventType.LOGIN_FAILURE,),
        window_start=NOW - timedelta(minutes=1),
        window_end=NOW,
        count=7,
        first_seen=NOW - timedelta(minutes=1),
        last_seen=NOW,
        severity=EventSeverity.HIGH,
        status=AlertLifecycleStatus.NEW,
        status_changed_at=NOW,
        created_at=NOW - timedelta(minutes=1),
        updated_at=NOW,
    )


class FakeLogStorage:
    async def push_event(self, event: Any) -> None:
        return None

    async def query_events(self, query: EventQuery) -> EventPage:
        return EventPage((), None)

    async def ready(self) -> bool:
        return True


class FakeTelegramSender:
    def __init__(self) -> None:
        self.sent: list[tuple[int, str, dict[str, Any] | None]] = []
        self.edited: list[tuple[int, int, str, dict[str, Any] | None]] = []
        self.send_error: Exception | None = None
        self.edit_error: Exception | None = None
        self.next_message_id = 700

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


class FakeControlPlaneStorage:
    def __init__(self) -> None:
        self.alerts: dict[str, AlertRecord] = {ALERT_A: _alert()}
        self.message_state: dict[tuple[str, int], int] = {}
        self.tg_settings = TelegramSettingsRecord(
            enabled=True,
            min_severity=EventSeverity.HIGH,
            rate_limit=20,
            rate_window_seconds=60,
            timezone="Asia/Ho_Chi_Minh",
            updated_at=NOW,
            updated_by="system",
        )
        self.mutes: list[TelegramRuleMute] = []
        self.deliveries: list[TelegramDeliveryLog] = []
        self._next_mute_id = 1
        self._next_delivery_id = 1

    def migrate(self) -> None:
        return None

    def ready(self) -> bool:
        return True

    def query_alerts(self, query: AlertQuery) -> AlertPage:
        return AlertPage(tuple(self.alerts.values()), len(self.alerts))

    def get_alert(self, aggregate_id: str) -> AlertRecord | None:
        return self.alerts.get(aggregate_id)

    def get_telegram_message_id(self, aggregate_id: str, chat_id: int) -> int | None:
        return self.message_state.get((aggregate_id, chat_id))

    def save_telegram_message_id(self, aggregate_id: str, chat_id: int, message_id: int) -> None:
        self.message_state[(aggregate_id, chat_id)] = message_id

    def get_telegram_settings(self) -> TelegramSettingsRecord:
        return self.tg_settings

    def update_telegram_settings(
        self,
        enabled: bool | None = None,
        min_severity: EventSeverity | str | None = None,
        rate_limit: int | None = None,
        rate_window_seconds: int | None = None,
        timezone: str | None = None,
        updated_by: str | None = None,
    ) -> TelegramSettingsRecord:
        self.tg_settings = TelegramSettingsRecord(
            enabled=self.tg_settings.enabled if enabled is None else enabled,
            min_severity=(
                self.tg_settings.min_severity
                if min_severity is None
                else EventSeverity(min_severity)
            ),
            rate_limit=self.tg_settings.rate_limit if rate_limit is None else rate_limit,
            rate_window_seconds=(
                self.tg_settings.rate_window_seconds
                if rate_window_seconds is None
                else rate_window_seconds
            ),
            timezone=self.tg_settings.timezone if timezone is None else timezone,
            updated_at=datetime.now(UTC),
            updated_by=updated_by or self.tg_settings.updated_by,
        )
        return self.tg_settings

    def list_telegram_mutes(
        self, active_only: bool = True, now: datetime | None = None
    ) -> tuple[TelegramRuleMute, ...]:
        check_now = now or datetime.now(UTC)
        if not active_only:
            return tuple(self.mutes)
        return tuple(mute for mute in self.mutes if mute.muted_until > check_now)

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
            created_at=datetime.now(UTC),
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
            created_at=created_at or datetime.now(UTC),
        )
        self._next_delivery_id += 1
        self.deliveries.append(log)
        return log

    def list_telegram_deliveries(
        self,
        limit: int = 50,
        status: str | None = None,
        alert_id: str | None = None,
    ) -> tuple[TelegramDeliveryLog, ...]:
        rows = list(reversed(self.deliveries))
        if status is not None:
            rows = [row for row in rows if row.status == status]
        if alert_id is not None:
            rows = [row for row in rows if row.alert_id == alert_id]
        return tuple(rows[:limit])

    def get_telegram_delivery_stats(self, since: datetime | None = None) -> TelegramDeliveryStats:
        rows = self.deliveries
        if since is not None:
            rows = [row for row in rows if row.created_at >= since]
        return TelegramDeliveryStats(
            total=len(rows),
            sent=sum(1 for r in rows if r.status in {"sent", "delivered"}),
            failed=sum(1 for r in rows if r.status in {"failed", "error"}),
            skipped=sum(1 for r in rows if r.status in {"skipped", "rate_limited"}),
            last_delivery_at=rows[-1].created_at if rows else None,
        )


def _client(
    tmp_path: Path,
    *,
    alert_storage: Any | None = None,
    sender: Any | None = None,
    token: str = FAKE_TOKEN,
    allowed_chat_ids: set[int] | None = None,
) -> tuple[TestClient, Any, FakeTelegramSender | None]:
    alerts = alert_storage if alert_storage is not None else FakeControlPlaneStorage()
    chat_ids = {CHAT_PERSONAL, CHAT_GROUP} if allowed_chat_ids is None else allowed_chat_ids
    settings = Settings(
        database_path=tmp_path / "telegram-api.db",
        severity_config=BASE_DIR / "config" / "severity.yaml",
        rules_catalog=BASE_DIR / "config" / "rules_catalog.yaml",
        admin_username="admin",
        admin_password_hash=hash_password("test-password", iterations=10_000),
        session_secret="test-session-secret-with-enough-entropy",
        telegram_bot_token=token,
        allowed_chat_ids=chat_ids,
        app_url="https://nem.example.com",
    )
    app = create_app(
        settings,
        log_storage=FakeLogStorage(),
        alert_storage=alerts,
        telegram_sender=sender,
    )
    return TestClient(app, follow_redirects=False), alerts, sender


def _login(client: TestClient) -> str:
    page = client.get("/login")
    token = page.text.split('name="csrf" value="', 1)[1].split('"', 1)[0]
    response = client.post(
        "/login",
        data={"username": "admin", "password": "test-password", "csrf": token},
    )
    assert response.status_code == 303
    dashboard = client.get("/dashboard")
    return dashboard.text.split('name="csrf" value="', 1)[1].split('"', 1)[0]


def test_telegram_endpoints_require_session_and_csrf(tmp_path: Path) -> None:
    sender = FakeTelegramSender()
    client, _, _ = _client(tmp_path, sender=sender)
    endpoints: list[tuple[str, str, dict[str, Any] | None]] = [
        ("GET", "/api/v1/telegram/status", None),
        ("PATCH", "/api/v1/telegram/settings", {"enabled": False}),
        ("POST", "/api/v1/telegram/test", {}),
        ("POST", f"/api/v1/telegram/alerts/{ALERT_A}/notify", None),
        ("GET", "/api/v1/telegram/mutes", None),
        ("POST", "/api/v1/telegram/mutes", {"rule_key": "ssh-bruteforce", "duration_minutes": 15}),
        ("DELETE", "/api/v1/telegram/mutes/1", None),
        ("GET", "/api/v1/telegram/deliveries", None),
    ]
    with client:
        for method, path, body in endpoints:
            unauth = client.request(method, path, json=body)
            assert unauth.status_code == 401, f"{method} {path}"
            assert unauth.headers["www-authenticate"] == "Session"

        csrf = _login(client)
        for method, path, body in endpoints:
            if method == "GET":
                continue
            no_csrf = client.request(method, path, json=body)
            assert no_csrf.status_code == 403, f"missing csrf {method} {path}"
            bad_csrf = client.request(method, path, json=body, headers={"X-CSRF-Token": "wrong"})
            assert bad_csrf.status_code == 403, f"bad csrf {method} {path}"
        assert csrf


def test_telegram_status_masks_chat_ids_and_reflects_unconfigured_or_unavailable(
    tmp_path: Path,
) -> None:
    sender = FakeTelegramSender()
    client, storage, _ = _client(tmp_path, sender=sender)
    storage.record_telegram_delivery(CHAT_PERSONAL, "sent", alert_id=ALERT_A, message_id=101)
    storage.create_telegram_mute("ssh-bruteforce", "admin", datetime.now(UTC) + timedelta(hours=1))

    with client:
        _login(client)
        resp = client.get("/api/v1/telegram/status")

    assert resp.status_code == 200
    data = resp.json()
    assert data["enabled"] is True
    assert data["mode"] == "live"
    assert data["configured"] is True
    assert data["bot_username"] is None
    assert data["allowed_chat_count"] == 2
    assert data["allowed_chat_ids_masked"] == ["-100***7890", "***1234"]
    assert data["min_severity"] == "high"
    assert data["rate_limit"] == 20
    assert data["rate_window_seconds"] == 60
    assert data["timezone"] == "Asia/Ho_Chi_Minh"
    assert data["poll_active"] is True
    assert data["last_delivery_at"] is not None
    assert data["last_error"] is None
    assert data["stats"] == {"sent_24h": 1, "failed_24h": 0, "active_mutes": 1}
    assert FAKE_TOKEN not in resp.text
    assert str(CHAT_PERSONAL) not in resp.text
    assert str(CHAT_GROUP) not in resp.text

    unconf_client, _, _ = _client(tmp_path, token="", allowed_chat_ids=set())
    with unconf_client:
        _login(unconf_client)
        unconf_resp = unconf_client.get("/api/v1/telegram/status")
    assert unconf_resp.status_code == 200
    assert unconf_resp.json()["configured"] is False
    assert unconf_resp.json()["mode"] == "unconfigured"
    assert unconf_resp.json()["poll_active"] is False

    unavail_client, _, _ = _client(tmp_path, alert_storage=UnavailableAlertStorage())
    with unavail_client:
        _login(unavail_client)
        unavail_resp = unavail_client.get("/api/v1/telegram/status")
    assert unavail_resp.status_code == 200
    assert unavail_resp.json()["last_error"] == "PostgreSQL is unavailable"


def test_telegram_settings_update_and_validation(tmp_path: Path) -> None:
    client, storage, _ = _client(tmp_path, sender=FakeTelegramSender())
    with client:
        csrf = _login(client)
        headers = {"X-CSRF-Token": csrf}

        for invalid_payload in (
            {"bot_token": "should-be-forbidden"},
            {"allowed_chat_ids": [12345]},
            {"min_severity": "urgent"},
            {"rate_limit": 0},
            {"rate_limit": 1001},
            {"rate_window_seconds": 0},
            {"rate_window_seconds": 3601},
            {"timezone": "   "},
            {"timezone": "Invalid/Timezone_Does_Not_Exist"},
        ):
            bad = client.patch("/api/v1/telegram/settings", json=invalid_payload, headers=headers)
            assert bad.status_code == 422, invalid_payload

        updated = client.patch(
            "/api/v1/telegram/settings",
            json={
                "enabled": False,
                "min_severity": "critical",
                "rate_limit": 50,
                "rate_window_seconds": 120,
                "timezone": "UTC",
            },
            headers=headers,
        )

    assert updated.status_code == 200
    payload = updated.json()
    assert payload["enabled"] is False
    assert payload["mode"] == "paused"
    assert payload["poll_active"] is False
    assert payload["min_severity"] == "critical"
    assert payload["rate_limit"] == 50
    assert payload["rate_window_seconds"] == 120
    assert payload["timezone"] == "UTC"
    assert storage.tg_settings.updated_by == "admin"

    unavail_client, _, _ = _client(tmp_path, alert_storage=UnavailableAlertStorage())
    with unavail_client:
        csrf = _login(unavail_client)
        err = unavail_client.patch(
            "/api/v1/telegram/settings",
            json={"enabled": False},
            headers={"X-CSRF-Token": csrf},
        )
    assert err.status_code == 503


def test_telegram_test_send_masks_redacts_and_validates_chat_id(tmp_path: Path) -> None:
    sender = FakeTelegramSender()
    client, storage, _ = _client(tmp_path, sender=sender)
    with client:
        csrf = _login(client)
        headers = {"X-CSRF-Token": csrf}

        # Rejects unlisted chat_id fail-closed
        rejected = client.post(
            "/api/v1/telegram/test",
            json={"chat_id": 111222333, "message": "probe"},
            headers=headers,
        )
        assert rejected.status_code == 403
        assert sender.sent == []

        # Rejects non-integer chat_id
        bad_id = client.post(
            "/api/v1/telegram/test",
            json={"chat_id": "not-an-int"},
            headers=headers,
        )
        assert bad_id.status_code == 422

        # Sends to specific allowed chat_id (passed as string) and masks output
        ok = client.post(
            "/api/v1/telegram/test",
            json={"chat_id": str(CHAT_GROUP), "message": "Check <ok>"},
            headers=headers,
        )
        assert ok.status_code == 200
        ok_data = ok.json()
        assert ok_data["status"] == "sent"
        assert ok_data["mode"] == "live"
        assert ok_data["action"] == "test"
        assert ok_data["chat_id_masked"] == "-100***7890"
        assert ok_data["message_id"] == 701
        assert ok_data["error"] is None
        assert str(CHAT_GROUP) not in ok.text
        assert "Check &lt;ok&gt;" in sender.sent[0][1]

        # Simulated transport error containing bot<token> is redacted in response and DB log
        sender.send_error = RuntimeError(
            f"POST https://api.telegram.org/bot{FAKE_TOKEN}/sendMessage failed ({FAKE_TOKEN})"
        )
        failed = client.post("/api/v1/telegram/test", json={}, headers=headers)
        assert failed.status_code == 200
        fail_data = failed.json()
        assert fail_data["status"] == "failed"
        assert fail_data["chat_id_masked"] == "-100***7890"
        assert FAKE_TOKEN not in failed.text
        assert "bot<redacted>" in (fail_data["error"] or "")
        assert FAKE_TOKEN not in (storage.deliveries[-1].error or "")

    # Unconfigured token without injected sender returns unconfigured failure without network I/O
    unconf_client, _, _ = _client(tmp_path, token="", allowed_chat_ids={CHAT_PERSONAL})
    with unconf_client:
        csrf = _login(unconf_client)
        unconf_resp = unconf_client.post(
            "/api/v1/telegram/test", json={}, headers={"X-CSRF-Token": csrf}
        )
    assert unconf_resp.status_code == 200
    assert unconf_resp.json()["status"] == "failed"
    assert unconf_resp.json()["mode"] == "unconfigured"

    # Empty allowed_chat_ids rejects omitted chat_id with 400
    no_chats_client, _, _ = _client(tmp_path, allowed_chat_ids=set())
    with no_chats_client:
        csrf = _login(no_chats_client)
        no_chats_resp = no_chats_client.post(
            "/api/v1/telegram/test", json={}, headers={"X-CSRF-Token": csrf}
        )
    assert no_chats_resp.status_code == 400


def test_telegram_manual_alert_notify_send_edit_and_errors(tmp_path: Path) -> None:
    sender = FakeTelegramSender()
    client, storage, _ = _client(tmp_path, sender=sender)
    with client:
        csrf = _login(client)
        headers = {"X-CSRF-Token": csrf}

        assert (
            client.post(
                f"/api/v1/telegram/alerts/{ALERT_MISSING}/notify", headers=headers
            ).status_code
            == 404
        )
        assert (
            client.post("/api/v1/telegram/alerts/invalid/notify", headers=headers).status_code
            == 422
        )

        # First notify sends new messages and saves telegram_message_state
        first = client.post(f"/api/v1/telegram/alerts/{ALERT_A}/notify", headers=headers)
        assert first.status_code == 200
        first_data = first.json()
        assert first_data["alert_id"] == ALERT_A
        assert len(first_data["deliveries"]) == 2
        assert [d["status"] for d in first_data["deliveries"]] == ["sent", "sent"]
        assert [d["action"] for d in first_data["deliveries"]] == [
            "manual_notify",
            "manual_notify",
        ]
        assert storage.message_state[(ALERT_A, CHAT_GROUP)] == 701
        assert storage.message_state[(ALERT_A, CHAT_PERSONAL)] == 702
        assert len(sender.sent) == 2
        assert sender.sent[0][2] is not None and "inline_keyboard" in sender.sent[0][2]

        # Second notify edits existing tracked cards
        second = client.post(f"/api/v1/telegram/alerts/{ALERT_A}/notify", headers=headers)
        assert second.status_code == 200
        assert len(sender.edited) == 2
        assert [d["message_id"] for d in second.json()["deliveries"]] == [701, 702]

        # PermanentTelegramError marks delivery as skipped with redacted error
        sender.edit_error = PermanentTelegramError(
            f"Bad Request on https://api.telegram.org/bot{FAKE_TOKEN}/editMessageText"
        )
        skipped = client.post(f"/api/v1/telegram/alerts/{ALERT_A}/notify", headers=headers)
        assert skipped.status_code == 200
        assert [d["status"] for d in skipped.json()["deliveries"]] == ["skipped", "skipped"]
        assert FAKE_TOKEN not in skipped.text

    unavail_client, _, _ = _client(tmp_path, alert_storage=UnavailableAlertStorage())
    with unavail_client:
        csrf = _login(unavail_client)
        assert (
            unavail_client.post(
                f"/api/v1/telegram/alerts/{ALERT_A}/notify",
                headers={"X-CSRF-Token": csrf},
            ).status_code
            == 503
        )


def test_telegram_mutes_crud_and_boundaries(tmp_path: Path) -> None:
    client, storage, _ = _client(tmp_path, sender=FakeTelegramSender())
    # Seed an already-expired mute to verify active_only filtering
    storage.create_telegram_mute(
        "expired-rule", "admin", datetime.now(UTC) - timedelta(minutes=5), reason="old"
    )
    with client:
        csrf = _login(client)
        headers = {"X-CSRF-Token": csrf}

        for invalid in (
            {"rule_key": "   ", "duration_minutes": 30},
            {"rule_key": "ssh-bruteforce", "duration_minutes": 0},
            {"rule_key": "ssh-bruteforce", "duration_minutes": 10081},
            {"rule_key": "ssh-bruteforce", "duration_minutes": 30, "unexpected": True},
        ):
            bad_mute = client.post("/api/v1/telegram/mutes", json=invalid, headers=headers)
            assert bad_mute.status_code == 422

        rule_mute = client.post(
            "/api/v1/telegram/mutes",
            json={"rule_key": "ssh-bruteforce", "duration_minutes": 1, "reason": "testing"},
            headers=headers,
        )
        target_mute = client.post(
            "/api/v1/telegram/mutes",
            json={
                "rule_key": "link-flap",
                "duration_minutes": 10080,
                "target": "core-sw-01",
                "reason": "maintenance window",
            },
            headers=headers,
        )
        assert rule_mute.status_code == 201
        assert rule_mute.json()["scope"] == "rule"
        assert rule_mute.json()["muted_by"] == "admin"
        assert target_mute.status_code == 201
        assert target_mute.json()["scope"] == "target"
        assert target_mute.json()["target"] == "core-sw-01"

        active_list = client.get("/api/v1/telegram/mutes")
        assert active_list.status_code == 200
        assert [item["rule_key"] for item in active_list.json()["items"]] == [
            "ssh-bruteforce",
            "link-flap",
        ]

        all_list = client.get("/api/v1/telegram/mutes", params={"active_only": False})
        assert all_list.status_code == 200
        assert len(all_list.json()["items"]) == 3

        mute_id = rule_mute.json()["id"]
        deleted = client.delete(f"/api/v1/telegram/mutes/{mute_id}", headers=headers)
        assert deleted.status_code == 200
        assert deleted.json() == {"deleted": True, "id": mute_id}
        missing_del = client.delete(f"/api/v1/telegram/mutes/{mute_id}", headers=headers)
        assert missing_del.status_code == 404


def test_telegram_deliveries_filtering_and_masking(tmp_path: Path) -> None:
    client, storage, _ = _client(tmp_path, sender=FakeTelegramSender())
    storage.record_telegram_delivery(
        CHAT_PERSONAL,
        "sent",
        alert_id=ALERT_A,
        direction="outbound",
        action="notify",
        message_id=10,
    )
    storage.record_telegram_delivery(
        CHAT_GROUP,
        "failed",
        alert_id=None,
        direction="outbound",
        action="test",
        error=f"https://api.telegram.org/bot{FAKE_TOKEN}/sendMessage timeout",
    )

    with client:
        _login(client)
        all_resp = client.get("/api/v1/telegram/deliveries?limit=50&status=&alert_id=")
        failed_resp = client.get("/api/v1/telegram/deliveries", params={"status": "failed"})
        alert_resp = client.get("/api/v1/telegram/deliveries", params={"alert_id": ALERT_A})

    assert all_resp.status_code == 200
    assert all_resp.json()["total"] == 2
    assert str(CHAT_PERSONAL) not in all_resp.text
    assert str(CHAT_GROUP) not in all_resp.text
    assert FAKE_TOKEN not in all_resp.text

    assert failed_resp.status_code == 200
    assert failed_resp.json()["total"] == 1
    assert failed_resp.json()["items"][0]["chat_id_masked"] == "-100***7890"
    assert "bot<redacted>" in (failed_resp.json()["items"][0]["error"] or "")

    assert alert_resp.status_code == 200
    assert alert_resp.json()["total"] == 1
    assert alert_resp.json()["items"][0]["alert_id"] == ALERT_A
    assert alert_resp.json()["items"][0]["chat_id_masked"] == "***1234"
