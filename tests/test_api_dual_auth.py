from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from app.config import BASE_DIR, Settings
from app.main import create_app
from app.schemas.api import AlertLifecycleStatus, AlertRecord
from app.schemas.backend import Principal, Role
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
from app.web.auth import hash_password

NOW = datetime(2026, 12, 13, 12, 0, tzinfo=UTC)
ALERT_A = "a" * 64
SERVICE_TOKEN = "service-bridge-token-32-chars-minimum"


class _FakeLogs:
    async def push_event(self, event: Any) -> None:
        return None

    async def query_events(self, query: EventQuery) -> EventPage:
        return EventPage((), None)

    async def ready(self) -> bool:
        return True


class _FakeSender:
    async def send_message(
        self, chat_id: int, text: str, reply_markup: dict[str, Any] | None = None
    ) -> int:
        return 101

    async def edit_message(
        self,
        chat_id: int,
        message_id: int,
        text: str,
        reply_markup: dict[str, Any] | None = None,
    ) -> None:
        return None


class _FakeAlerts:
    def __init__(self) -> None:
        self.alert = AlertRecord(
            aggregate_id=ALERT_A,
            rule_id="ssh-bruteforce",
            event_family="auth_bruteforce",
            device_name="R1",
            interface_name="ether3",
            event_types=(EventType.LOGIN_FAILURE,),
            window_start=NOW - timedelta(minutes=1),
            window_end=NOW,
            count=5,
            first_seen=NOW - timedelta(minutes=1),
            last_seen=NOW,
            severity=EventSeverity.HIGH,
            status=AlertLifecycleStatus.NEW,
            status_changed_at=NOW,
            created_at=NOW - timedelta(minutes=1),
            updated_at=NOW,
        )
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
        self._next_mute_id = 1

    def migrate(self) -> None:
        return None

    def ready(self) -> bool:
        return True

    def query_alerts(self, query: AlertQuery) -> AlertPage:
        return AlertPage((self.alert,), 1)

    def get_alert(self, aggregate_id: str) -> AlertRecord | None:
        return self.alert if aggregate_id == ALERT_A else None

    def acknowledge(
        self, aggregate_id: str, actor: str, note: str | None = None
    ) -> AlertRecord | None:
        if aggregate_id != ALERT_A:
            return None
        self.alert = self.alert.model_copy(
            update={
                "status": AlertLifecycleStatus.ACKNOWLEDGED,
                "acknowledged_by": actor,
                "acknowledged_at": datetime.now(UTC),
                "note": note,
            }
        )
        return self.alert

    def update_status(
        self,
        aggregate_id: str,
        status_value: str,
        actor: str,
        note: str | None = None,
    ) -> AlertRecord | None:
        if aggregate_id != ALERT_A:
            return None
        self.alert = self.alert.model_copy(
            update={
                "status": AlertLifecycleStatus(status_value),
                "status_changed_by": actor,
                "note": note,
            }
        )
        return self.alert

    def get_telegram_message_id(self, aggregate_id: str, chat_id: int) -> int | None:
        return None

    def save_telegram_message_id(self, aggregate_id: str, chat_id: int, message_id: int) -> None:
        return None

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
        return tuple(self.mutes)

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
            muted_by=muted_by,
            muted_until=muted_until,
            created_at=datetime.now(UTC),
            target=target,
            reason=reason,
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
        return TelegramDeliveryLog(
            id=1,
            alert_id=alert_id,
            chat_id=str(chat_id),
            direction=direction,
            action=action,
            status=status,
            message_id=message_id,
            error=error,
            created_at=created_at or datetime.now(UTC),
        )

    def list_telegram_deliveries(
        self,
        limit: int = 50,
        status: str | None = None,
        alert_id: str | None = None,
    ) -> tuple[TelegramDeliveryLog, ...]:
        return ()

    def get_telegram_delivery_stats(self, since: datetime | None = None) -> TelegramDeliveryStats:
        return TelegramDeliveryStats(total=0, sent=0, failed=0, skipped=0, last_delivery_at=None)


def _build_client(tmp_path: Path, *, service_token: str = SERVICE_TOKEN) -> TestClient:
    settings = Settings(
        database_path=tmp_path / "dual-auth.db",
        severity_config=BASE_DIR / "config" / "severity_map.yaml",
        rules_catalog=BASE_DIR / "config" / "rules_catalog.yaml",
        admin_username="admin",
        admin_password_hash=hash_password("test-password", iterations=10_000),
        session_secret="test-session-secret-with-enough-entropy",
        api_bearer_token=service_token,
        telegram_bot_token="123456789:AAFakeSecretTokenValueForDualAuthTests",
        allowed_chat_ids={999881234},
        app_url="https://nem.vnpt-lab.local",
    )
    app = create_app(
        settings,
        log_storage=_FakeLogs(),
        alert_storage=_FakeAlerts(),
        telegram_sender=_FakeSender(),
    )
    tokens = {
        "admin-tok": Principal(username="ops-admin", role=Role.ADMIN),
        "analyst-tok": Principal(username="ops-analyst", role=Role.ANALYST),
        "viewer-tok": Principal(username="ops-viewer", role=Role.VIEWER),
    }
    app.state.verify_bearer_token = tokens.get
    return TestClient(app, follow_redirects=False)


def _login_session(client: TestClient) -> str:
    page = client.get("/login")
    token = page.text.split('name="csrf" value="', 1)[1].split('"', 1)[0]
    resp = client.post(
        "/login",
        data={"username": "admin", "password": "test-password", "csrf": token},
    )
    assert resp.status_code == 303
    dash = client.get("/dashboard")
    return dash.text.split('name="csrf" value="', 1)[1].split('"', 1)[0]


def test_service_bearer_token_authenticates_without_csrf_and_rejects_bad_token(
    tmp_path: Path,
) -> None:
    with _build_client(tmp_path) as client:
        ok = client.post(
            f"/api/v1/alerts/{ALERT_A}/acknowledge",
            headers={"Authorization": f"Bearer {SERVICE_TOKEN}"},
            json={"note": "upstream bridge ack"},
        )
        assert ok.status_code == 200
        assert ok.json()["acknowledged_by"] == "admin"

        bad = client.post(
            f"/api/v1/alerts/{ALERT_A}/acknowledge",
            headers={"Authorization": "Bearer wrong-token"},
            json={"note": "should fail"},
        )
        assert bad.status_code == 401
        assert bad.headers["www-authenticate"] == "Bearer"


def test_bearer_rbac_enforced_across_telegram_and_alert_mutations(tmp_path: Path) -> None:
    with _build_client(tmp_path) as client:
        # Analyst can mutate Telegram & Alerts without X-CSRF-Token
        analyst_hdr = {"Authorization": "Bearer analyst-tok"}
        assert client.get("/api/v1/telegram/status", headers=analyst_hdr).status_code == 200
        patch_resp = client.patch(
            "/api/v1/telegram/settings",
            headers=analyst_hdr,
            json={"enabled": False},
        )
        assert patch_resp.status_code == 200
        assert patch_resp.json()["enabled"] is False

        mute_resp = client.post(
            "/api/v1/telegram/mutes",
            headers=analyst_hdr,
            json={"rule_key": "ssh-bruteforce", "duration_minutes": 15},
        )
        assert mute_resp.status_code == 201
        mute_id = mute_resp.json()["id"]
        assert (
            client.delete(f"/api/v1/telegram/mutes/{mute_id}", headers=analyst_hdr).status_code
            == 200
        )

        # Viewer can read Telegram status/mutes/deliveries, but is denied 403 on all mutations
        viewer_hdr = {"Authorization": "Bearer viewer-tok"}
        assert client.get("/api/v1/telegram/status", headers=viewer_hdr).status_code == 200
        assert client.get("/api/v1/telegram/mutes", headers=viewer_hdr).status_code == 200
        assert client.get("/api/v1/telegram/deliveries", headers=viewer_hdr).status_code == 200

        denied = [
            ("PATCH", "/api/v1/telegram/settings", {"enabled": True}),
            ("POST", "/api/v1/telegram/test", {}),
            ("POST", f"/api/v1/telegram/alerts/{ALERT_A}/notify", None),
            ("POST", "/api/v1/telegram/mutes", {"rule_key": "x", "duration_minutes": 5}),
            ("DELETE", "/api/v1/telegram/mutes/1", None),
            ("POST", f"/api/v1/alerts/{ALERT_A}/acknowledge", {"note": "denied"}),
            ("PATCH", f"/api/v1/alerts/{ALERT_A}/status", {"status": "resolved"}),
        ]
        for method, path, body in denied:
            resp = client.request(method, path, headers=viewer_hdr, json=body)
            assert resp.status_code == 403, f"Expected 403 for viewer on {method} {path}"


def test_invalid_bearer_fails_closed_even_with_valid_session_and_csrf(tmp_path: Path) -> None:
    with _build_client(tmp_path) as client:
        csrf = _login_session(client)

        # Session + CSRF alone works
        ok_session = client.patch(
            "/api/v1/telegram/settings",
            headers={"X-CSRF-Token": csrf},
            json={"enabled": True},
        )
        assert ok_session.status_code == 200

        # Session without CSRF fails 403
        no_csrf = client.patch("/api/v1/telegram/settings", json={"enabled": False})
        assert no_csrf.status_code == 403

        # Invalid Bearer MUST fail 401 even when valid session cookie + CSRF token are present
        fail_closed = client.patch(
            "/api/v1/telegram/settings",
            headers={"Authorization": "Bearer invalid-token", "X-CSRF-Token": csrf},
            json={"enabled": False},
        )
        assert fail_closed.status_code == 401
        assert fail_closed.headers["www-authenticate"] == "Bearer"
