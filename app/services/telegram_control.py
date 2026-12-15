"""Web control-plane service for Telegram settings, mutes, deliveries and test sends."""

from __future__ import annotations

import asyncio
import html
import json
import logging
import urllib.error
import urllib.request
from datetime import UTC, datetime, timedelta
from typing import Any, Literal, Protocol

from app.bot.formatter import alert_view_from_record, format_alert
from app.bot.telegram import PermanentTelegramError, alert_keyboard, redact_telegram_token
from app.config import Settings
from app.schemas.api import (
    TelegramAlertNotifyResponse,
    TelegramDeliveryListResponse,
    TelegramDeliveryRecord,
    TelegramMuteCreateRequest,
    TelegramMuteDeleteResponse,
    TelegramMuteListResponse,
    TelegramMuteRecord,
    TelegramSettingsUpdate,
    TelegramStatusResponse,
    TelegramStatusStats,
    TelegramTestRequest,
)
from app.schemas.event import EventSeverity
from app.services.catalog import RulesCatalog
from app.storage.base import (
    AlertStateStorage,
    StorageUnavailableError,
    TelegramDeliveryLog,
    TelegramRuleMute,
    TelegramSettingsRecord,
)

LOGGER = logging.getLogger(__name__)


class TelegramChatNotAllowedError(PermissionError):
    """Raised when a target chat ID is outside ALLOWED_CHAT_IDS."""


class TelegramNoAllowedChatsError(ValueError):
    """Raised when no ALLOWED_CHAT_IDS are configured for delivery."""


class TelegramSender(Protocol):
    async def send_message(
        self, chat_id: int, text: str, reply_markup: dict[str, Any] | None = None
    ) -> int: ...

    async def edit_message(
        self,
        chat_id: int,
        message_id: int,
        text: str,
        reply_markup: dict[str, Any] | None = None,
    ) -> None: ...


class UrllibTelegramSender:
    """Minimal stdlib Telegram Bot API sender run via asyncio.to_thread."""

    def __init__(self, token: str, *, timeout_seconds: float = 10.0) -> None:
        self.token = token
        self.timeout_seconds = timeout_seconds

    def _call_sync(self, method: str, payload: dict[str, Any]) -> dict[str, Any]:
        url = f"https://api.telegram.org/bot{self.token}/{method}"
        body = json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            url,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
                data = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raw_detail = ""
            try:
                raw_detail = exc.read().decode("utf-8", errors="replace")
            except Exception:
                raw_detail = str(exc)
            message = redact_telegram_token(
                f"Telegram HTTP {exc.code}: {raw_detail or exc.reason}",
                self.token,
            )
            if method == "editMessageText" and "message is not modified" in message.lower():
                return {"ok": True}
            if exc.code in {400, 401, 403, 404}:
                raise PermanentTelegramError(message) from None
            raise RuntimeError(message) from None
        except Exception as exc:
            raise RuntimeError(redact_telegram_token(str(exc), self.token)) from None

        if not isinstance(data, dict) or not data.get("ok"):
            detail = redact_telegram_token(str(data), self.token)
            raise RuntimeError(f"Telegram API returned ok=false: {detail}")
        return data

    async def send_message(
        self, chat_id: int, text: str, reply_markup: dict[str, Any] | None = None
    ) -> int:
        payload: dict[str, Any] = {
            "chat_id": chat_id,
            "text": text,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }
        if reply_markup is not None:
            payload["reply_markup"] = reply_markup
        data = await asyncio.to_thread(self._call_sync, "sendMessage", payload)
        return int(data["result"]["message_id"])

    async def edit_message(
        self,
        chat_id: int,
        message_id: int,
        text: str,
        reply_markup: dict[str, Any] | None = None,
    ) -> None:
        payload: dict[str, Any] = {
            "chat_id": chat_id,
            "message_id": message_id,
            "text": text,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }
        if reply_markup is not None:
            payload["reply_markup"] = reply_markup
        await asyncio.to_thread(self._call_sync, "editMessageText", payload)


def mask_chat_id(chat_id: int | str) -> str:
    """Mask Telegram chat IDs while keeping a short trailing suffix for operator context."""
    raw = str(chat_id).strip()
    if not raw:
        return "***"
    if raw.startswith("-100"):
        prefix = "-100"
        rest = raw[4:]
    elif raw.startswith("-"):
        prefix = "-"
        rest = raw[1:]
    else:
        prefix = ""
        rest = raw

    if len(rest) > 4:
        return f"{prefix}***{rest[-4:]}"
    if len(rest) >= 3:
        return f"{prefix}***{rest[-2:]}"
    return f"{prefix}***"


class TelegramControlService:
    """Coordinate Telegram control-plane queries, settings, mutes, and manual deliveries."""

    def __init__(
        self,
        settings: Settings,
        alerts: AlertStateStorage,
        *,
        sender: TelegramSender | None = None,
        catalog: RulesCatalog | None = None,
        bot_username: str | None = None,
    ) -> None:
        self.settings = settings
        self.alerts = alerts
        self.sender = sender
        self.bot_username = bot_username
        if catalog is not None:
            self.catalog: RulesCatalog | None = catalog
        elif settings.rules_catalog.exists():
            self.catalog = RulesCatalog.from_file(settings.rules_catalog)
        else:
            self.catalog = None

    def _default_settings(self) -> TelegramSettingsRecord:
        try:
            severity = EventSeverity(self.settings.minimum_severity)
        except ValueError:
            severity = EventSeverity.MEDIUM
        return TelegramSettingsRecord(
            enabled=True,
            min_severity=severity,
            rate_limit=max(1, min(int(self.settings.telegram_rate_limit), 1000)),
            rate_window_seconds=max(1, min(int(self.settings.telegram_rate_window_seconds), 3600)),
            timezone=self.settings.telegram_timezone or "Asia/Ho_Chi_Minh",
            updated_at=datetime.now(UTC),
            updated_by=None,
        )

    def _load_settings_with_fallback(self) -> tuple[TelegramSettingsRecord, str | None]:
        getter = getattr(self.alerts, "get_telegram_settings", None)
        if not callable(getter):
            return self._default_settings(), None
        try:
            return getter(), None
        except StorageUnavailableError:
            return self._default_settings(), "PostgreSQL is unavailable"

    def _resolve_sender(self) -> tuple[TelegramSender | None, str]:
        if self.sender is not None:
            mode = "live" if self.settings.telegram_bot_token.strip() else "mock"
            return self.sender, mode
        token = self.settings.telegram_bot_token.strip()
        if token:
            return UrllibTelegramSender(token), "live"
        return None, "unconfigured"

    def _redact(self, message: str | None) -> str | None:
        if message is None:
            return None
        return redact_telegram_token(message, self.settings.telegram_bot_token)

    def _delivery_to_record(
        self,
        log: TelegramDeliveryLog,
        *,
        mode: str | None = None,
    ) -> TelegramDeliveryRecord:
        return TelegramDeliveryRecord(
            id=log.id,
            alert_id=log.alert_id,
            chat_id_masked=mask_chat_id(log.chat_id),
            direction=log.direction,
            action=log.action,
            status=log.status,
            mode=mode,
            message_id=log.message_id,
            error=self._redact(log.error),
            created_at=log.created_at,
        )

    def _mute_to_record(self, mute: TelegramRuleMute) -> TelegramMuteRecord:
        return TelegramMuteRecord(
            id=mute.id,
            rule_key=mute.rule_key,
            scope="target" if mute.target else "rule",
            target=mute.target,
            reason=mute.reason,
            muted_by=mute.muted_by,
            muted_until=mute.muted_until,
            created_at=mute.created_at,
        )

    def _try_record_delivery(
        self,
        *,
        chat_id: int,
        status: str,
        alert_id: str | None = None,
        direction: str = "outbound",
        action: str = "notify",
        message_id: int | None = None,
        error: str | None = None,
    ) -> TelegramDeliveryLog:
        now = datetime.now(UTC)
        clean_error = self._redact(error)
        recorder = getattr(self.alerts, "record_telegram_delivery", None)
        if callable(recorder):
            try:
                return recorder(
                    chat_id=chat_id,
                    status=status,
                    alert_id=alert_id,
                    direction=direction,
                    action=action,
                    message_id=message_id,
                    error=clean_error,
                    created_at=now,
                )
            except StorageUnavailableError:
                LOGGER.warning("Skipped Telegram delivery log because storage is unavailable")
        return TelegramDeliveryLog(
            id=0,
            alert_id=alert_id,
            chat_id=str(chat_id),
            direction=direction,
            action=action,
            status=status,
            message_id=message_id,
            error=clean_error,
            created_at=now,
        )

    def get_status(self) -> TelegramStatusResponse:
        now = datetime.now(UTC)
        configured = bool(
            self.settings.telegram_bot_token.strip() and self.settings.allowed_chat_ids
        )
        runtime, storage_error = self._load_settings_with_fallback()

        sent_24h = 0
        failed_24h = 0
        active_mutes = 0
        last_delivery_at: datetime | None = None
        last_error: str | None = storage_error

        stats_fn = getattr(self.alerts, "get_telegram_delivery_stats", None)
        if callable(stats_fn):
            try:
                stats = stats_fn(since=now - timedelta(hours=24))
                sent_24h = stats.sent
                failed_24h = stats.failed
                last_delivery_at = stats.last_delivery_at
            except StorageUnavailableError:
                last_error = last_error or "PostgreSQL is unavailable"

        mutes_fn = getattr(self.alerts, "list_telegram_mutes", None)
        if callable(mutes_fn):
            try:
                active_mutes = len(mutes_fn(active_only=True, now=now))
            except StorageUnavailableError:
                last_error = last_error or "PostgreSQL is unavailable"

        deliveries_fn = getattr(self.alerts, "list_telegram_deliveries", None)
        if callable(deliveries_fn) and storage_error is None:
            try:
                latest = deliveries_fn(limit=1)
                if latest and latest[0].status in {"failed", "error"} and latest[0].error:
                    last_error = self._redact(latest[0].error)
            except StorageUnavailableError:
                last_error = last_error or "PostgreSQL is unavailable"

        mode: Literal["live", "paused", "unconfigured"]
        if not configured:
            mode = "unconfigured"
        elif runtime.enabled:
            mode = "live"
        else:
            mode = "paused"

        chat_ids = sorted(self.settings.allowed_chat_ids)
        return TelegramStatusResponse(
            enabled=runtime.enabled,
            mode=mode,
            configured=configured,
            bot_username=self.bot_username if configured else None,
            allowed_chat_count=len(chat_ids),
            allowed_chat_ids_masked=tuple(mask_chat_id(cid) for cid in chat_ids),
            min_severity=runtime.min_severity,
            rate_limit=max(1, min(runtime.rate_limit, 1000)),
            rate_window_seconds=max(1, min(runtime.rate_window_seconds, 3600)),
            timezone=runtime.timezone,
            poll_active=bool(configured and runtime.enabled),
            last_delivery_at=last_delivery_at,
            last_error=last_error,
            stats=TelegramStatusStats(
                sent_24h=sent_24h,
                failed_24h=failed_24h,
                active_mutes=active_mutes,
            ),
        )

    def update_settings(
        self, payload: TelegramSettingsUpdate, *, actor: str
    ) -> TelegramStatusResponse:
        self.alerts.update_telegram_settings(
            enabled=payload.enabled,
            min_severity=payload.min_severity,
            rate_limit=payload.rate_limit,
            rate_window_seconds=payload.rate_window_seconds,
            timezone=payload.timezone,
            updated_by=actor,
        )
        return self.get_status()

    async def send_test(
        self, payload: TelegramTestRequest, *, actor: str
    ) -> TelegramDeliveryRecord:
        allowed = self.settings.allowed_chat_ids
        if payload.chat_id is not None:
            target_chat_id = int(payload.chat_id)
            if target_chat_id not in allowed:
                raise TelegramChatNotAllowedError("Chat ID is not in ALLOWED_CHAT_IDS")
        elif allowed:
            target_chat_id = sorted(allowed)[0]
        else:
            raise TelegramNoAllowedChatsError("No allowed Telegram chat IDs configured")

        sender, mode = self._resolve_sender()
        if sender is None:
            log = self._try_record_delivery(
                chat_id=target_chat_id,
                status="failed",
                alert_id=None,
                direction="outbound",
                action="test",
                error="TELEGRAM_BOT_TOKEN is not configured",
            )
            return self._delivery_to_record(log, mode=mode)

        body_line = (
            html.escape(payload.message.strip())
            if payload.message is not None
            else "Connectivity check from Network Event Management console."
        )
        text = f"<b>NetworkSec Test Message</b>\n{body_line}\nBy: <code>{html.escape(actor)}</code>"
        try:
            message_id = await sender.send_message(target_chat_id, text)
            log = self._try_record_delivery(
                chat_id=target_chat_id,
                status="sent",
                alert_id=None,
                direction="outbound",
                action="test",
                message_id=message_id,
            )
        except Exception as exc:
            log = self._try_record_delivery(
                chat_id=target_chat_id,
                status="failed",
                alert_id=None,
                direction="outbound",
                action="test",
                error=str(exc),
            )
        return self._delivery_to_record(log, mode=mode)

    async def notify_alert(
        self, alert_id: str, *, actor: str
    ) -> TelegramAlertNotifyResponse | None:
        alert = self.alerts.get_alert(alert_id)
        if alert is None:
            return None

        runtime, _ = self._load_settings_with_fallback()
        view = alert_view_from_record(alert, catalog=self.catalog)
        window = max(1, int((alert.window_end - alert.window_start).total_seconds()))
        text = format_alert(
            view,
            count=alert.count,
            window_seconds=window,
            timezone_name=runtime.timezone,
        )
        keyboard = alert_keyboard(view, self.settings.app_url)
        sender, mode = self._resolve_sender()

        deliveries: list[TelegramDeliveryRecord] = []
        for chat_id in sorted(self.settings.allowed_chat_ids):
            if sender is None:
                log = self._try_record_delivery(
                    chat_id=chat_id,
                    status="failed",
                    alert_id=alert_id,
                    direction="outbound",
                    action="manual_notify",
                    error="TELEGRAM_BOT_TOKEN is not configured",
                )
                deliveries.append(self._delivery_to_record(log, mode=mode))
                continue

            message_id: int | None = None
            try:
                message_id = self.alerts.get_telegram_message_id(alert_id, chat_id)
                if message_id is None:
                    message_id = await sender.send_message(chat_id, text, keyboard)
                    self.alerts.save_telegram_message_id(alert_id, chat_id, message_id)
                else:
                    await sender.edit_message(chat_id, message_id, text, keyboard)
                log = self._try_record_delivery(
                    chat_id=chat_id,
                    status="sent",
                    alert_id=alert_id,
                    direction="outbound",
                    action="manual_notify",
                    message_id=message_id,
                )
            except PermanentTelegramError as exc:
                log = self._try_record_delivery(
                    chat_id=chat_id,
                    status="skipped",
                    alert_id=alert_id,
                    direction="outbound",
                    action="manual_notify",
                    message_id=message_id,
                    error=str(exc),
                )
            except Exception as exc:
                log = self._try_record_delivery(
                    chat_id=chat_id,
                    status="failed",
                    alert_id=alert_id,
                    direction="outbound",
                    action="manual_notify",
                    message_id=message_id,
                    error=str(exc),
                )
            deliveries.append(self._delivery_to_record(log, mode=mode))

        return TelegramAlertNotifyResponse(alert_id=alert_id, deliveries=tuple(deliveries))

    def list_mutes(self, *, active_only: bool = True) -> TelegramMuteListResponse:
        mutes = self.alerts.list_telegram_mutes(active_only=active_only, now=datetime.now(UTC))
        return TelegramMuteListResponse(
            items=tuple(self._mute_to_record(mute) for mute in mutes),
        )

    def create_mute(self, payload: TelegramMuteCreateRequest, *, actor: str) -> TelegramMuteRecord:
        muted_until = datetime.now(UTC) + timedelta(minutes=payload.duration_minutes)
        mute = self.alerts.create_telegram_mute(
            rule_key=payload.rule_key,
            muted_by=actor,
            muted_until=muted_until,
            target=payload.target,
            reason=payload.reason,
        )
        return self._mute_to_record(mute)

    def delete_mute(self, mute_id: int) -> TelegramMuteDeleteResponse | None:
        deleted = self.alerts.delete_telegram_mute(mute_id)
        if not deleted:
            return None
        return TelegramMuteDeleteResponse(deleted=True, id=mute_id)

    def list_deliveries(
        self,
        *,
        limit: int = 50,
        status: str | None = None,
        alert_id: str | None = None,
    ) -> TelegramDeliveryListResponse:
        clean_status = status.strip() if status is not None else None
        clean_alert_id = alert_id.strip() if alert_id is not None else None
        logs = self.alerts.list_telegram_deliveries(
            limit=limit,
            status=clean_status or None,
            alert_id=clean_alert_id or None,
        )
        items = tuple(self._delivery_to_record(log) for log in logs)
        return TelegramDeliveryListResponse(items=items, total=len(items))
