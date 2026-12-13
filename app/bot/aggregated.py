"""Telegram delivery for PostgreSQL-backed aggregated alerts."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from app.bot.formatter import alert_view_from_record, format_alert
from app.bot.telegram import (
    PermanentTelegramError,
    TelegramGateway,
    alert_keyboard,
    redact_telegram_token,
)
from app.config import Settings
from app.schemas.api import AlertLifecycleStatus, AlertRecord
from app.schemas.event import EventSeverity
from app.services.catalog import RulesCatalog
from app.services.dedup import SlidingWindowRateLimiter
from app.storage.base import AlertStateStorage, StorageUnavailableError, TelegramSettingsRecord

LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class TelegramDeliverySummary:
    """Outcome counters for delivering one aggregated alert across allowed chats."""

    aggregate_id: str
    initiated_by: str
    sent: int
    failed: int
    skipped: int
    rate_limited: int

    @property
    def total(self) -> int:
        return self.sent + self.failed + self.skipped + self.rate_limited


class AggregatedNotificationWorker:
    """Claim aggregate updates once, then send or edit one message per chat."""

    def __init__(
        self,
        settings: Settings,
        alerts: AlertStateStorage,
        telegram: TelegramGateway,
        *,
        catalog: RulesCatalog | None = None,
    ) -> None:
        self.settings = settings
        self.alerts = alerts
        self.telegram = telegram
        try:
            self.minimum_severity = EventSeverity(settings.minimum_severity)
        except ValueError as exc:
            raise ValueError(
                "TELEGRAM_MIN_SEVERITY must be low, medium, high, or critical"
            ) from exc
        self.rate_limiter = SlidingWindowRateLimiter(
            settings.telegram_rate_limit,
            settings.telegram_rate_window_seconds,
        )
        if catalog is not None:
            self.catalog: RulesCatalog | None = catalog
        elif settings.rules_catalog.exists():
            self.catalog = RulesCatalog.from_file(settings.rules_catalog)
        else:
            self.catalog = None

    def _default_runtime_settings(self) -> TelegramSettingsRecord:
        return TelegramSettingsRecord(
            enabled=True,
            min_severity=self.minimum_severity,
            rate_limit=max(1, self.settings.telegram_rate_limit),
            rate_window_seconds=max(1, self.settings.telegram_rate_window_seconds),
            timezone=self.settings.telegram_timezone or "Asia/Ho_Chi_Minh",
            updated_at=datetime.now(UTC),
            updated_by=None,
        )

    def _load_runtime_settings(self) -> TelegramSettingsRecord:
        fallback = self._default_runtime_settings()
        getter = getattr(self.alerts, "get_telegram_settings", None)
        runtime = fallback
        if callable(getter):
            try:
                loaded = getter()
                if loaded is not None:
                    runtime = loaded
            except StorageUnavailableError:
                LOGGER.warning(
                    "Telegram settings unavailable in storage; using configured defaults"
                )
        self.rate_limiter.maximum = max(1, int(runtime.rate_limit))
        self.rate_limiter.window_seconds = max(1, int(runtime.rate_window_seconds))
        return runtime

    def _record_delivery(
        self,
        *,
        chat_id: int,
        status: str,
        alert_id: str | None,
        direction: str = "outbound",
        action: str = "notify",
        message_id: int | None = None,
        error: str | None = None,
    ) -> None:
        recorder = getattr(self.alerts, "record_telegram_delivery", None)
        if not callable(recorder):
            return
        clean_error = (
            redact_telegram_token(error, self.settings.telegram_bot_token)
            if error is not None
            else None
        )
        try:
            recorder(
                chat_id=chat_id,
                status=status,
                alert_id=alert_id,
                direction=direction,
                action=action,
                message_id=message_id,
                error=clean_error,
            )
        except StorageUnavailableError:
            LOGGER.warning("Skipped Telegram delivery log because storage is unavailable")

    async def run_once(self, now: datetime | None = None) -> int:
        runtime = self._load_runtime_settings()
        await self.sync_operator_updates(timezone_name=runtime.timezone)
        if not runtime.enabled:
            return 0
        claimed = self.alerts.claim_notifications(
            runtime.min_severity,
            (now or datetime.now(UTC)).astimezone(UTC),
        )
        for alert in claimed:
            await self._deliver(
                alert,
                timezone_name=runtime.timezone,
                action="notify",
                initiated_by="system",
            )
        return len(claimed)

    async def deliver_single(
        self, aggregate_id: str, *, initiated_by: str = "operator"
    ) -> TelegramDeliverySummary | None:
        """Manually push or refresh one aggregated alert across allowed chats."""
        runtime = self._load_runtime_settings()
        alert = self.alerts.get_alert(aggregate_id)
        if alert is None:
            return None
        return await self._deliver(
            alert,
            timezone_name=runtime.timezone,
            action="manual_notify",
            initiated_by=initiated_by,
        )

    async def sync_operator_updates(
        self, *, timezone_name: str | None = None, limit: int = 20
    ) -> int:
        """Drain operator status outbox and edit tracked Telegram cards without ping-pong."""
        claim_outbox = getattr(self.alerts, "claim_telegram_sync_outbox", None)
        mark_outbox = getattr(self.alerts, "mark_telegram_sync_processed", None)
        if not callable(claim_outbox) or not callable(mark_outbox):
            return 0
        runtime_tz = timezone_name or self._load_runtime_settings().timezone
        try:
            items = claim_outbox(limit=limit)
        except StorageUnavailableError:
            LOGGER.warning("Skipped Telegram sync outbox drain because storage is unavailable")
            return 0

        synced = 0
        chat_ids = sorted(self.settings.allowed_chat_ids)
        for item in items:
            alert = self.alerts.get_alert(item.aggregate_id)
            if alert is None:
                mark_outbox(item.id)
                continue
            tracked: list[tuple[int, int]] = []
            for chat_id in chat_ids:
                message_id = self.alerts.get_telegram_message_id(item.aggregate_id, chat_id)
                if message_id is not None:
                    tracked.append((chat_id, message_id))
            if not tracked:
                mark_outbox(item.id)
                continue

            view = alert_view_from_record(alert, catalog=self.catalog)
            if item.actor and not view.get("status_changed_by"):
                view["status_changed_by"] = item.actor
            if (
                alert.status == AlertLifecycleStatus.ACKNOWLEDGED
                and item.actor
                and not view.get("acknowledged_by")
            ):
                view["acknowledged_by"] = item.actor
            if item.note and not view.get("note"):
                view["note"] = item.note

            text = format_alert(
                view,
                count=alert.count,
                window_seconds=_window(alert),
                timezone_name=runtime_tz,
            )
            keyboard = alert_keyboard(view, self.settings.app_url)

            transient_error: str | None = None
            for chat_id, message_id in tracked:
                try:
                    await self.telegram.edit_message(chat_id, message_id, text, keyboard)
                    self._record_delivery(
                        chat_id=chat_id,
                        status="sent",
                        alert_id=item.aggregate_id,
                        direction="outbound",
                        action="sync_edit",
                        message_id=message_id,
                    )
                except PermanentTelegramError as exc:
                    reason = redact_telegram_token(str(exc), self.settings.telegram_bot_token)
                    LOGGER.warning(
                        "Skipped permanent Telegram sync edit error",
                        extra={
                            "chat_id": chat_id,
                            "aggregate_id": item.aggregate_id,
                            "message_id": message_id,
                        },
                    )
                    self._record_delivery(
                        chat_id=chat_id,
                        status="skipped",
                        alert_id=item.aggregate_id,
                        direction="outbound",
                        action="sync_edit",
                        message_id=message_id,
                        error=reason,
                    )
                except Exception as exc:
                    reason = redact_telegram_token(str(exc), self.settings.telegram_bot_token)
                    transient_error = reason
                    LOGGER.warning(
                        "Failed Telegram sync edit",
                        extra={
                            "chat_id": chat_id,
                            "aggregate_id": item.aggregate_id,
                            "message_id": message_id,
                        },
                    )
                    self._record_delivery(
                        chat_id=chat_id,
                        status="failed",
                        alert_id=item.aggregate_id,
                        direction="outbound",
                        action="sync_edit",
                        message_id=message_id,
                        error=reason,
                    )

            if transient_error is None:
                mark_outbox(item.id)
                synced += 1
            else:
                mark_outbox(item.id, error=transient_error)
        return synced

    async def _deliver(
        self,
        alert: AlertRecord,
        *,
        timezone_name: str,
        action: str = "notify",
        initiated_by: str = "system",
    ) -> TelegramDeliverySummary:
        view = alert_view_from_record(alert, catalog=self.catalog)
        text = format_alert(
            view,
            count=alert.count,
            window_seconds=_window(alert),
            timezone_name=timezone_name,
        )
        keyboard = alert_keyboard(view, self.settings.app_url)
        chat_ids = sorted(self.settings.allowed_chat_ids)
        if not chat_ids:
            return TelegramDeliverySummary(
                aggregate_id=alert.aggregate_id,
                initiated_by=initiated_by,
                sent=0,
                failed=0,
                skipped=0,
                rate_limited=0,
            )

        rate = self.rate_limiter.consume(time.monotonic())
        if not rate.allowed:
            for chat_id in chat_ids:
                self._record_delivery(
                    chat_id=chat_id,
                    status="rate_limited",
                    alert_id=alert.aggregate_id,
                    direction="outbound",
                    action=action,
                    error="rate limit exceeded",
                )
            LOGGER.warning(
                "Rate-limited aggregated Telegram delivery",
                extra={"aggregate_id": alert.aggregate_id, "action": action},
            )
            return TelegramDeliverySummary(
                aggregate_id=alert.aggregate_id,
                initiated_by=initiated_by,
                sent=0,
                failed=0,
                skipped=0,
                rate_limited=len(chat_ids),
            )

        sent = 0
        failed = 0
        skipped = 0
        for chat_id in chat_ids:
            message_id: int | None = None
            try:
                message_id = self.alerts.get_telegram_message_id(alert.aggregate_id, chat_id)
                if message_id is None:
                    message_id = await self.telegram.send_message(chat_id, text, keyboard)
                    self.alerts.save_telegram_message_id(alert.aggregate_id, chat_id, message_id)
                else:
                    await self.telegram.edit_message(chat_id, message_id, text, keyboard)
                self._record_delivery(
                    chat_id=chat_id,
                    status="sent",
                    alert_id=alert.aggregate_id,
                    direction="outbound",
                    action=action,
                    message_id=message_id,
                )
                sent += 1
            except PermanentTelegramError as exc:
                reason = redact_telegram_token(str(exc), self.settings.telegram_bot_token)
                LOGGER.warning(
                    "Skipped unreachable Telegram destination",
                    extra={"chat_id": chat_id, "aggregate_id": alert.aggregate_id},
                )
                self._record_delivery(
                    chat_id=chat_id,
                    status="skipped",
                    alert_id=alert.aggregate_id,
                    direction="outbound",
                    action=action,
                    message_id=message_id,
                    error=reason,
                )
                skipped += 1
            except Exception as exc:
                reason = redact_telegram_token(str(exc), self.settings.telegram_bot_token)
                LOGGER.warning(
                    "Failed Telegram delivery",
                    extra={"chat_id": chat_id, "aggregate_id": alert.aggregate_id},
                )
                self._record_delivery(
                    chat_id=chat_id,
                    status="failed",
                    alert_id=alert.aggregate_id,
                    direction="outbound",
                    action=action,
                    message_id=message_id,
                    error=reason,
                )
                failed += 1
        return TelegramDeliverySummary(
            aggregate_id=alert.aggregate_id,
            initiated_by=initiated_by,
            sent=sent,
            failed=failed,
            skipped=skipped,
            rate_limited=0,
        )


def _window(alert: AlertRecord) -> int:
    return max(1, int((alert.window_end - alert.window_start).total_seconds()))


def _telegram_view(alert: AlertRecord) -> dict[str, Any]:
    return alert_view_from_record(alert)
